"""Offline regression checks for the optional 2.5D map compiler."""
import base64
import importlib.util
import os
import json
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "skills/tw-25d-map-builder/scripts/compile_tw_card_and_map.py"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-compiler"
SPEC = importlib.util.spec_from_file_location("tw_map_compile", COMPILER)
compiler = importlib.util.module_from_spec(SPEC)
import sys
sys.modules[SPEC.name] = compiler
SPEC.loader.exec_module(compiler)


def png_shell():
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00\xff")
    return (
        compiler.PNG_SIGNATURE
        + compiler.pack_png_chunk(b"IHDR", ihdr)
        + compiler.build_png_text_chunk("keep", "original")
        + compiler.build_png_text_chunk("chara", "stale")
        + compiler.pack_png_chunk(b"IDAT", pixels)
        + compiler.pack_png_chunk(b"IEND", b"")
    )


class MapCompileTests(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="test-", dir=TEST_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dev = self.root / "dev-src"
        (self.dev / "assets").mkdir(parents=True)
        (self.dev / "assets" / "map.png").write_bytes(png_shell())
        (self.dev / "manifest.json").write_text(
            json.dumps({"layers": [{"image": "assets/map.png"}]}), encoding="utf-8"
        )
        (self.dev / "map.src.html").write_text(
            '<!doctype html><html><HEAD><link rel="stylesheet" href="map.css">'
            '<script type="module" src="map.mjs"></script></HEAD><body></body></html>',
            encoding="utf-8",
        )
        (self.dev / "map.css").write_text('body{background:url("assets/map.png")}', encoding="utf-8")
        (self.dev / "bridge.mjs").write_text(
            'export class TWMapLifecycleGuard {}\n', encoding="utf-8"
        )
        (self.dev / "map.mjs").write_text(
            'import { TWMapLifecycleGuard } from "./bridge.mjs";\n'
            'window.MapGuard = TWMapLifecycleGuard;\n', encoding="utf-8"
        )

    def compile(self, mode="inline"):
        return compiler.compile_map_project(
            self.dev, None, None, None, mode,
            "https://cdn.example.test/maps" if mode == "vps" else None,
            False, False, None,
        )

    def test_inline_static_module_and_manifest(self):
        html, stats = self.compile()
        self.assertEqual(stats["js_modules_inlined"], 1)
        self.assertIn("window.__TW_MANIFEST__", html)
        self.assertIn("data:image/png;base64,", html)
        self.assertLess(html.index("data-tw-runtime=\"prelude\""), html.index("data-tw-module"))
        encoded = html.split('from "data:text/javascript;base64,', 1)[1].split('"', 1)[0]
        self.assertIn("export class TWMapLifecycleGuard", base64.b64decode(encoded).decode("utf-8"))

    def test_vps_rewrites_manifest_and_css(self):
        html, _ = self.compile("vps")
        self.assertIn("https://cdn.example.test/maps/assets/map.png", html)
        self.assertNotIn("data:image/png;base64,", html)

    def test_inline_resource_pool_deduplicates_manifest_and_aliases(self):
        (self.dev / "map.css").write_text("body{}", encoding="utf-8")
        (self.dev / "manifest.json").write_text(json.dumps({
            "layers": [{"image": "assets/map.png"}, {"image": "./assets/map.png"}],
        }), encoding="utf-8")
        html, _ = self.compile()
        uri = "data:image/png;base64," + base64.b64encode((self.dev / "assets/map.png").read_bytes()).decode("ascii")
        self.assertEqual(html.count(uri), 1)
        self.assertIn("const __twPool = [", html)
        self.assertGreaterEqual(html.count("__twPool[0]"), 3)
        self.assertIn("window.__TW_RESOLVE_ASSET__", html)
        if shutil.which("node"):
            prelude = re.search(r'<script data-tw-runtime="prelude">(.*?)</script>', html, re.S).group(1)
            probe = (
                "const vm=require('node:vm');const window={};"
                "vm.runInNewContext(Buffer.from(process.argv[1],'base64').toString(),{window});"
                "const a=window.__TW_MANIFEST__.layers;"
                "if(a[0].image!==a[1].image||a[0].image!==window.__TW_RESOLVE_ASSET__('./assets/map.png')"
                "||a[0].image!==window.__TW_ASSET_MAP__['assets/map.png'])process.exit(2);"
            )
            result = subprocess.run(
                ["node", "-e", probe, base64.b64encode(prelude.encode()).decode()],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_explicit_manifest_json_stays_parseable(self):
        (self.dev / "map.css").write_text("body{}", encoding="utf-8")
        (self.dev / "map.src.html").write_text(
            '<!doctype html><html><head><script type="application/json" id="tw-manifest">'
            '{{TW_MANIFEST_JSON}}</script><script type="module" src="map.mjs"></script>'
            '</head></html>', encoding="utf-8",
        )
        html, _ = self.compile()
        raw = re.search(r'<script type="application/json" id="tw-manifest">(.*?)</script>', html, re.S).group(1)
        manifest = json.loads(raw)
        self.assertTrue(manifest["layers"][0]["image"].startswith("data:image/png;base64,"))
        self.assertNotIn("{{TW_MANIFEST_JSON}}", html)

    def test_multiline_named_module_import(self):
        (self.dev / "map.mjs").write_text(
            'import {\n  TWMapLifecycleGuard\n} from "./bridge.mjs";\n'
            'window.MapGuard = TWMapLifecycleGuard;\n', encoding="utf-8",
        )
        html, _ = self.compile()
        self.assertIn('from "data:text/javascript;base64,', html)

    def test_unsupported_multiline_default_import_is_rejected(self):
        (self.dev / "map.mjs").write_text(
            'import DefaultGuard,\n  { TWMapLifecycleGuard } from "./bridge.mjs";\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(compiler.CompileAuditError, "Unsupported ES module import form"):
            self.compile()

    def test_real_lifecycle_template_bundles(self):
        source = ROOT / "skills/tw-25d-map-builder/templates/tw_map_lifecycle_and_bridge_template.mjs"
        shutil.copyfile(source, self.dev / source.name)
        (self.dev / "map.mjs").write_text(
            'import { TWMapLifecycleGuard } from "./tw_map_lifecycle_and_bridge_template.mjs";\n'
            'window.MapGuard = TWMapLifecycleGuard;\n', encoding="utf-8"
        )
        html, _ = self.compile()
        encoded = html.split('from "data:text/javascript;base64,', 1)[1].split('"', 1)[0]
        decoded = base64.b64decode(encoded).decode("utf-8")
        self.assertIn("export class TWMapLifecycleGuard", decoded)
        self.assertIn("export class TWMapAssetCache", decoded)

    def test_missing_asset_blocks_output(self):
        (self.dev / "assets" / "map.png").unlink()
        out = self.root / "map.html"
        result = compiler.main(["--dev-src", str(self.dev), "--out-html", str(out)])
        self.assertEqual(result, 1)
        self.assertFalse(out.exists())

    def test_dynamic_import_blocks_portable_export(self):
        (self.dev / "map.mjs").write_text('import("./bridge.mjs");', encoding="utf-8")
        out = self.root / "map.html"
        self.assertEqual(compiler.main(["--dev-src", str(self.dev), "--out-html", str(out)]), 1)
        self.assertFalse(out.exists())

    def test_existing_output_is_preserved(self):
        out = self.root / "map.html"
        out.write_bytes(b"prior user data")
        result = compiler.main(["--dev-src", str(self.dev), "--out-html", str(out)])
        self.assertEqual(result, 1)
        self.assertEqual(out.read_bytes(), b"prior user data")

    def test_card_png_preserves_unrelated_chunks_and_v2_compat(self):
        cover = self.root / "cover.png"
        cover.write_bytes(png_shell())
        raw = {"spec": "chara_card_v3", "data": {
            "name": "地图卡", "first_mes": "hello", "group_only_greetings": ["group"],
            "character_book": {"entries": [{"content": "body", "use_regex": True}]},
            "extensions": {"custom": {"kept": True}},
        }}
        v3, v2 = compiler.build_v3_and_v2_card_payloads(raw)
        self.assertNotIn("group_only_greetings", v2["data"])
        self.assertNotIn("use_regex", v2["data"]["character_book"]["entries"][0])
        packed, stats = compiler.embed_card_into_png(cover, v3, v2)
        chunks = compiler.parse_png_chunks(packed)
        self.assertEqual(stats["stripped_stale_card_chunks"], 1)
        self.assertEqual([body for tag, body, _ in chunks if tag == b"tEXt" and body.startswith(b"keep\x00")], [b"keep\x00original"])
        self.assertEqual([tag for tag, _, _ in chunks][-3:], [b"tEXt", b"tEXt", b"IEND"])
        self.assertEqual(v3["data"]["extensions"]["custom"], {"kept": True})

    def test_bad_cover_blocks_all_card_outputs(self):
        card = self.root / "card.json"
        card.write_text(json.dumps({"name": "Map", "first_mes": "hi"}), encoding="utf-8")
        cover = self.root / "bad.png"
        cover.write_bytes(b"not a png")
        output_json = self.root / "out.json"
        output_png = self.root / "out.png"
        result = compiler.main([
            "--card-json", str(card), "--cover", str(cover),
            "--out-card-json", str(output_json), "--out-png", str(output_png),
        ])
        self.assertEqual(result, 1)
        self.assertFalse(output_json.exists())
        self.assertFalse(output_png.exists())

    def test_unresolved_card_map_token_blocks_export(self):
        card = self.root / "card.json"
        card.write_text(json.dumps({"name": "Map", "first_mes": "{{TW_COMPILED_MAP_HTML}}"}), encoding="utf-8")
        output_json = self.root / "out.json"
        self.assertEqual(compiler.main(["--card-json", str(card), "--out-card-json", str(output_json)]), 1)
        self.assertFalse(output_json.exists())


if __name__ == "__main__":
    unittest.main()

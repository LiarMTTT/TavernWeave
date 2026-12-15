"""Synthetic regression tests for the optional map raster tools."""

import importlib.util
import contextlib
import io
import os
import json
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import numpy  # noqa: F401
    from PIL import Image
except ImportError:
    Image = None


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "tw-25d-map-builder" / "scripts"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-raster"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(Image is not None, "numpy and Pillow are required for raster tests")
class RasterToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        cls.audit = load_script("audit_map_cutouts")
        cls.tiles = load_script("slice_and_blend_4k_tiles")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def audit_run(self, cutouts, canvas=(16, 16), extra=()):
        manifest = self.dir / "cutouts.json"
        manifest.write_text(json.dumps({"canvas": list(canvas), "cutouts": cutouts}), encoding="utf-8")
        report = self.dir / "report.json"
        result = self.audit.main(["--manifest", str(manifest), "--report-out", str(report), "--quiet", *extra])
        return result, json.loads(report.read_text(encoding="utf-8"))

    def test_empty_cutout_manifest_fails(self):
        code, report = self.audit_run([])
        self.assertEqual(code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual(report["summary"]["cutouts_checked"], 0)

    def test_default_counts_all_nonzero_alpha_overlaps(self):
        for name in ("a", "b"):
            image = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
            image.putpixel((1, 1), (255, 0, 0, 1))
            image.save(self.dir / (name + ".png"))
        code, report = self.audit_run([{"id": n, "file": n + ".png"} for n in ("a", "b")], canvas=(4, 4))
        self.assertEqual(code, 1)
        self.assertEqual(report["summary"]["overlapping_pixels_total"], 1)

    def test_cutout_outside_canvas_fails(self):
        Image.new("RGBA", (2, 2), (255, 0, 0, 255)).save(self.dir / "a.png")
        code, report = self.audit_run([{"file": "a.png", "x": 15, "y": 15}])
        self.assertEqual(code, 1)
        self.assertIn("outside canvas", report["cutout_audits"][0]["failure_reasons"][0])

    def test_manifest_and_base_canvas_mismatch_fails(self):
        Image.new("RGB", (32, 32), (40, 50, 60)).save(self.dir / "base.png")
        Image.new("RGBA", (2, 2), (255, 0, 0, 255)).save(self.dir / "a.png")
        code, report = self.audit_run([{"file": "a.png"}], extra=("--base-maps", str(self.dir / "base.png")))
        self.assertEqual(code, 1)
        self.assertFalse(report["summary"]["base_maps_passed"])

    def test_rgb_cutout_fails(self):
        Image.new("RGB", (2, 2), (255, 0, 0)).save(self.dir / "a.png")
        code, report = self.audit_run([{"file": "a.png"}])
        self.assertEqual(code, 1)
        self.assertIn("no alpha", report["cutout_audits"][0]["failure_reasons"][0])

    def make_dual_layer_manifest(self):
        cutouts = self.dir / "cutouts"
        masks = self.dir / "masks"
        cutouts.mkdir()
        masks.mkdir()
        records = []
        for index in range(2):
            cut_name = f"cut_{index}.png"
            mask_name = f"mask_{index}.png"
            Image.new("RGBA", (2, 2), (255, 0, 0, 255)).save(cutouts / cut_name)
            Image.new("LA", (2, 2), (255, 255)).save(masks / mask_name)
            records.append({"id": f"layer_{index}", "cutoutFile": cut_name,
                            "bbox4k": [index * 3, 0, 2, 2], "maskFile": mask_name,
                            "maskBox": [index * 2, 0, 2, 2], "x": 99, "y": 99})
        Image.new("RGBA", (2, 2), (0, 255, 0, 255)).save(cutouts / "unlisted.png")
        manifest = self.dir / "dual.json"
        manifest.write_text(json.dumps({"buildings": records}), encoding="utf-8")
        return manifest, cutouts, masks, records

    def test_dual_layer_manifest_requires_kind_and_canvas(self):
        manifest, cutouts, _, _ = self.make_dual_layer_manifest()
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = self.audit.main(["--manifest", str(manifest), "--cutouts-dir", str(cutouts),
                                    "--canvas", "8x8", "--report-out", ""])
        self.assertEqual(code, 2)
        self.assertIn("--layer-kind", stderr.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = self.audit.main(["--manifest", str(manifest), "--cutouts-dir", str(cutouts),
                                    "--layer-kind", "cutout", "--report-out", ""])
        self.assertEqual(code, 2)
        self.assertIn("--canvas", stderr.getvalue())

    def test_generic_cutout_manifest_uses_bbox_and_ignores_unlisted(self):
        manifest, cutouts, _, _ = self.make_dual_layer_manifest()
        report = self.dir / "report.json"
        code = self.audit.main(["--manifest", str(manifest), "--cutouts-dir", str(cutouts),
                                "--layer-kind", "cutout", "--canvas", "8x8",
                                "--report-out", str(report), "--quiet"])
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(data["summary"]["cutouts_checked"], 2)
        self.assertEqual([row["offset_x"] for row in data["cutout_audits"]], [0, 3])
        self.assertEqual(data["summary"]["overlapping_pixels_total"], 0)

    def test_generic_mask_manifest_uses_maskbox(self):
        manifest, _, masks, _ = self.make_dual_layer_manifest()
        report = self.dir / "report.json"
        code = self.audit.main(["--manifest", str(manifest), "--cutouts-dir", str(masks),
                                "--layer-kind", "mask", "--canvas", "6x6",
                                "--report-out", str(report), "--quiet"])
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(data["summary"]["cutouts_checked"], 2)
        self.assertEqual([row["offset_x"] for row in data["cutout_audits"]], [0, 2])

    def test_generic_manifest_rejects_wrong_image_dimensions(self):
        manifest, cutouts, _, records = self.make_dual_layer_manifest()
        records[0]["bbox4k"][2] = 3
        manifest.write_text(json.dumps({"buildings": records}), encoding="utf-8")
        report = self.dir / "report.json"
        code = self.audit.main(["--manifest", str(manifest), "--cutouts-dir", str(cutouts),
                                "--layer-kind", "cutout", "--canvas", "8x8",
                                "--report-out", str(report), "--quiet"])
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(code, 1)
        self.assertIn("differ from manifest box", data["cutout_audits"][0]["failure_reasons"][0])

    def make_slice(self, mode="RGB", size=(16, 16), grid="2x2", scale_hint="2"):
        source = self.dir / "source.png"
        Image.new(mode, size, (80, 120, 160, 255) if mode == "RGBA" else (80, 120, 160)).save(source)
        out = self.dir / "tiles"
        code = self.tiles.main(["slice", "--input", str(source), "--out-dir", str(out),
                                "--grid", grid, "--scale-hint", scale_hint])
        self.assertEqual(code, 0)
        manifest = out / "tiles_manifest.json"
        return out, manifest, json.loads(manifest.read_text(encoding="utf-8"))

    def test_palette_transparency_survives_slice(self):
        source = self.dir / "palette.png"
        image = Image.new("P", (16, 16), 0)
        image.putpalette([0, 0, 0, 255, 0, 0] + [0] * (256 * 3 - 6))
        image.info["transparency"] = 0
        image.putpixel((5, 5), 1)
        image.save(source)
        out = self.dir / "palette_tiles"
        self.assertEqual(self.tiles.main(["slice", "--input", str(source), "--out-dir", str(out), "--grid", "1x1"]), 0)
        with Image.open(out / "tile_r0_c0.png") as tile:
            self.assertEqual(tile.mode, "RGBA")
            self.assertEqual(tile.getpixel((0, 0))[3], 0)
            self.assertEqual(tile.getpixel((5, 5))[3], 255)

    def test_merge_rejects_original_tiles_mistaken_for_upscaled(self):
        out, manifest, _ = self.make_slice()
        target = self.dir / "merged.png"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target)]), 1)
        self.assertFalse(target.exists())

    def test_merge_prefers_upscaled_suffix_and_validates_size(self):
        out, manifest, data = self.make_slice()
        target = self.dir / "merged.png"
        for rec in data["tiles"]:
            original = out / rec["filename"]
            upscaled = out / (original.stem + "_2x.png")
            with Image.open(original) as tile:
                tile.resize((rec["width"] * 2, rec["height"] * 2)).save(upscaled)
        code = self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target), "--align-mode", "none"])
        self.assertEqual(code, 0)
        with Image.open(target) as image:
            self.assertEqual(image.size, (32, 32))

    def test_vertical_grid_default_hybrid_merge(self):
        out, manifest, data = self.make_slice(size=(18, 42), grid="1x3")
        for rec in data["tiles"]:
            original = out / rec["filename"]
            with Image.open(original) as tile:
                tile.resize((rec["width"] * 2, rec["height"] * 2)).save(out / (original.stem + "_2x.png"))
        target = self.dir / "merged.webp"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target)]), 0)
        with Image.open(target) as image:
            self.assertEqual(image.size, (36, 84))

    def test_merge_rejects_wrong_tile_dimensions(self):
        out, manifest, data = self.make_slice()
        for rec in data["tiles"]:
            original = out / rec["filename"]
            Image.new("RGB", (rec["width"] * 2, rec["height"] * 2)).save(out / (original.stem + "_2x.png"))
        bad = data["tiles"][0]
        Image.new("RGB", (bad["width"] * 3, bad["height"] * 2)).save(out / (Path(bad["filename"]).stem + "_2x.png"))
        target = self.dir / "merged.png"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target)]), 1)
        self.assertFalse(target.exists())

    def test_alpha_merge_uses_premultiplied_color(self):
        out, manifest, data = self.make_slice(mode="RGBA", size=(16, 8), grid="2x1", scale_hint="1")
        for rec in data["tiles"]:
            fill = (255, 0, 0, 255) if rec["col"] == 0 else (0, 0, 255, 0)
            Image.new("RGBA", (rec["width"], rec["height"]), fill).save(out / rec["filename"])
        target = self.dir / "merged.png"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target),
                                          "--align-mode", "none", "--scale", "1"]), 0)
        with Image.open(target) as image:
            overlap = data["x_intervals"][1][0]
            red, green, blue, alpha = image.getpixel((overlap + 1, 4))
            self.assertGreater(red, 250)
            self.assertLess(blue, 5)
            self.assertGreater(alpha, 0)
            self.assertLess(alpha, 255)

    def test_alpha_hybrid_explicitly_rejected(self):
        out, manifest, data = self.make_slice(mode="RGBA", size=(16, 8), grid="2x1", scale_hint="1")
        for rec in data["tiles"]:
            Image.new("RGBA", (rec["width"], rec["height"]), (255, 0, 0, 128)).save(out / rec["filename"])
        target = self.dir / "merged.png"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target)]), 1)
        self.assertFalse(target.exists())

    def test_impossible_grid_is_rejected(self):
        with self.assertRaises(ValueError):
            self.tiles.compute_axis_intervals(4, 4, 0.15)

    def test_large_canvas_rejected_before_allocation(self):
        tile = self.dir / "tile_r0_c0.png"
        Image.new("RGB", (1, 1)).save(tile)
        manifest = self.dir / "tiles_manifest.json"
        manifest.write_text(json.dumps({"cols": 1, "rows": 1, "source_width": 10000,
                                        "source_height": 10000, "recommended_upscale_factor": 1,
                                        "x_intervals": [[0, 10000]], "y_intervals": [[0, 10000]],
                                        "tiles": [{"id": "tile_r0_c0", "row": 0, "col": 0,
                                                   "filename": tile.name, "width": 10000, "height": 10000}]}), encoding="utf-8")
        target = self.dir / "merged.png"
        self.assertEqual(self.tiles.main(["merge", "--manifest", str(manifest), "--output", str(target), "--scale", "1"]), 1)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()

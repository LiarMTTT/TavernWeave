"""Exercise shipping CLI routes with inert, deliberately distinct V2 and V3 payloads."""
import base64
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills/sillytavern-card-pipeline"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import card_interchange as codec
import card_publish as publish
from card_exchange_io import encode, read_json, sha


def cli(*args, scripts=SCRIPTS, ok=True):
    result = subprocess.run([sys.executable, str(scripts / "tw_card.py"), *map(str, args)],
                            capture_output=True, encoding="utf-8")
    if ok and result.returncode:
        raise AssertionError(result.stderr)
    return result


def inventory(root):
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, sha(p.read_bytes()))
            for p in root.rglob("*") if p.is_file()}


def readonly(command, *args):
    """A Python audit hook rejects even transient writes which directory snapshots would miss."""
    code = """
import os, runpy, sys
def block(event, args):
    if event == 'open':
        flags = args[2] or 0
        if flags & (os.O_CREAT | os.O_RDWR | os.O_WRONLY | os.O_TRUNC):
            raise RuntimeError('unexpected open-for-write: ' + str(args[0]))
    if event in {'os.remove','os.rename','os.mkdir','os.rmdir','os.chmod','os.link','os.symlink','os.utime'}:
        raise RuntimeError('unexpected mutation: ' + event)
sys.dont_write_bytecode = True
sys.addaudithook(block)
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    return subprocess.run([sys.executable, "-B", "-c", code, str(SCRIPTS / "tw_card.py"),
                           command, *map(str, args)], capture_output=True, encoding="utf-8")


class InterchangeTests(unittest.TestCase):
    def test_standalone_outline_matches_worldbook_provider(self):
        resources = SKILL / "assets/outline"
        original = REPO / "skills/worldbook-design-and-writing/scripts"
        for name in ("outline.py", "outline-labels.json"):
            self.assertEqual((resources / name).read_text(encoding="utf-8"),
                             (original / name).read_text(encoding="utf-8"))
        isolated = self.root / "solo/skills/sillytavern-card-pipeline"
        shutil.copytree(SKILL, isolated)
        before = inventory(isolated)
        result = cli("outline", "--type", "text", "--title", "Solo", "--format", "json",
                     scripts=isolated / "scripts")
        self.assertEqual(json.loads(result.stdout)["cardType"], "text")
        self.assertEqual(before, inventory(isolated))
        smoke = subprocess.run([sys.executable, "-X", "utf8", "-B", str(isolated / "tests/test_starter.py")],
                               capture_output=True, encoding="utf-8")
        self.assertEqual(smoke.returncode, 0, smoke.stderr)
        self.assertIn("Ran 1 test", smoke.stderr)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cover = (SKILL / "assets/starter/cover.png").read_bytes()
        self.first = "First\r\n“x”\n\n"
        self.folder = {"type": "folder", "id": "grp", "enabled": False, "scripts": [
            {"type": "script", "id": "inner", "enabled": True, "content": "unknown();"}]}
        data = {"name": "Current", "first_mes": self.first, "description": "old description",
                "alternate_greetings": ["alternate\n"], "character_book": {"name": "book", "entries": [
                    {"id": 73, "comment": "../not a filename", "content": "old\r\n", "keys": ["1", "a,b"],
                     "foreign": None}]}, "extensions": {"unknown": {"enabled": False},
                    "tavern_helper": {"scripts": [self.folder], "variables": {"x": 1}}}}
        self.v2 = {"spec": "chara_card_v2", "spec_version": "2.0", "data": copy.deepcopy(data),
                   "first_mes": self.first, "vendor": [None, {}, []]}
        self.v3 = {"spec": "chara_card_v3", "spec_version": "3.0", "data": copy.deepcopy(data),
                   "first_mes": self.first}
        self.v3["data"]["group_only_greetings"] = ["group only"]
        self.v3["data"]["extensions"]["v3Exclusive"] = True
        self.v2["data"]["extensions"]["tavern_helper"] = [["scripts", [self.folder]], ["variables", {"x": 1}]]
        self.cards = {"chara": self.v2, "ccv3": self.v3}
        self.src = self.root / "import.png"
        self.src.write_bytes(codec.pack_png(self.cover, self.cards))
        self.project = self.root / "rebuilt"

    def test_inspect_is_readonly_and_folder_flags_are_effective(self):
        before = inventory(self.root)
        result = readonly("inspect", self.src)
        self.assertEqual(result.returncode, 0, result.stderr)
        info = json.loads(result.stdout)
        self.assertEqual(info["payloads"], ["chara", "ccv3"])
        self.assertEqual(info["greetings"], {"default": 1, "alternate": 1, "groupOnly": 1})
        self.assertEqual(info["worldbook"]["entries"][0]["id"], 73)
        self.assertFalse(info["scripts"][0]["scripts"][0]["effectiveEnabledInCard"])
        self.assertIn("v3Exclusive", info["unknownExtensions"])
        self.assertTrue(info["traditionalFields"]["description"])
        self.assertEqual(inventory(self.root), before)

    def test_edit_one_opening_without_any_installed_kits(self):
        cli("unpack", self.src, self.project)
        config = read_json(self.project / "card.json")
        body = self.project / config["greetings"][0]["file"]
        self.assertEqual(body.read_bytes(), self.first.encode())
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        recorded = subprocess.check_output(["git", "-C", str(self.project), "hash-object",
                                            "--path", config["greetings"][0]["file"], str(body)])
        literal = subprocess.check_output(["git", "hash-object", "--no-filters", str(body)])
        self.assertEqual(recorded, literal)
        body.write_bytes(b"Edited\r\nonce")
        isolated = self.root / "unrelated/skills/sillytavern-card-pipeline"
        shutil.copytree(SCRIPTS, isolated / "scripts")
        for rel in ["assets/i18n", "assets/starter/messages.zh-CN.json"]:
            src = SKILL / rel
            to = isolated / rel
            if src.is_dir():
                shutil.copytree(src, to)
            else:
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, to)
        result = cli("export", self.project, scripts=isolated / "scripts")
        version = json.loads(result.stdout)
        packed, cover = codec.open_png(Path(version["png"]).read_bytes())
        self.assertEqual(cover, self.cover)
        for k, expected in self.cards.items():
            expected = copy.deepcopy(expected)
            expected["data"]["first_mes"] = expected["first_mes"] = "Edited\r\nonce"
            self.assertEqual(expected, packed[k])
        self.assertEqual(read_json(Path(version["json"])), packed["ccv3"])
        before = inventory(self.project)
        result = readonly("check", self.project, self.project / "dist/Current.png")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, inventory(self.project))

    def test_modified_secondary_payload_rejected(self):
        codec.unpack(self.src, self.project)
        dest = publish.export(self.project)
        png = self.project / "dist/Current.png"
        packed, cover = codec.open_png(png.read_bytes())
        packed["chara"]["first_mes"] = "stale"
        png.write_bytes(codec.pack_png(cover, packed))
        before = inventory(self.project)
        result = readonly("check", self.project, png)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("chara/first_mes", result.stderr)
        self.assertIn(str(dest / "card.png"), result.stderr)
        self.assertEqual(inventory(self.project), before)

    def test_authored_text_body_survives_cli_upgrade_and_png_only_runtime_loss(self):
        root = self.project
        cli("init", root, "--type", "text", "--name", "Current")
        cli("entry", "add", root, "--title", "Workshop", "--group", "places")
        config = read_json(root / "card.json")
        manifest = root / config["worldbook"]
        entry = next(row for row in read_json(manifest)["entries"] if row["entry"]["comment"] == "Workshop")
        body = manifest.parent / entry["file"]
        body.write_bytes(b"Keep this line.\r\nAnd this one.")
        before = inventory(body.parent)
        cli("add-kit", root, "mvu-runtime", "mvu-regex", "mvu-fold")
        cli("add-kit", root, "mvu-fold")
        self.assertEqual(before, inventory(body.parent))
        archive = Path(json.loads(cli("export", root).stdout)["png"])
        alias = root / "dist/Current.png"
        payloads, shell = codec.open_png(alias.read_bytes())
        scripts = payloads["chara"]["data"]["extensions"]["tavern_helper"]["scripts"]
        runtime = next(row for row in scripts if "createSchema" in row["content"])
        scripts.remove(runtime)
        damaged = root / "candidate"
        damaged.mkdir()
        (damaged / "card.png").write_bytes(codec.pack_png(shell, payloads))
        shutil.copyfile(archive.with_suffix(".json"), damaged / "card.json")
        result = readonly("check", root, damaged)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(runtime["id"], result.stderr)
        self.assertIn(str(archive), result.stderr)
        cli("check", root, alias)
        # Runtime code, schemas and UI are resolved from the project on another machine.
        isolated = self.root / "another/skills/sillytavern-card-pipeline"
        shutil.copytree(SCRIPTS, isolated / "scripts")
        shutil.copytree(SKILL / "assets/i18n", isolated / "assets/i18n")
        (isolated / "assets/starter").mkdir()
        shutil.copyfile(SKILL / "assets/starter/messages.zh-CN.json",
                        isolated / "assets/starter/messages.zh-CN.json")
        self.assertEqual(Path(json.loads(cli("export", root, scripts=isolated / "scripts").stdout)["png"]), archive)

    def test_reserved_aliases_and_duplicate_metadata(self):
        for name in ("Current", "current", "e" * 64, "...tw-state"):
            with self.subTest(name=name):
                old = copy.deepcopy(self.v2)
                old["data"]["name"] = name
                self.src.write_bytes(codec.pack_png(self.cover, {"chara": old}))
                project = self.root / ("test-" + sha(name.encode())[:9])
                codec.unpack(self.src, project)
                archive = publish.export(project)
                dist = project / "dist"
                self.assertEqual(read_json(dist / ".tw-state.json")["sha256"], archive.name)
                self.assertEqual(read_json(dist / (name.lstrip(".") + ".json")), old)
                self.assertEqual(archive.parent, dist / "archive")
        def record(value):
            return codec.png_record(b"tEXt", b"chara\0" + base64.b64encode(encode(value)))
        image = self.cover[:-12] + record(self.v2) + record(self.v2) + self.cover[-12:]
        with self.assertRaisesRegex(ValueError, "重复"):
            codec.open_png(image)

    def test_json_without_cover_and_no_worldbook(self):
        path = self.root / "input.json"
        raw = b'{"spec":"chara_card_v2","data":{"name":"Bare","first_mes":"","extensions":{"ratio":0.123456789123456789123456789}}}'
        path.write_bytes(raw)
        codec.unpack(path, self.project)
        project = read_json(self.project / "card.json")
        self.assertFalse(project["preservation"]["coverProvided"])
        self.assertNotIn("worldbook", project)
        self.assertIn(b"0.123456789123456789123456789", (publish.export(self.project) / "card.json").read_bytes())

    def test_pending_journal_only_export_recovers(self):
        codec.unpack(self.src, self.project)
        dest = publish.export(self.project)
        dist = self.project / "dist"
        state = read_json(dist / ".tw-state.json")
        (dist / ".tw-pending.json").write_bytes(encode({"previous": state, "next": state}))
        (dist / "Current.json").write_text("torn", encoding="utf-8")
        before = inventory(dist)
        result = readonly("check", self.project, dest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("恢复", result.stderr)
        self.assertEqual(before, inventory(dist))
        self.assertEqual(publish.export(self.project), dest)
        self.assertFalse((dist / ".tw-pending.json").exists())
        self.assertEqual((dist / "Current.json").read_bytes(), (dest / "card.json").read_bytes())

    def test_second_alias_failure_keeps_last_verified_pair(self):
        codec.unpack(self.src, self.project)
        first = publish.export(self.project)
        config = read_json(self.project / "card.json")
        (self.project / config["greetings"][0]["file"]).write_text("new", encoding="utf-8")
        replace = publish.atomic_bytes
        failed = []
        def fail_once(path, raw):
            if path.name == "Current.png" and not failed:
                failed.append(path)
                raise PermissionError(path)
            return replace(path, raw)
        with mock.patch.object(publish, "atomic_bytes", side_effect=fail_once):
            with self.assertRaises(PermissionError):
                publish.export(self.project)
        self.assertEqual(publish.previous_good(self.project), first / "card.png")
        self.assertEqual((self.project / "dist/Current.json").read_bytes(), (first / "card.json").read_bytes())

    def test_untrusted_path_and_nonempty_unpack_target(self):
        codec.unpack(self.src, self.project)
        config = read_json(self.project / "card.json")
        for file in ("../outside.md", "C:/outside.md", "greetings/CON", "/absolute"):
            with self.subTest(file=file):
                config["greetings"][0]["file"] = file
                with self.assertRaises(ValueError):
                    codec.preserve_payloads(self.project, config)
        before = inventory(self.project)
        with self.assertRaises(ValueError):
            codec.unpack(self.src, self.project)
        self.assertEqual(before, inventory(self.project))


if __name__ == "__main__":
    unittest.main()

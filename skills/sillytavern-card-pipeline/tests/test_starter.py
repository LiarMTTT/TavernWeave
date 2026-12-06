"""Exercise the same export entry used by the CLI, including independently damaged PNGs."""
import hashlib
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import starter


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def edit(path, change):
    data = json.loads(path.read_text(encoding="utf8"))
    change(data)
    save(path, data)


def legacy_fixture(root, kind):
    source = SKILL.parents[1] / "tests" / "fixtures" / "legacy-ferry" / kind
    shutil.copytree(source, root)
    shutil.copyfile(starter.TEMPLATES / "cover.png", root / "cover.png")


def image_inventory(project):
    return {str(p.relative_to(project)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (project / "dist" / "archive").rglob("*") if p.is_file()}


class StarterTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.project = Path(self.scratch.name, "mvu")
        legacy_fixture(self.project, "mvu")
        self.good = starter.export(self.project)
        self.before = image_inventory(self.project)
        self.profile = starter.load(self.project, "profile.json")
        self.schema_id = self.profile["bindings"]["schema"][0]

    def failed_export(self, error):
        with self.assertRaisesRegex(ValueError, error):
            starter.export(self.project)
        self.assertEqual(image_inventory(self.project), self.before)
        self.assertEqual(list((self.project / "dist" / "archive").iterdir()), [self.good])

    def corrupt_png(self, change, error):
        encode = starter.make_png

        def damaged_encoder(shell, raw):
            content = json.loads(raw)
            change(content["data"])
            return encode(shell, json.dumps(content, ensure_ascii=False).encode())
        with mock.patch.object(starter, "make_png", side_effect=damaged_encoder):
            self.failed_export(error)

    def test_cli_exports_and_reopens_both_types(self):
        for kind in ("text", "mvu"):
            with self.subTest(kind=kind):
                project = self.project.parent / ("cli-" + kind)
                cli = [sys.executable, "-X", "utf8", str(SKILL / "scripts" / "starter.py")]
                subprocess.run(cli + ["init", str(project), "--type", kind], check=True, capture_output=True)
                run = subprocess.run(cli + ["export", str(project)], check=True, capture_output=True)
                paths = json.loads(run.stdout)
                data = json.loads(Path(paths["json"]).read_bytes())["data"]
                self.assertEqual(bool(data["extensions"].get("tavern_helper")), kind == "mvu")
                self.assertEqual(bool(data["extensions"].get("regex_scripts")), kind == "mvu")
                self.assertTrue(data["first_mes"] and data["character_book"]["entries"])
                dest = Path(paths["png"]).parent
                subprocess.run(cli + ["check", str(project), str(dest)], check=True, capture_output=True)
                self.assertEqual(dest, starter.export(project))

    def test_export_blocks_png_only_schema_omission(self):
        def omit(data):
            scripts = data["extensions"]["tavern_helper"]["scripts"]
            scripts[:] = [r for r in scripts if r["id"] != self.schema_id]
        self.corrupt_png(omit, "候选 PNG缺少本卡变量注册脚本.*manifest.json.*scripts")
        self.assertTrue((self.project / "schema.js").is_file())

    def test_rejects_source_and_manifest_omission(self):
        edit(self.project / "scripts.json", lambda scripts: scripts.pop(1))
        (self.project / "schema.js").unlink()
        edit(self.project / "manifest.json", lambda m: m["scripts"].remove(self.schema_id))
        self.failed_export("候选 JSON缺少本卡变量注册脚本")

    def test_removing_profile_role_does_not_redefine_mvu(self):
        edit(self.project / "profile.json", lambda p: p["bindings"].pop("schema"))
        self.failed_export("能力约定不完整")

    def test_source_and_png_disabling(self):
        def disable(data):
            data["extensions"]["tavern_helper"]["scripts"][1]["enabled"] = False
        self.corrupt_png(disable, "候选 PNG 本卡变量注册脚本启用状态错误")
        edit(self.project / "scripts.json", lambda s: s[1].update(enabled=False))
        self.failed_export("候选 JSON 本卡变量注册脚本启用状态错误")

    def test_png_content_change_with_same_ids_and_flags(self):
        def change(data):
            data["extensions"]["tavern_helper"]["scripts"][1]["content"] += "\n// edited after packing"
        self.corrupt_png(change, "候选 PNG 本卡变量注册脚本与维护源内容不一致")

    def test_typed_initial_and_actual_schema_shape(self):
        original = (self.project / "worldbook.json").read_bytes()
        edit(self.project / "worldbook.json", lambda b: b["entries"][1].update(content='{"hasTicket": 0}'))
        self.failed_export("初值类型")
        (self.project / "worldbook.json").write_bytes(original)
        path = self.project / "schema.js"
        path.write_text(path.read_text().replace("z.boolean()", "z.string()"), encoding="utf8")
        self.failed_export("Zod 类型")

    def test_worldbook_binding_and_configuration(self):
        self.corrupt_png(lambda d: d["extensions"].update(world="other"), "候选 PNG 世界书绑定")
        self.corrupt_png(lambda d: next(e for e in d["character_book"]["entries"] if e["id"] == 1).update(enabled=True), "初始化变量启用状态错误")
        self.corrupt_png(lambda d: next(e for e in d["character_book"]["entries"] if e["id"] == 2).update(constant=False), "本轮变量列表缺少常驻配置")

    def test_missing_live_projection_and_wrong_writer_and_reader(self):
        world = self.project / "worldbook.json"
        original = world.read_bytes()
        for index, text, error in [
                (2, "船票为 false", "本轮真实状态投影"),
                (3, "票在交接时变动。", "缺少更新规则"),
                (4, '<JSONPatch>[{"op":"replace","path":"/hasTicket","value":"true"}]</JSONPatch>', "类型正确的更新示例")]:
            with self.subTest(index=index):
                edit(world, lambda b: b["entries"][index].update(content=text))
                self.failed_export(error)
                world.write_bytes(original)
        status = self.project / "status.js"
        status.write_text(status.read_text(encoding="utf8").replace("state?.hasTicket", "state?.other"), encoding="utf8")
        self.failed_export("找不到绑定的状态读取方")

    def test_capabilities_can_share_a_script(self):
        runtime_id = self.profile["bindings"]["runtime"][0]
        path = self.project / "runtime.js"
        path.write_text(path.read_text(encoding="utf8") + "\n" +
                        (self.project / "schema.js").read_text(encoding="utf8"), encoding="utf8")
        def merge(p):
            p["bindings"]["schema"] = [runtime_id]
            p["remoteImports"][runtime_id].extend(p["remoteImports"].pop(self.schema_id))
        edit(self.project / "profile.json", merge)
        edit(self.project / "scripts.json", lambda ss: ss.pop(1))
        edit(self.project / "manifest.json", lambda m: m["scripts"].remove(self.schema_id))
        target = starter.export(self.project)
        self.assertNotEqual(target, self.good)
        self.assertEqual(self.before.items() <= image_inventory(self.project).items(), True)

    def test_runtime_alternatives_must_keep_every_script_and_enable_only_the_selected_one(self):
        runtime_id = self.profile["bindings"]["runtime"][0]
        alt_id = "919e510b-99e5-44b3-8ea4-f9e8fbc465c3"
        def add_alternative(p):
            p["bindings"]["runtime"].append(alt_id)
            p["activeRuntime"] = runtime_id
            p["remoteImports"][alt_id] = p["remoteImports"][runtime_id]
        edit(self.project / "profile.json", add_alternative)
        edit(self.project / "scripts.json", lambda items: items.append({**items[0], "id": alt_id, "enabled": False}))
        edit(self.project / "manifest.json", lambda m: m["scripts"].append(alt_id))
        new = starter.export(self.project)
        edit(self.project / "scripts.json", lambda ss: ss[-1].update(enabled=True))
        with self.assertRaisesRegex(ValueError, "运行脚本启用状态错误"):
            starter.export(self.project)
        self.assertTrue(new.is_dir() and self.good.is_dir())
        edit(self.project / "manifest.json", lambda m: m["scripts"].remove(alt_id))
        with self.assertRaisesRegex(ValueError, "缺少MVU 运行脚本"):
            starter.export(self.project)

    def test_reopen_detects_duplicate_payload_bad_crc_and_not_json(self):
        image = (self.good / "card.png").read_bytes()
        after = self.good / "card.png"
        record = next(r for r in starter.chunks(image) if starter.payload_record(*r))
        encoded = starter.make_png((self.project / "cover.png").read_bytes(), b"{}")
        duplicate = encoded[len((self.project / "cover.png").read_bytes()) - 12:-12]
        after.write_bytes(image[:-12] + duplicate + image[-12:])
        with self.assertRaisesRegex(ValueError, "一份 chara"):
            starter.check_pair(starter.sources(self.project), self.good, (self.project / "cover.png").read_bytes())
        self.assertEqual(record[0], b"tEXt")
        after.write_bytes(image[:-1] + bytes([image[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "校验码"):
            starter.check_pair(starter.sources(self.project), self.good, (self.project / "cover.png").read_bytes())
        after.write_bytes(starter.make_png((self.project / "cover.png").read_bytes(), b"{broken"))
        with self.assertRaises(json.JSONDecodeError):
            starter.check_pair(starter.sources(self.project), self.good, (self.project / "cover.png").read_bytes())

    def test_png_and_json_immutable_after_successful_followup(self):
        edit(self.project / "card.json", lambda card: card.update(first_mes="码头上还有一盏灯。"))
        second = starter.export(self.project)
        self.assertNotEqual(second, self.good)
        self.assertTrue(self.before.items() <= image_inventory(self.project).items())

    def test_concurrent_exports_deliver_one_complete_pair(self):
        edit(self.project / "card.json", lambda card: card.update(first_mes="雾正散去。"))
        with ThreadPoolExecutor(max_workers=3) as workers:
            outputs = list(workers.map(starter.export, [self.project] * 3))
        self.assertEqual(len(set(outputs)), 1)
        self.assertEqual(sorted(p.name for p in outputs[0].iterdir()), ["card.json", "card.png"])
        self.assertTrue(self.before.items() <= image_inventory(self.project).items())

    def test_invalid_card_v2_structure_stops_export(self):
        edit(self.project / "card.json", lambda card: card.update(alternate_greetings="not a list"))
        self.failed_export("data.alternate_greetings")

    def test_packaged_regexes_using_existing_render_runner(self):
        regexes = json.loads((self.good / "card.json").read_bytes())["data"]["extensions"]["regex_scripts"]
        rules_file = self.project / "packed-rules.json"
        save(rules_file, regexes)
        runner = SKILL.parent / "sillytavern-render-regex-pipeline" / "scripts" / "run-regex-fixtures.mjs"
        proc = subprocess.run(["node", str(runner), "--regex", str(rules_file), "--fixtures",
                               str(SKILL / "tests" / "starter-regex-cases.json")], capture_output=True)
        report = json.loads(proc.stdout)
        self.assertEqual(report["failed"], 0, report)
        self.assertEqual(report["passed"], 8)
        self.assertEqual(proc.returncode, 0, proc.stderr)


    def test_typed_set_of_holders_survives_export(self):
        field = "持有人"
        holders = ["柜台", "玩家"]
        def configure(profile):
            spec = profile["fields"].pop("hasTicket")
            profile["fields"][field] = dict(spec, type="string", initial=holders[0], allowedValues=holders)
        edit(self.project / "profile.json", configure)
        def update_book(book):
            for entry in book["entries"]:
                entry["content"] = entry["content"].replace("hasTicket", field)
                if entry["id"] == 1:
                    entry["content"] = json.dumps({field: holders[0]}, ensure_ascii=False)
                if entry["id"] == 4:
                    entry["content"] = '<JSONPatch>[{"op":"replace","path":"/持有人","value":"玩家"}]</JSONPatch>'
        edit(self.project / "worldbook.json", update_book)
        for name in ("schema", "status"):
            p = self.project / (name + ".js")
            p.write_text(p.read_text(encoding="utf8").replace("hasTicket", field)
                         .replace("z.boolean()", 'z.enum(["柜台", "玩家"])'), encoding="utf8")
        self.assertTrue((starter.export(self.project) / "card.png").is_file())
        p = self.project / "schema.js"
        p.write_text(p.read_text(encoding="utf8").replace('z.enum(["柜台", "玩家"])', "z.string()"), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "枚举"):
            starter.export(self.project)

    def test_export_blocks_unbound_status_accessor_observed_in_host(self):
        p = self.project / "status.js"
        p.write_text(p.read_text(encoding="utf8").replace("getVariables(", "Mvu.getMvuData("),
                     encoding="utf8")
        self.failed_export("waitGlobalInitialized")

    def test_wrong_scope_cannot_satisfy_current_state_consumer(self):
        p = self.project / "status.js"
        p.write_text(p.read_text(encoding="utf8").replace("type: 'message'", "type: 'chat'"), encoding="utf8")
        self.failed_export("最新楼层")

    def test_selected_cosmetic_regex_in_text_card_is_required_on_export(self):
        project = self.project.parent / "letter"
        legacy_fixture(project, "text")
        rule = starter.load(self.project, "regexes.json")[-1]
        rule.update(scriptName="Letter seal", findRegex="/<Seal\\s*\\/>/gi", replaceString="✉")
        key = rule["id"]
        save(project / "regexes.json", [rule])
        edit(project / "profile.json", lambda p:p.update(requiredExtras={"regexes": {key: True}}))
        edit(project / "manifest.json", lambda m:m.update(regexes=[key]))
        pair = starter.export(project)
        data = json.loads((pair / "card.json").read_bytes())["data"]
        self.assertEqual(data["extensions"]["regex_scripts"][0]["scriptName"], "Letter seal")
        self.assertNotIn("tavern_helper", data["extensions"])
        (project / "regexes.json").unlink()
        edit(project / "manifest.json", lambda m:m.update(regexes=[]))
        with self.assertRaisesRegex(ValueError, "缺少玩家选定"):
            starter.export(project)

    def test_install_language_controls_missing_script_diagnostic(self):
        skills = self.project.parent / "install" / "skills"
        installed = skills / SKILL.name
        shutil.copytree(SKILL, installed)
        save(skills.parent / ".tavernweave-language.json", {"language":"en"})
        edit(self.project / "manifest.json",lambda m:m["scripts"].remove(self.schema_id))
        result = subprocess.run([sys.executable, "-X", "utf8", str(installed / "scripts/starter.py"),
                                 "export",str(self.project)],capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Candidate JSON: missing card-specific Zod registration script",result.stderr)
        self.assertIn(b"manifest.json",result.stderr)


class InstalledStarterSmoke(unittest.TestCase):
    """Standalone installations ship the CLI and kit resources, not repository fixtures."""
    def test_installed_text_and_mvu_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [sys.executable, "-X", "utf8", "-B", str(SKILL / "scripts" / "starter.py")]
            for kind in ("text", "mvu"):
                with self.subTest(kind=kind):
                    project = Path(directory, kind)
                    subprocess.run(command + ["init", str(project), "--type", kind], check=True, capture_output=True)
                    output = subprocess.check_output(command + ["export", str(project)])
                    pair = json.loads(output)
                    self.assertTrue(Path(pair["png"]).is_file() and Path(pair["json"]).is_file())
                    subprocess.run(command + ["check", str(project), pair["png"]], check=True, capture_output=True)


def load_tests(loader, tests, pattern):
    repo = SKILL.parents[1]
    if (repo / "tests/fixtures/legacy-ferry/mvu").is_dir():
        return loader.loadTestsFromTestCase(StarterTests)
    if (repo / "tests/replay/results.json").is_file():
        raise FileNotFoundError("Repository regression fixtures are missing: tests/fixtures/legacy-ferry")
    return loader.loadTestsFromTestCase(InstalledStarterSmoke)


if __name__ == "__main__":
    unittest.main()

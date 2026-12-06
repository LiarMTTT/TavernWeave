"""Exercise standalone project creation, non-destructive upgrades and actual compiled data."""
import copy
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
PIPELINE = REPO / "skills/sillytavern-card-pipeline"
sys.path.insert(0, str(PIPELINE / "scripts"))
import card_interchange as codec
import card_kits
import card_messages
import card_project as project
import card_publish as publish
from card_files import Changes, ProjectError, encoded


class Projects(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name) / "Card"

    def read(self, name):
        return json.loads((self.root / name).read_bytes())

    def book(self):
        return self.read("worldbook/manifest.json")

    def compiled(self):
        return project.assemble_project(self.root)["data"]

    def test_upgrade_preserves_working_text_and_repeats_without_writes(self):
        self.root.mkdir()
        (self.root / "NEXT.md").write_bytes("构想\r\n".encode())
        (self.root / "README.md").write_bytes("草稿\n".encode())
        project.init_project(self.root, "text", name="店")
        custom = project.add_entry(self.root, "常客", ["人物"], constant=False, keys=["阿锦"])
        source = self.root / "worldbook" / custom["file"]
        raw = '\ufeff来客说："你好。"\r\n\r\n'.encode()
        source.write_bytes(raw)
        project.add_kits(self.root, ["mvu-fold"])
        before = {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.root.rglob("*") if p.is_file()}
        project.add_kits(self.root, ["mvu-fold"])
        after = {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(source.read_bytes(), raw)
        self.assertEqual((self.root / "NEXT.md").read_bytes(), "构想\r\n".encode())
        data = self.compiled()
        self.assertEqual(data["extensions"]["world"], "店 v1")
        entries = data["character_book"]["entries"]
        self.assertEqual(next(item["content"] for item in entries if item["comment"] == "常客"), raw.decode())
        self.assertEqual([x["extensions"]["depth"] for x in entries[1:4]], [2, 1, 0])
        self.assertTrue(all(x["extensions"]["scan_depth"] == 2 for x in entries))
        self.assertTrue(all(key in data["extensions"] for key in ("tavern_helper", "regex_scripts")))
        self.assertEqual({kit["id"] for kit in self.read("card.json")["kits"]}, {"mvu-runtime", "mvu-regex", "mvu-fold"})

    def test_offline_export_snapshot_and_explicit_update(self):
        project.init_project(self.root, "mvu", kits=["mvu-fold"])
        baseline = self.compiled()
        with mock.patch.object(card_kits, "KIT_SOURCES", {}):
            self.assertEqual(self.compiled(), baseline)
        local = self.root / "kits/mvu-runtime/runtime.js"
        original = local.read_bytes()
        local.write_bytes(original + b"\n// local edit\n")
        with self.assertRaisesRegex(ProjectError, "runtime.js"):
            project.update_kits(self.root, ["mvu-runtime"])
        self.assertTrue(local.read_bytes().endswith(b"// local edit\n"))
        project.update_kits(self.root, ["mvu-runtime"], force=True)
        self.assertEqual(local.read_bytes(), original)
        self.assertEqual(self.compiled(), baseline)

    def test_upgrade_rolls_back_when_author_already_owns_new_path(self):
        project.init_project(self.root, "text")
        old_card = (self.root / "card.json").read_bytes()
        old_book = (self.root / "worldbook/manifest.json").read_bytes()
        (self.root / "scripts/schema.js").write_bytes(b"// user's file")
        with self.assertRaisesRegex(ProjectError, "schema.js"):
            project.add_kits(self.root, ["mvu-runtime"])
        self.assertEqual((self.root / "card.json").read_bytes(), old_card)
        self.assertEqual((self.root / "worldbook/manifest.json").read_bytes(), old_book)
        self.assertFalse((self.root / "kits").exists())

    def test_late_conflict_rolls_back_created_files(self):
        self.root.mkdir()
        tx = Changes(self.root)
        tx.add("a/new.md", b"first")
        tx.add("b.md", b"second")
        (self.root / "b.md").write_bytes(b"concurrent change")
        with self.assertRaises(FileExistsError):
            tx.commit()
        self.assertFalse((self.root / "a").exists())
        self.assertEqual((self.root / "b.md").read_bytes(), b"concurrent change")

    def test_input_outline_nodes_and_dynamic_record_schema(self):
        cmd = [sys.executable, "-B", str(REPO / "skills/worldbook-design-and-writing/scripts/outline.py"),
               "--format", "json", "--title", "店", "--type", "mvu", "--constant-role", "甲", "--keyword-role", "乙",
               "--world", "市", "世界概况", "--keyword-world", "诺丁学院",
               "--keyword-group", "03_魂兽图鉴", "曼陀罗蛇", "--plot", "圣魂村觉醒篇"]
        plan = json.loads(subprocess.check_output(cmd))
        plan["stateDraft"] = {
            "initial": {"场景": {"天气": "晴"}, "角色": {}, "标签": []},
            "fields": [
                {"path": "/场景/天气", "type": "string", "required": True, "enum": ["晴", "雨"]},
                {"path": "/角色", "type": "record", "required": True,
                 "values": {"type": "object", "properties": {"在场": {"type": "boolean"}, "好感度": {"type": "integer"}}}},
                {"path": "/标签", "type": "array", "required": True, "max": 6, "items": {"type": "string"}},
            ],
        }
        project.init_project(self.root, "mvu", outline=plan)
        native = self.compiled()["character_book"]["entries"]
        self.assertEqual(json.loads(native[0]["content"]), plan["stateDraft"]["initial"])
        schema_js = (self.root / "scripts/schema.js").read_text(encoding="utf-8")
        self.assertIn("z.record(z.string(), z.object(", schema_js)
        self.assertIn("z.array(z.string()).max(6)", schema_js)
        by_comment = {e["comment"]: e for e in native}
        self.assertFalse(by_comment["诺丁学院"]["constant"])
        self.assertEqual(by_comment["诺丁学院"]["keys"], ["诺丁学院"])
        self.assertFalse(by_comment["曼陀罗蛇"]["constant"])
        self.assertTrue(by_comment["圣魂村觉醒篇"]["constant"])

    def test_rejects_broken_outline_without_writing(self):
        bad = dict(schemaVersion=1, id="x", title="项目", cardType="text", nodes=[
            {"id": "x", "parentId": "x", "kind": "group", "title": "A"}])
        with self.assertRaises(ProjectError):
            project.init_project(self.root, "text", outline=bad)
        self.assertFalse(self.root.exists())

    def test_new_role_and_asset_failure_gates_and_zero_script_rejection(self):
        project.init_project(self.root, "mvu")
        path = self.root / "worldbook/manifest.json"
        good = self.book()
        for index, field, value in ((0, "constant", False), (2, "comment", "变量更新规则"),
                                    (3, "extensions", {"position": 1, "depth": 0}),
                                    (3, "extensions", {"position": 4, "depth": 0, "role": 1}),
                                    (3, "extensions", {"position": 4, "depth": -1, "role": 0})):
            changed = copy.deepcopy(good)
            changed["entries"][index]["entry"][field] = value
            path.write_bytes(encoded(changed))
            with self.subTest(field=field, value=value), self.assertRaises(ProjectError):
                self.compiled()
        # Custom non-negative @D depth and EJS projection are allowed!
        custom_book = copy.deepcopy(good)
        custom_book["entries"][1]["entry"]["extensions"] = {"position": 4, "depth": 3, "role": 0}
        path.write_bytes(encoded(custom_book))
        proj_md = self.root / "worldbook" / custom_book["entries"][1]["file"]
        proj_md.write_text("<% const s = getvar('stat_data'); %>\n<status_current_variables><%= JSON.stringify(s) %></status_current_variables>\n", encoding="utf-8")
        self.assertEqual(self.compiled()["character_book"]["entries"][1]["extensions"]["depth"], 3)
        # Commented-out projection macro with empty active output must still be rejected!
        proj_md.write_text("<%# {{format_message_variable::stat_data}} %>\n", encoding="utf-8")
        with self.assertRaises(ProjectError):
            self.compiled()
        path.write_bytes(encoded(good))
        proj_md.write_text("<status_current_variables>\n{{format_message_variable::stat_data}}\n</status_current_variables>\n", encoding="utf-8")

        # P0-1 regression: removing mvu-runtime and lying on a regex provides=["runtime","schema"] MUST FAIL!
        project.remove_kits_cmd(self.root, ["mvu-runtime"])
        card = self.read("card.json")
        (self.root / "regex/fake.json").write_bytes(encoded({
            "id": "fake-rx", "scriptName": "fake", "findRegex": "a", "replaceString": "b",
            "placement": [2], "disabled": False, "markdownOnly": True, "promptOnly": False,
        }))
        card["components"].append({
            "id": "fake-rx", "kind": "regex", "file": "regex/fake.json",
            "enabled": True, "required": True, "provides": ["runtime", "schema"],
        })
        (self.root / "card.json").write_bytes(encoded(card))
        with self.assertRaises(ProjectError):
            self.compiled()

    def test_flexible_regex_order_traditional_fields_v3_use_regex_and_isolated_schema_scope(self):
        self.root.mkdir()
        # Cover containing stale chara payload is automatically stripped during export!
        raw_cover = (PIPELINE / "assets/starter/cover.png").read_bytes()
        dirty_cover = codec.pack_png(raw_cover, {"chara": {"spec": "chara_card_v2", "spec_version": "2.0",
                                                           "data": {"name": "Old", "first_mes": "hi"}}})
        (self.root / "cover.png").write_bytes(dirty_cover)
        project.init_project(self.root, "mvu", name="测试卡", kits=["mvu-hide"])
        # Author defines `const host` inside schema.js without colliding with outer runtime.js `const host`!
        (self.root / "scripts/schema.js").write_text(
            'const host = "local-helper";\nexport function createSchema(z) {\n  return z.object({ [host]: z.string().optional() });\n}\n',
            encoding="utf-8",
        )
        # Register a custom statusbar regex targeting <StatusPlaceHolderImpl/> (default order 50 < display-placeholder 90)
        (self.root / "regex/hud.json").write_bytes(encoded({
            "id": "custom-hud", "scriptName": "自制状态栏", "findRegex": "/<StatusPlaceHolderImpl\\s*\\/\\s*>/gi",
            "replaceString": "<div class='hud'>HUD</div>", "trimStrings": [], "placement": [2],
            "disabled": False, "markdownOnly": True, "promptOnly": False, "runOnEdit": True,
            "substituteRegex": 0, "minDepth": None, "maxDepth": None,
        }))
        project.add_component(self.root, "regex", "regex/hud.json", role="display")
        project.add_greeting(self.root, greeting_id="branch-2", kind="alternate", content="第二开场。")
        card = self.read("card.json")
        card["targetSpec"] = "v3"
        card["metadata"]["description"] = "单角色简介摘要。"
        (self.root / "card.json").write_bytes(encoded(card))

        compiled = self.compiled()
        self.assertEqual(compiled["description"], "单角色简介摘要。")
        self.assertEqual(compiled["alternate_greetings"], ["第二开场。"])
        self.assertTrue(all(e.get("use_regex") is False for e in compiled["character_book"]["entries"]))
        rx_names = [r["scriptName"] for r in compiled["extensions"]["regex_scripts"]]
        self.assertLess(rx_names.index("自制状态栏"), rx_names.index("隐藏状态占位符"))

        # Override order and disable built-in display-placeholder without touching kits/ locked files!
        card = self.read("card.json")
        card["componentOverrides"] = {
            "dfbcedca-f3e3-4c7b-b1c3-4677b71ff5b7": {"enabled": False, "order": 5},
        }
        (self.root / "card.json").write_bytes(encoded(card))
        reordered = self.compiled()["extensions"]["regex_scripts"]
        self.assertEqual(reordered[0]["scriptName"], "隐藏状态占位符")
        self.assertTrue(reordered[0]["disabled"])

        # Export pair & standalone items cleanly
        dest = publish.export(self.root)
        _, exported_shell = codec.open_png((dest / "card.png").read_bytes())
        self.assertEqual(exported_shell, raw_cover)
        wb_item = project.export_item(self.root, worldbook=True)
        self.assertTrue(Path(wb_item["item"]).is_file())
        rx_item = project.export_item(self.root, regex_target="自制状态栏")
        self.assertEqual(json.loads(Path(rx_item["item"]).read_bytes())["id"], "custom-hud")

    def test_unlock_unpacked_card_and_parent_junction_tolerance(self):
        raw_cover = (PIPELINE / "assets/starter/cover.png").read_bytes()
        src = Path(self.scratch.name) / "incoming.png"
        src.write_bytes(codec.pack_png(raw_cover, {"chara": {
            "spec": "chara_card_v2", "spec_version": "2.0",
            "data": {"name": "旧卡", "first_mes": "旧开场", "description": "保留简介",
                     "character_book": {"name": "旧书", "entries": [
                         {"id": 1, "comment": "雪之下雪乃", "content": "设定正文", "keys": ["雪乃"], "constant": False, "enabled": True, "insertion_order": 100}
                     ]}},
        }}))
        real_parent = Path(self.scratch.name) / "real-workspace"
        real_parent.mkdir()
        linked_parent = Path(self.scratch.name) / "linked-workspace"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(linked_parent), str(real_parent)],
                           check=True, capture_output=True)
        else:
            linked_parent.symlink_to(real_parent, target_is_directory=True)
        unpacked = linked_parent / "unpacked"
        codec.unpack(src, unpacked)
        wb = json.loads((unpacked / "worldbook/manifest.json").read_bytes())
        self.assertIn("雪之下雪乃", wb["entries"][0]["file"])
        project.unlock_project(unpacked, card_type="mvu")
        project.add_entry(unpacked, "由比滨结衣", ["角色"], constant=False, keys=["结衣"])
        out = publish.export(unpacked)
        self.assertTrue((out / "card.png").is_file())

    def test_required_native_cosmetic_component_in_a_text_card(self):
        project.init_project(self.root, "text")
        card = self.read("card.json")
        card["components"].append({"id":"q", "kind":"regex", "file":"regex/rule.json", "required":True, "enabled":False})
        (self.root / "card.json").write_bytes(encoded(card))
        with self.assertRaisesRegex(OSError, "rule.json"):
            self.compiled()
        path = self.root / "regex/rule.json"
        path.write_bytes(encoded({"id":"q", "disabled":False, "findRegex":"x", "replaceString":""}))
        with self.assertRaisesRegex(ProjectError, "disabled"):
            self.compiled()
        path.write_bytes(encoded({"id":"q", "disabled":True, "findRegex":"x", "replaceString":""}))
        self.assertTrue(self.compiled()["extensions"]["regex_scripts"][0]["disabled"])

    def test_interchange_schema_and_state_diagnostics(self):
        project.init_project(self.root, "mvu")
        path = self.root / "worldbook/manifest.json"
        book = self.book()
        del book["entries"][0]["entry"]["enabled"]
        path.write_bytes(encoded(book))
        for locale, expected in (("en", "Missing or invalid field enabled"), ("zh-CN", "字段 enabled 缺失")):
            with self.subTest(locale=locale), mock.patch.object(card_messages, "language", locale):
                with self.assertRaisesRegex(ProjectError, expected) as error:
                    self.compiled()
                self.assertIn("state.init", str(error.exception))
        for value, rule in (("invalid", {"enum": ["valid"]}), (12, {"max": 10})):
            kind = "string" if isinstance(value, str) else "integer"
            with self.subTest(kind=kind), self.assertRaises(ProjectError):
                project.draft_schema({"x": value}, [{"path": "/x", "required": True, "type": kind, **rule}])

    def test_closing_script_tag_is_rejected_in_embedded_schema(self):
        project.init_project(self.root, "mvu")
        scripts = self.compiled()["extensions"]["tavern_helper"]["scripts"]
        self.assertNotIn("</script>", "".join(row["content"] for row in scripts))
        js = self.root / "scripts/schema.js"
        js.write_bytes(js.read_bytes() + b'\n// </script>\n')
        with self.assertRaisesRegex(ProjectError, "HTML"):
            self.compiled()

    def test_stage3_regressions_kits_unlock_schema_v3_export_and_rename(self):
        # 1. mvu-fold and mvu-hide are mutually exclusive
        project.init_project(self.root, "mvu", name="Alpha", kits=["mvu-fold"])
        with self.assertRaisesRegex(ProjectError, "mvu-fold"):
            project.add_kits(self.root, ["mvu-hide"])

        # 2. stat_data.<field> projection accepted & top-level import in schema.js rejected
        book = self.book()
        proj_md = self.root / "worldbook" / book["entries"][1]["file"]
        proj_md.write_text("HP: {{format_message_variable::stat_data.hp}}\n", encoding="utf-8")
        self.compiled()
        schema_path = self.root / "scripts/schema.js"
        orig_schema = schema_path.read_text(encoding="utf-8")
        schema_path.write_text('import x from "y";\n' + orig_schema, encoding="utf-8")
        with self.assertRaises(ProjectError):
            self.compiled()
        schema_path.write_text(orig_schema, encoding="utf-8")

        # 3. V3 PNG exports BOTH chara and ccv3 payloads; rename A -> B -> A succeeds
        card = self.read("card.json")
        card["targetSpec"] = "v3"
        (self.root / "card.json").write_bytes(encoded(card))
        first_v3 = publish.export(self.root)
        payloads, _ = codec.open_png((first_v3 / "card.png").read_bytes())
        self.assertEqual(set(payloads.keys()), {"chara", "ccv3"})
        self.assertEqual(payloads["chara"]["spec"], "chara_card_v2")
        self.assertEqual(payloads["ccv3"]["spec"], "chara_card_v3")
        card["metadata"]["name"] = "Beta"
        (self.root / "card.json").write_bytes(encoded(card))
        publish.export(self.root)
        card["metadata"]["name"] = "Alpha"
        card["metadata"]["creator_notes"] = "renamed back"
        (self.root / "card.json").write_bytes(encoded(card))
        self.assertTrue((publish.export(self.root) / "card.png").is_file())

        # 4. export-item refuses overwrite without force=True & exports native standalone World Info format
        wb_out = project.export_item(self.root, worldbook=True)
        wb_payload = json.loads(Path(wb_out["item"]).read_bytes())
        self.assertIsInstance(wb_payload["entries"], dict)
        with self.assertRaises(ProjectError):
            project.export_item(self.root, worldbook=True)
        project.export_item(self.root, worldbook=True, force=True)

        # 5. draft_schema fixes: enum+min rejected, non-empty array items validated, record initial validated, optional object children OK
        with self.assertRaises(ProjectError):
            project.draft_schema({"mood": "happy"}, [{"path": "/mood", "type": "string", "required": True, "enum": ["happy"], "min": 1}])
        with self.assertRaises(ProjectError):
            project.draft_schema({"tags": ["bad"]}, [{"path": "/tags", "type": "array", "required": True, "items": {"type": "string", "enum": ["fire"]}}])
        with self.assertRaises(ProjectError):
            project.draft_schema({"chars": {"a": {"hp": "oops"}}}, [
                {"path": "/chars", "type": "record", "required": True, "values": {"type": "object", "properties": {"hp": {"type": "integer"}}}},
            ])
        opt_js = project.draft_schema({}, [
            {"path": "/party", "type": "object", "required": False},
            {"path": "/party/leader", "type": "string", "required": True},
        ]).decode("utf-8")
        self.assertIn('["party"]: z.object({["leader"]: z.string()}).optional()', opt_js)

        # 6. unlock handles real ST scan_depth: null, disabled empty-keys entry, V1 string tags, tavern_helper.variables, and re-unpacked MVU card
        reunpacked = Path(self.scratch.name) / "reunpacked"
        codec.unpack(first_v3 / "card.png", reunpacked)
        # Inject real-ST quirks into residual & worldbook before unlock
        project.unlock_project(reunpacked, card_type="mvu")
        self.assertTrue((reunpacked / "residual.archive.json").is_file())
        self.assertTrue((publish.export(reunpacked) / "card.png").is_file())

        st_png = Path(self.scratch.name) / "real-st.png"
        raw_cover = (PIPELINE / "assets/starter/cover.png").read_bytes()
        st_png.write_bytes(codec.pack_png(raw_cover, {"chara": {
            "spec": "chara_card_v2", "spec_version": "2.0",
            "data": {
                "name": "RealST", "first_mes": "Hello", "tags": "tag1, tag2",
                "extensions": {"tavern_helper": {"scripts": [], "variables": {"seed": 7}}},
                "character_book": {"name": "RealBook", "entries": [
                    {"id": 0, "comment": "Sep", "content": "---", "keys": [], "constant": False, "enabled": False,
                     "insertion_order": 10, "extensions": {"scan_depth": None}},
                ]},
            },
        }}))
        real_unpacked = Path(self.scratch.name) / "real-unpacked"
        codec.unpack(st_png, real_unpacked)
        unlocked = project.unlock_project(real_unpacked, card_type="text")
        self.assertEqual(unlocked["metadata"]["tags"], ["tag1", "tag2"])
        self.assertEqual(unlocked["capabilities"]["tavernHelperVariables"], {"seed": 7})
        compiled_real = project.assemble_project(real_unpacked)["data"]
        self.assertEqual(compiled_real["extensions"]["tavern_helper"]["variables"], {"seed": 7})
        self.assertEqual(compiled_real["character_book"]["entries"][0]["extensions"]["scan_depth"], 2)


if __name__ == "__main__":
    unittest.main()

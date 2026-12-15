"""Keep the published MVU engineering examples aligned with the real card pipeline."""

import ast
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path


sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
PIPELINE = REPO / "skills/sillytavern-card-pipeline"
GUIDE = REPO / "skills/consult-tavernweave-library/references/st-guides/B1_变量更新规则.md"
FORMAT = PIPELINE / "assets/kits/mvu-worldbook/03-update-format.md"
sys.path.insert(0, str(PIPELINE / "scripts"))

import card_project as project
from card_files import ProjectError


def example(text, marker, language):
    """Extract exactly one marked fenced example, including its original body."""
    begin = f"<!-- {marker}:begin -->"
    end = f"<!-- {marker}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise AssertionError(f"expected one complete {marker} example")
    match = re.search(
        rf"{re.escape(begin)}\s*```{language}\r?\n(.*?)\r?\n```\s*{re.escape(end)}",
        text,
        re.DOTALL,
    )
    if match is None:
        raise AssertionError(f"{marker} must contain one {language} fence")
    return match.group(1)


class ProviderExamples(unittest.TestCase):
    def test_backend_examples_parse_offline(self):
        text = GUIDE.with_name("D3_多模型API适配差异.md").read_text(encoding="utf-8")
        snippets = re.findall(r"^```(python|json)\n(.*?)^```\s*$", text, re.M | re.S)
        self.assertGreaterEqual(sum(language == "json" for language, _ in snippets), 5)
        self.assertGreaterEqual(sum(language == "python" for language, _ in snippets), 4)
        for language, body in snippets:
            with self.subTest(language=language, first=body.splitlines()[0]):
                if language == "json":
                    json.loads(body)
                else:
                    ast.parse(body)
        current = text.split("## 12 请求示例", 1)[1].split("## 13 ", 1)[0]
        self.assertIn("from google import genai", current)
        self.assertIn("client.models.generate_content(", current)
        self.assertNotIn("genai.configure(", current)
        self.assertNotIn("claude-sonnet-4-5-20250929", current)
        self.assertNotIn("<redacted-at-snapshot>", current)


class CardEngineeringExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guide = GUIDE.read_text(encoding="utf-8")
        cls.schema = example(cls.guide, "tw-mvu-3x-schema-example", "javascript")
        cls.initial = json.loads(example(cls.guide, "tw-mvu-3x-initvar-example", "json"))

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name) / "Card"
        project.init_project(self.root, "mvu")

    def install_examples(self):
        (self.root / "scripts/schema.js").write_text(self.schema + "\n", encoding="utf-8")
        manifest = json.loads((self.root / "worldbook/manifest.json").read_text(encoding="utf-8"))
        init = next(row for row in manifest["entries"] if row["role"] == "init")
        init_file = self.root / "worldbook" / init["file"]
        init_file.write_text(json.dumps(self.initial, ensure_ascii=False) + "\n", encoding="utf-8")
        return manifest, init, init_file

    def test_new_examples_compile_into_runtime_and_disabled_init_entry(self):
        manifest, init, _ = self.install_examples()
        self.assertEqual(init["key"], "state.init")
        self.assertFalse(init["entry"]["enabled"])
        self.assertIsInstance(self.initial, dict)
        self.assertEqual(self.initial["环境"]["地点"], "街角花店")
        self.assertEqual(self.initial["角色"]["店主"]["好感"], 20)

        assembled = project.assemble_project(self.root)["data"]
        entries = assembled["character_book"]["entries"]
        compiled_init = next(row for row in entries if row["comment"] == "[InitVar]")
        self.assertFalse(compiled_init["enabled"])
        self.assertEqual(json.loads(compiled_init["content"]), self.initial)
        scripts = json.dumps(assembled["extensions"]["tavern_helper"]["scripts"], ensure_ascii=False)
        self.assertIn("function createSchema(z)", scripts)
        self.assertIn("好感: z.number().int().min(0).max(100)", scripts)
        self.assertIn("createSchema(z)", scripts)
        self.assertEqual(manifest["entries"][0]["role"], "init")

    def test_legacy_card_schema_cannot_replace_new_project_factory(self):
        old_section = self.guide.split("### 7.2 旧卡 zod_schema.js 案例", 1)[1]
        legacy = re.search(r"```javascript\r?\n(.*?)\r?\n```", old_section, re.DOTALL)
        self.assertIsNotNone(legacy, "historical card example should remain available")
        self.assertIn("export const Schema", legacy.group(1))
        (self.root / "scripts/schema.js").write_text(legacy.group(1) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ProjectError, "schema.js"):
            project.assemble_project(self.root)

    def test_initvar_must_be_an_object_and_remain_disabled(self):
        manifest, init, init_file = self.install_examples()
        init_file.write_text("[]\n", encoding="utf-8")
        with self.assertRaises(ProjectError):
            project.assemble_project(self.root)

        init_file.write_text(json.dumps(self.initial, ensure_ascii=False), encoding="utf-8")
        init["entry"]["enabled"] = True
        (self.root / "worldbook/manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        with self.assertRaises(ProjectError):
            project.assemble_project(self.root)

    def test_update_operations_match_the_current_kit_contract(self):
        source = FORMAT.read_text(encoding="utf-8")
        allowed = ("replace", "delta", "insert", "remove")
        forbidden = ("move", "copy", "test")
        rule = re.search(r"仅使用四种操作：(.*?)；严禁使用 (.*?)。", source)
        self.assertIsNotNone(rule, "the kit must state its update-operation boundary")
        self.assertEqual(tuple(re.findall(r"[a-z]+(?=（)", rule.group(1))), allowed)
        self.assertEqual(tuple(re.findall(r"[a-z]+", rule.group(2))), forbidden)
        self.assertIn("<JSONPatch>\n[]\n</JSONPatch>", source)
        self.assertIn("`[mvu_update]变量输出格式`", self.guide)
        current_section = self.guide.split("### 7.1 当前 TW 3.x 新工程最小配对示例", 1)[1].split(
            "### 7.2 旧卡 zod_schema.js 案例", 1
        )[0]
        self.assertIn("模型只输出 `" + " / ".join(allowed) + "`", current_section)
        self.assertIn("禁用 `" + " / ".join(forbidden) + "`", current_section)


if __name__ == "__main__":
    unittest.main()

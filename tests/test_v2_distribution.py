"""Exercise the release checks on the same installation view used by the locale installer."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]


def tool(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


locales = tool("check-codex-locales")


class DistributionTests(unittest.TestCase):
    def test_only_machine_interfaces_are_shared(self):
        en = '```text\nHarbor\n  Cast\n```\nRun `tw_card.py`. $tavern-card-builder'
        zh = '```text\n港口\n  角色\n```\n试用 `tw_card.py` 或再次运行 `tw_card.py`。$tavern-card-builder'
        self.assertEqual(locales.markdown_contract(en), locales.markdown_contract(zh))
        self.assertNotEqual(locales.markdown_contract(en), locales.markdown_contract(zh + " $other-skill"))
        self.assertNotEqual(locales.markdown_contract(en), locales.markdown_contract(zh + " <!-- tw-gate:begin -->"))
        self.assertNotEqual(locales.markdown_contract("[InitVar]"), locales.markdown_contract("初始值"))

    def test_anchors_use_language_selected_at_installation(self):
        with tempfile.TemporaryDirectory() as scratch, mock.patch.object(locales, "ROOT", Path(scratch).resolve()):
            rel = Path("skills/example/SKILL.md")
            overlay = Path(scratch) / "locales/zh-CN"
            page = overlay / rel.parent / "references/page.md"
            page.parent.mkdir(parents=True)
            page.write_text('<a id="stable-target"></a>\n## 状态 表\n## 状态 表\n', encoding="utf-8")
            for anchor in ("stable-target", "状态-表", "状态-表-1"):
                locales.validate_links(rel, overlay, f"[条目](references/page.md#{anchor})")
            with self.assertRaisesRegex(ValueError, "anchor missing"):
                locales.validate_links(rel, overlay, "[条目](references/page.md#absent)")
            with self.assertRaisesRegex(ValueError, "target missing"):
                locales.validate_links(rel, overlay, "[条目](references/missing.md#stable-target)")

    def test_command_contract_accepts_localized_values_and_rejects_wrong_options(self):
        rel = Path("skills/sillytavern-card-pipeline/SKILL.md")
        cmd = 'python -X utf8 "<skill-root>/scripts/tw_card.py" init "<项目>" --type mvu --name "我的卡" --with mvu-fold'
        self.assertEqual(locales.validate_commands(rel, cmd),
                         locales.validate_commands(rel, cmd.replace("我的卡", "My card")))
        with self.assertRaisesRegex(ValueError, "unknown kit ID"):
            locales.validate_commands(rel, cmd.replace("mvu-fold", "nonexistent-kit"))
        with self.assertRaisesRegex(ValueError, "unknown CLI option"):
            locales.validate_commands(rel, cmd.replace("--name", "--undefined"))
        with self.assertRaisesRegex(ValueError, "unknown CLI option"):
            locales.validate_commands(rel, cmd.replace(" init ", " check "))
        with self.assertRaisesRegex(ValueError, "missing command script"):
            locales.validate_commands(rel, cmd.replace("tw_card.py", "typo.py"))

    def test_message_keys_and_format_fields_are_checked(self):
        with tempfile.TemporaryDirectory() as scratch:
            skill = Path(scratch)
            messages = skill / "assets/i18n"
            messages.mkdir(parents=True)
            (skill / "scripts").mkdir()
            (skill / "scripts/cli.py").write_text('tr("E", path=path)', encoding="utf-8")
            (messages / "messages.en.json").write_text('{"E":"failed {path}"}', encoding="utf-8")
            zh = messages / "messages.zh-CN.json"
            zh.write_text('{"E":"失败 {path}"}', encoding="utf-8")
            locales.check_messages(skill)
            zh.write_text('{"E":"失败 {file}"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "placeholders"):
                locales.check_messages(skill)
            zh.write_text('{}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "keys differ"):
                locales.check_messages(skill)

if __name__ == "__main__":
    unittest.main()

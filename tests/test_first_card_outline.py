"""Verify the published outline command using only Python's standard library."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/worldbook-design-and-writing/scripts/outline.py"


def run_outline(*args, script=SCRIPT):
    return subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True,
                          check=True, encoding="utf-8").stdout


class OutlineTests(unittest.TestCase):
    def test_text_single_role_and_safe_labels(self):
        name = '夏["Lin"] <br> #quot; ` %%'
        args = ("--language", "en", "--type", "text", "--title", "Working night", "--role", name)
        diagram = run_outline(*args)
        self.assertTrue(diagram.startswith("flowchart TD\n"))
        self.assertEqual(len(diagram.splitlines()), 4)
        self.assertIn("夏#91;#34;Lin#34;#93; #60;br#62; #35;quot#59; #96; #37;#37;", diagram)
        self.assertIn(name + " · constant profile", run_outline(*args, "--text"))
        self.assertNotIn("Variables", diagram)
        self.assertNotIn("overview", diagram)

    def test_variable_multicast_and_independent_story(self):
        args = ("--language", "en", "--title", "Night ferry", "--type", "variable", "--role", "Pilot", "--role",
                "Cook", "--world", "Island", "Tickets", "--world", "Island", "Tides")
        tree = run_outline(*args, "--text")
        self.assertIn("├─ Variables\n│  ├─ [InitVar] · included, disabled by default", tree)
        self.assertEqual(tree.count("constant, enabled"), 4)
        self.assertEqual(tree.count("keyword profile"), 2)
        self.assertIn("├─ Cast overview", tree)
        self.assertEqual(tree.count("Island"), 1)
        self.assertIn("├─ Tickets\n      └─ Tides", tree)
        expanded = run_outline(*args, "--story", "Search", "Lost ticket", "--text")
        self.assertIn("└─ Optional story\n   └─ Search\n      └─ Lost ticket", expanded)
        self.assertNotIn("Lost ticket", tree)

    def test_installed_language_and_storage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / "skills/worldbook-design-and-writing/scripts/outline.py"
            script.parent.mkdir(parents=True)
            for file in (SCRIPT, SCRIPT.with_name("outline-labels.json")):
                shutil.copy(file, script.parent)
            (root / ".tavernweave-language.json").write_text(json.dumps({"language": "zh-CN"}))
            files = set(root.rglob("*"))
            args = ("--title", "渡口", "--type", "variable", "--role", "船工", "--text")
            tree = run_outline(*args, script=script)
            self.assertIn("[InitVar] · 初始化变量，随卡保留，默认关闭", tree)
            self.assertEqual(tree.count("常驻开启"), 3)
            self.assertIn("船工 · 角色档案，常驻", tree)
            self.assertNotIn("登场人物速览", tree)
            self.assertIn("included, disabled", run_outline(*args, "--language", "en", script=script))
            self.assertEqual(files, set(root.rglob("*")))

    def test_text_multi_and_variable_single_in_both_views(self):
        for kind, roles in (("text", ["甲", "乙"]), ("variable", ["甲"])):
            args = ["--title", "船", "--language", "zh-CN", "--type", kind]
            for name in roles:
                args.extend(("--role", name))
            for view in ([], ["--text"]):
                output = run_outline(*args, *view)
                self.assertEqual("初始化变量" in output, kind == "variable")
                self.assertEqual("登场人物速览" in output, len(roles) > 1)


    def test_explicit_activation_without_a_cast_requirement(self):
        args = ["--title", "商店", "--type", "mvu", "--format", "json"]
        empty = json.loads(run_outline(*args))
        self.assertFalse(any(row["id"] == "cast" for row in empty["nodes"]))
        self.assertEqual([row["role"] for row in empty["nodes"] if row["kind"] == "entry"],
                         ["init", "projection", "rules", "format"])
        mixed = json.loads(run_outline(*args, "--constant-role", "甲", "--constant-role", "乙",
                                      "--keyword-role", "丙"))
        nodes = {row["title"]: row for row in mixed["nodes"]}
        self.assertEqual([nodes[k]["activation"] for k in ("甲", "乙", "丙")], ["constant", "constant", "keyword"])
        self.assertEqual(nodes["丙"]["keys"], ["丙"])


if __name__ == "__main__":
    unittest.main()

"""Portable installation contracts; all writes stay inside temporary fixtures."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/install-codex-skills.py"
SPEC = importlib.util.spec_from_file_location("codex_skill_install", SCRIPT)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="tw-codex-install-", dir=os.environ.get("TW_TEST_ROOT"))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "source"
        self.target = self.root / "project with spaces" / ".agents" / "skills"
        self.names = ["one", "two"]
        for name in self.names:
            folder = self.source / "skills" / name
            (folder / "references").mkdir(parents=True)
            (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Test {name}\n---\n", encoding="utf-8")
            (folder / "references" / "sample.txt").write_text(f"resource {name}\n", encoding="utf-8")
        self.manifest = {
            "version": "2.3.0", "skills": self.names, "skillCount": 2,
            "requiredPaths": ["skills/one/references/sample.txt"],
        }
        self.save_manifest()

    def save_manifest(self):
        (self.source / "tavernweave-install-manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def install(self, **options):
        return installer.operate(self.source, self.target, **options)

    def test_preview_and_missing_verify_write_nothing(self):
        before = sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))
        self.assertEqual(self.install()["status"], "preview")
        self.assertEqual(self.install(verify=True)["status"], "verification-failed")
        self.assertEqual(before, sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")))

    def test_complete_install_verify_and_idempotency(self):
        result = self.install(apply=True)
        self.assertEqual(result["matchedSkills"], 2)
        self.assertIsNone(result["backup"])
        self.assertEqual(result["hostDiscovery"], "not-verified")
        self.assertEqual(self.install(verify=True)["status"], "verified")
        original_mtime = (self.target / "one/SKILL.md").stat().st_mtime_ns
        self.assertEqual(self.install(apply=True)["status"], "unchanged")
        self.assertEqual((self.target / "one/SKILL.md").stat().st_mtime_ns, original_mtime)
        self.assertEqual(sorted(p.name for p in self.target.parent.iterdir()), ["skills"])

    def test_changed_skills_require_replace_and_backup_is_outside_scan(self):
        self.install(apply=True)
        user_file = self.target / "one/references/sample.txt"
        user_file.write_text("local edits", encoding="utf-8")
        unrelated = self.target / "my-private-skill"
        unrelated.mkdir()
        (unrelated / "SKILL.md").write_text("leave me", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "--replace"):
            self.install(apply=True)
        self.assertEqual(user_file.read_text(), "local edits")
        result = self.install(apply=True, replace=True)
        backup = Path(result["backup"])
        self.assertNotIn(self.target, backup.parents)
        self.assertEqual((backup / "one/references/sample.txt").read_text(), "local edits")
        self.assertEqual((unrelated / "SKILL.md").read_text(), "leave me")
        self.assertEqual(self.install(verify=True)["status"], "verified")

    def test_restore_existing_tree_after_partial_swap_failure(self):
        self.install(apply=True)
        for name in self.names:
            (self.target / name / "SKILL.md").write_text(f"old {name}", encoding="utf-8")
        rename = Path.rename

        def fail_second_stage(path, target):
            if path.parent.name == "stage" and path.name == "two":
                raise OSError("simulated rename failure")
            return rename(path, target)

        with mock.patch.object(Path, "rename", fail_second_stage):
            with self.assertRaisesRegex(OSError, "simulated"):
                self.install(apply=True, replace=True)
        for name in self.names:
            self.assertEqual((self.target / name / "SKILL.md").read_text(), f"old {name}")
        self.assertEqual(sorted(p.name for p in self.target.parent.iterdir()), ["skills"])

    def test_concurrent_changed_content_is_not_replaced(self):
        self.install(apply=True)
        user_file = self.target / "one/SKILL.md"
        user_file.write_text("old edit", encoding="utf-8")
        copytree = shutil.copytree

        def edit_during_stage(*args, **kwargs):
            result = copytree(*args, **kwargs)
            user_file.write_text("new concurrent edit", encoding="utf-8")
            return result

        with mock.patch.object(installer.shutil, "copytree", edit_during_stage):
            with self.assertRaisesRegex(ValueError, "changed while staging"):
                self.install(apply=True, replace=True)
        self.assertEqual(user_file.read_text(), "new concurrent edit")

    def test_cleanup_failure_reports_installed_state_and_retained_backup(self):
        self.install(apply=True)
        (self.target / "one/SKILL.md").write_text("old one", encoding="utf-8")
        rmtree = shutil.rmtree

        def fail_stage_cleanup(path, *args, **kwargs):
            if Path(path).name == "stage":
                raise OSError("simulated cleanup failure")
            return rmtree(path, *args, **kwargs)

        with mock.patch.object(installer.shutil, "rmtree", fail_stage_cleanup):
            result = self.install(apply=True, replace=True)
        self.assertEqual(result["status"], "installed-with-cleanup-warning")
        self.assertTrue(Path(result["retainedWorkDirectory"]).is_dir())
        self.assertEqual((Path(result["backup"]) / "one/SKILL.md").read_text(), "old one")
        self.assertEqual(self.install(verify=True)["status"], "verified")

    def test_reject_source_target_wrong_name_and_non_directory_collision(self):
        for target in (self.source / "skills", self.source / "nested/skills", self.root, self.root / "not-skills"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                installer.operate(self.source, target, apply=True)
        self.target.mkdir(parents=True)
        (self.target / "one").write_text("not a directory")
        with self.assertRaisesRegex(ValueError, "not a directory"):
            self.install(apply=True, replace=True)

    def test_reject_manifest_traversal_count_and_required_resource_drift(self):
        cases = [
            {"skills": ["../escape", "two"]},
            {"skillCount": 3},
            {"requiredPaths": ["skills/../outside"]},
            {"requiredPaths": ["skills/one/missing.txt"]},
        ]
        initial = self.manifest.copy()
        for change in cases:
            self.manifest = {**initial, **change}
            self.save_manifest()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.install(apply=True)
            self.assertFalse(self.target.exists())

    def test_reject_symlinked_parent_and_skill(self):
        real = self.root / "real"
        real.mkdir()
        link = self.root / "linked"
        try:
            link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("This platform cannot create symlinks in the fixture")
        with self.assertRaisesRegex(ValueError, "Linked path"):
            installer.operate(self.source, link / "skills", apply=True)
        self.target.mkdir(parents=True)
        (self.target / "one").symlink_to(self.source / "skills/one", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Linked path"):
            self.install(apply=True, replace=True)

    def enable_languages(self):
        self.manifest["codexSkillLanguages"] = ["zh-CN", "en"]
        self.save_manifest()
        for name in self.names:
            ui = Path(name, "agents/openai.yaml")
            (self.source / "skills" / ui).parent.mkdir()
            (self.source / "skills" / ui).write_text(f"display_name: {name}", encoding="utf-8")
            base = self.source / "locales/zh-CN/skills" / name
            (base / "agents").mkdir(parents=True)
            (base / "SKILL.md").write_text(f"---\nname: {name}\ndescription: 中文\n---\n测试", encoding="utf-8")
            (base / "agents/openai.yaml").write_text("display_name: 中文", encoding="utf-8")
        (self.source / "locales/en/skills").mkdir(parents=True)

    def test_language_selection_switch_upgrade_and_restore(self):
        self.enable_languages()
        self.assertEqual(self.install()["language"], "zh-CN")
        cli = subprocess.run([sys.executable, str(SCRIPT), "--plugin-root", str(self.source),
                              "--target", str(self.target)], capture_output=True,
                             env={**os.environ, "PYTHONIOENCODING": "ascii"})
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)["availableLanguages"]["zh-CN"], "简体中文")
        self.assertFalse(self.target.parent.exists())
        first = self.install(apply=True)
        self.assertEqual(first["language"], "zh-CN")
        self.assertEqual(set(p.name for p in self.target.iterdir()), set(self.names))
        with self.assertRaisesRegex(ValueError, "--replace"):
            self.install(apply=True, language="en")
        self.assertEqual(self.install(verify=True, language="en")["status"], "verification-failed")
        switch = self.install(apply=True, replace=True, language="en")
        self.assertEqual(self.install(verify=True)["language"], "en")
        self.assertIn("Test one", (self.target / "one/SKILL.md").read_text(encoding="utf-8"))
        self.manifest["version"] = "2.4.0"
        self.save_manifest()
        upgrade = self.install(apply=True)
        self.assertEqual(upgrade["language"], "en")
        self.assertEqual(self.install(verify=True)["status"], "verified")
        with self.assertRaisesRegex(ValueError, "changed after"):
            installer.restore(self.source, self.target, switch["backup"], apply=True)
        self.assertEqual(installer.restore(self.source, self.target, upgrade["backup"], apply=True)["status"], "rolled-back")
        self.manifest["version"] = "2.3.0"
        self.save_manifest()
        self.assertEqual(self.install(verify=True)["status"], "verified")
        current = self.target / "one/SKILL.md"
        original = current.read_bytes()
        current.write_text("later edit")
        with self.assertRaisesRegex(ValueError, "changed since"):
            installer.restore(self.source, self.target, switch["backup"], apply=True)
        current.write_bytes(original)
        self.assertEqual(installer.restore(self.source, self.target, switch["backup"])["status"], "rollback-preview")
        self.assertEqual(installer.restore(self.source, self.target, switch["backup"], apply=True)["status"], "rolled-back")
        self.assertEqual(self.install(verify=True)["language"], "zh-CN")
        self.assertEqual(self.install(verify=True)["status"], "verified")
        self.assertEqual(set(p.name for p in self.target.iterdir()), set(self.names))

    def test_legacy_upgrade_and_failure_to_write_language_record(self):
        self.install(apply=True)
        self.enable_languages()
        # Legacy pre-bilingual English directory retains English on upgrade unless --language zh-CN is passed.
        self.assertEqual(self.install()["language"], "en")
        with mock.patch.object(installer.os, "replace", side_effect=OSError("state write failed")):
            with self.assertRaisesRegex(OSError, "state write failed"):
                self.install(language="zh-CN", apply=True, replace=True)
        self.assertIn("Test one", (self.target / "one/SKILL.md").read_text(encoding="utf-8"))
        self.assertIsNone(installer.read_language(self.target))
        self.install(apply=True, replace=True)
        self.assertEqual(installer.read_language(self.target)["language"], "en")
        record = self.target.parent / installer.LANGUAGE_RECORD
        record.write_text('{"schemaVersion":1, "language":"unknown"}')
        with self.assertRaisesRegex(ValueError, "Invalid installation language record"):
            self.install(apply=True)

    def test_locale_cannot_substitute_scripts_or_omit_metadata(self):
        self.enable_languages()
        base = self.source / "locales/zh-CN/skills/one"
        malicious = base / "script.py"
        malicious.write_text("pass")
        with self.assertRaisesRegex(ValueError, "cannot replace executable"):
            self.install(apply=True)
        malicious.unlink()
        (base / "agents/openai.yaml").unlink()
        with self.assertRaisesRegex(ValueError, "Missing Chinese"):
            self.install(apply=True)
        self.assertFalse(self.target.exists())

    def test_cli_verify_exit_status(self):
        command = [sys.executable, str(SCRIPT), "--plugin-root", str(self.source), "--target", str(self.target), "--verify"]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
        self.install(apply=True)
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "verified")


class RepositoryContracts(unittest.TestCase):
    def test_reviewed_language_sources_and_command_parity(self):
        check = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/check-codex-locales.py")],
                               capture_output=True, encoding="utf-8")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)


    def test_all_entrypoint_resources_resolve_inside_the_installed_skills_tree(self):
        source, manifest, hashes = installer.source_inventory(ROOT)
        self.assertEqual(len(hashes), manifest["skillCount"])
        skills = source / "skills"
        for name in hashes:
            entry = skills / name / "SKILL.md"
            text = entry.read_text(encoding="utf-8")
            self.assertRegex(text, rf"\A---\nname: {re.escape(name)}\n")
            ui = (skills / name / "agents/openai.yaml").read_text(encoding="utf-8")
            self.assertIn(f"${name}", ui)
            for link in re.findall(r"\]\(([^)\s]+)(?:\s+[^)]*)?\)", text):
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                target = (entry.parent / unquote(parsed.path)).resolve()
                self.assertIn(skills, target.parents, f"{entry}: escapes skills-only installation: {link}")
                self.assertTrue(target.exists(), f"{entry}: missing resource: {link}")

    def test_skill_only_install_retains_sibling_resources_and_runs_router(self):
        for lang in ("zh-CN", "en"):
            with self.subTest(language=lang), tempfile.TemporaryDirectory(prefix=f"tw-codex-full-{lang}-", dir=os.environ.get("TW_TEST_ROOT")) as temp:
                base = Path(temp).resolve()
                target = base / ".agents/skills"
                result = installer.operate(ROOT, target, apply=True, language=lang)
                self.assertEqual(result["matchedSkills"], 24)
                self.assertEqual(result["language"], lang)
                self.assertEqual(installer.operate(ROOT, target, verify=True)["status"], "verified")
                if shutil.which("node"):
                    validate_lib = subprocess.run([
                        "node", str(target / "consult-tavernweave-library/scripts/validate-library.mjs"),
                    ], cwd=base, capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(validate_lib.returncode, 0, validate_lib.stdout + validate_lib.stderr)
                    diagnostic = subprocess.run([
                        "node", str(target / "consult-tavernweave-library/scripts/check-client.mjs"),
                        "--root", str(target), "--root", str(target.parent),
                    ], cwd=base, capture_output=True, text=True, encoding="utf-8", check=True)
                    report = json.loads(diagnostic.stdout)
                    self.assertEqual(report["reference"]["version"], result["version"])
                    self.assertFalse(report["multipleCopies"])
                    self.assertFalse(report["hostVerified"])
                    self.assertTrue(all(not row["issues"] for row in report["roots"]), report)
                    query = subprocess.run([
                        "node", str(target / "consult-tavernweave-library/scripts/query-library.mjs"),
                        "--skill", "tavern-card-builder", "--intent", "rolecard", "--limit", "1",
                    ], cwd=base, capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(query.returncode, 0, query.stderr)
                    self.assertIn("tavern-card-builder", query.stdout)
                    policy = subprocess.run([
                        "node", "--test", str(target / "rewrite-natural-prose/tests/policy.test.mjs"),
                    ], cwd=base, capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(policy.returncode, 0, policy.stdout + policy.stderr)
                    builder = target / "tavern-card-builder"
                    self.assertFalse((builder / "scripts/validate-creative-authority.mjs").exists())
                    self.assertFalse((target / "activate-tavernweave-soul/scripts/resolve-soul-command.mjs").exists())
                    self.assertFalse((target / "sillytavern-component-update/scripts/plan-component-update.mjs").exists())


if __name__ == "__main__":
    unittest.main()

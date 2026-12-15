"""Focused offline tests for the committed-source plugin packager."""

import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build-plugin-packages.py"
SPEC = importlib.util.spec_from_file_location("build_plugin_packages", SCRIPT)
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)

OCE_FILES = {
    "skills/sillytavern-runtime-debug/scripts/oce-console.mjs": b"// OCE console fixture\n",
    "skills/sillytavern-runtime-debug/scripts/oce-console.cmd": b"@echo off\nrem OCE console fixture\n",
    "skills/sillytavern-runtime-debug/scripts/oce-console.html": b"<!doctype html><title>OCE fixture</title>\n",
    "skills/sillytavern-runtime-debug/scripts/oce-lan-bridge.mjs": b"// OCE LAN bridge fixture\n",
    "skills/sillytavern-runtime-debug/references/oce-lan-pin-debug.md": b"# OCE LAN PIN fixture\n",
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout.decode().strip()


class PackageTests(unittest.TestCase):
    def setUp(self):
        external = os.environ.get("TW_TEST_ROOT")
        if external:
            Path(external).mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="tw-plugin-test-", dir=external)
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "source"
        self.repo.mkdir()
        self.output = self.base / "result"
        skills = ["consult-tavernweave-library"] + [f"skill-{index:02}" for index in range(21)]
        for skill in skills:
            path = self.repo / "skills" / skill / "SKILL.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {skill}\n", encoding="utf-8")
        runtime = self.repo / "skills/consult-tavernweave-library/references/plugin-runtime.md"
        runtime.parent.mkdir(parents=True, exist_ok=True)
        runtime.write_text("Plugin runtime reference\n", encoding="utf-8")
        for name in packager.COMMON_FILES | packager.CODEX_ONLY | {"docs/plugin-guide.md", "host-adapters/map.json"}:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture {name}\n", encoding="utf-8")
        self.install = {
            "package": "tavernweave-agent-skills", "version": "1.9.1", "skillCount": 22,
            "skills": sorted(skills),
            "requiredPaths": ["docs/plugin-guide.md", "skills/consult-tavernweave-library/references/plugin-runtime.md"],
            "hostFrontDoor": {"version": "1.9.1", "requiredSourcePaths": ["host-adapters/map.json"]},
        }
        self.codex = {
            "name": "tavernweave-agent-skills", "version": "1.9.1", "description": "Fixture plugin",
            "author": {"name": "Fixture"}, "skills": "./skills/",
            "extensions": {"com.openai": {"onboardingSkill": "./skills/consult-tavernweave-library/SKILL.md"}},
            "interface": {"displayName": "TavernWeave", "shortDescription": "22 Skills",
                          "longDescription": "Fixture package", "developerName": "Fixture",
                          "category": "Developer Tools", "capabilities": ["Write"]},
        }
        self.claude = {"name": "tavernweave-agent-skills", "version": "1.9.1",
                       "description": "Fixture plugin", "author": {"name": "Fixture"}}
        self.save_manifests()
        git(self.repo, "init", "-q")
        self.commit()

    def save_manifests(self):
        write_json(self.repo / "tavernweave-install-manifest.json", self.install)
        write_json(self.repo / ".codex-plugin/plugin.json", self.codex)
        write_json(self.repo / ".claude-plugin/plugin.json", self.claude)

    def commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "-qm", "fixture")
        return git(self.repo, "rev-parse", "HEAD")

    def add_oce_fixture(self):
        skill = "sillytavern-runtime-debug"
        target = self.repo / "skills" / skill / "SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"# {skill}\n", encoding="utf-8")
        self.install["skills"] = sorted([*self.install["skills"], skill])
        self.install["skillCount"] = len(self.install["skills"])
        for relative, data in OCE_FILES.items():
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.install["requiredPaths"].extend(OCE_FILES)

    def test_build_uses_committed_bytes_and_separate_manifests(self):
        commit = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "README.md").write_text("uncommitted replacement\n", encoding="utf-8")
        receipt = packager.build(self.repo, commit, self.output)
        self.assertEqual(receipt["sourceCommit"], commit)
        codex_zip = self.output / "TavernWeave-Codex-v1.9.1.zip"
        claude_zip = self.output / "TavernWeave-Claude-ZCode-v1.9.1.zip"
        with zipfile.ZipFile(codex_zip) as codex, zipfile.ZipFile(claude_zip) as claude:
            common = packager.ROOT + "README.md"
            self.assertEqual(codex.read(common), b"fixture README.md\n")
            self.assertEqual(claude.read(common), codex.read(common))
            for name in packager.CODEX_ONLY:
                self.assertIn(packager.ROOT + name, codex.namelist())
                self.assertNotIn(packager.ROOT + name, claude.namelist())
            self.assertIn(packager.ROOT + packager.MANIFESTS["Codex"], codex.namelist())
            self.assertNotIn(packager.ROOT + packager.MANIFESTS["Claude-ZCode"], codex.namelist())
            self.assertIn(packager.ROOT + packager.MANIFESTS["Claude-ZCode"], claude.namelist())
            self.assertNotIn(packager.ROOT + "plugin.json", claude.namelist())
            portable = json.loads(codex.read(packager.ROOT + "plugin.json"))
            legacy = json.loads(codex.read(packager.ROOT + packager.MANIFESTS["Codex"]))
            self.assertEqual(portable["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
            self.assertEqual(set(portable), {"$schema", "name", "version", "description", "author", "extensions"})
            for field in ("name", "version", "description", "author"):
                self.assertEqual(portable[field], legacy[field])
            self.assertEqual(portable["extensions"], {"com.openai": {
                "interface": legacy["interface"],
                "onboardingSkill": legacy["extensions"]["com.openai"]["onboardingSkill"],
            }})
        inventory = json.loads((self.output / "archive-inventory.json").read_text(encoding="utf-8"))
        generated = [item for item in inventory["Codex"] if item["gitBlob"] is None]
        self.assertEqual([item["path"] for item in generated], ["plugin.json"])
        self.assertEqual(generated[0]["derivedFrom"], packager.MANIFESTS["Codex"])
        marketplace = json.loads((self.output / "TavernWeave-ZCode-marketplace-v1.9.1.json").read_text(encoding="utf-8"))
        self.assertEqual(marketplace["plugins"][0]["source"], {
            "source": "github", "repo": "LiarMTTT/TavernWeave", "ref": "v1.9.1",
        })
        self.assertIn(receipt["archives"]["Claude-ZCode"]["sha256"] + "  " + claude_zip.name,
                      (self.output / "SHA256SUMS.txt").read_text(encoding="utf-8"))
        self.assertEqual(len((self.output / "SHA256SUMS.txt").read_text().splitlines()), 3)
        with self.assertRaisesRegex(ValueError, "already exists"):
            packager.build(self.repo, commit, self.output)

    def test_oce_debug_payload_uses_declared_committed_bytes(self):
        self.add_oce_fixture()
        self.save_manifests()
        commit = self.commit()
        # A candidate edit after the fixture commit must not leak into either ZIP.
        (self.repo / "skills/sillytavern-runtime-debug/scripts/oce-console.mjs").write_bytes(b"uncommitted edit\n")
        packager.build(self.repo, commit, self.output)
        for host in ("Codex", "Claude-ZCode"):
            archive = self.output / f"TavernWeave-{host}-v1.9.1.zip"
            with self.subTest(host=host), zipfile.ZipFile(archive) as bundle:
                manifest = json.loads(bundle.read(packager.ROOT + "tavernweave-install-manifest.json"))
                self.assertTrue(OCE_FILES.keys() <= set(manifest["requiredPaths"]))
                for relative, expected in OCE_FILES.items():
                    self.assertEqual(bundle.read(packager.ROOT + relative), expected, relative)

    def test_portable_manifest_never_silently_loses_host_settings(self):
        self.codex["extensions"]["com.openai"]["hooks"] = "./hooks/hooks.json"
        with self.assertRaisesRegex(ValueError, "unmapped Codex"):
            packager.codex_portable_manifest(self.codex)

    def test_claude_plugin_components_ship_only_in_claude_zip(self):
        for name in ("hooks/hooks.json", "hooks/session-start-front-door.mjs", "agents/tavernweave.md"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture {name}\n", encoding="utf-8")
        self.install["claudePlugin"] = {
            "hooks": "hooks/hooks.json", "frontDoorHook": "hooks/session-start-front-door.mjs",
            "presetAgent": "agents/tavernweave.md", "presetAgentId": "tavernweave-agent-skills:tavernweave",
        }
        self.save_manifests()
        commit = self.commit()
        packager.build(self.repo, commit, self.output)
        with zipfile.ZipFile(self.output / "TavernWeave-Codex-v1.9.1.zip") as codex, \
                zipfile.ZipFile(self.output / "TavernWeave-Claude-ZCode-v1.9.1.zip") as claude:
            for name in ("hooks/hooks.json", "agents/tavernweave.md"):
                self.assertIn(packager.ROOT + name, claude.namelist())
                self.assertNotIn(packager.ROOT + name, codex.namelist())
        self.install["claudePlugin"]["presetAgentId"] = "tavernweave-agent-skills:other"
        self.save_manifests()
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "preset agent id"):
            packager.build(self.repo, commit, self.base / "agent-id-drift")

    def test_skill_inventory_scales_and_rejects_manifest_drift(self):
        added = "worldbook-design-and-writing"
        target = self.repo / "skills" / added / "SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_text("# Worldbook design and writing\n", encoding="utf-8")
        self.install["skills"] = sorted(self.install["skills"] + [added])
        self.install["skillCount"] = len(self.install["skills"])
        self.save_manifests()
        commit = self.commit()
        receipt = packager.build(self.repo, commit, self.output)
        self.assertEqual(receipt["skillCount"], 23)
        self.assertIn("23 native Skills", receipt["checks"])
        self.install["skillCount"] = 22
        self.save_manifests()
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "declared Skills do not match"):
            packager.build(self.repo, commit, self.base / "drift-result")

    def test_codex_locale_payload_is_complete_and_source_checked(self):
        self.install["codexSkillLanguages"] = ["zh-CN", "en"]
        for script in packager.CODEX_LOCALE_FILES:
            (self.repo / script).write_bytes(b"# test validator\n")
        self.save_manifests()
        sources = {}
        def localize(relative, languages):
            source = self.repo / relative
            if not source.is_file():
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b"Original resource\n")
            sources[relative] = hashlib.sha256(source.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            for language in languages:
                out = self.repo / "locales" / language / relative
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(f"{language} localized resource\n", encoding="utf-8")

        for name in self.install["skills"]:
            localize(f"skills/{name}/SKILL.md", ["zh-CN"])
            localize(f"skills/{name}/agents/openai.yaml", ["zh-CN"])
        localize("skills/consult-tavernweave-library/SKILL.md", ["en"])
        localize("host-adapters/tavernweave-front-door.md", ["zh-CN", "en"])
        write_json(self.repo / "locales/reviewed-sources.json", sources)
        write_json(self.repo / "locales/authoring-rules.json", {})
        commit = self.commit()
        packager.build(self.repo, commit, self.output)
        with zipfile.ZipFile(self.output / "TavernWeave-Codex-v1.9.1.zip") as codex, \
                zipfile.ZipFile(self.output / "TavernWeave-Claude-ZCode-v1.9.1.zip") as claude:
            self.assertIn(packager.ROOT + "locales/reviewed-sources.json", codex.namelist())
            self.assertIn(packager.ROOT + "locales/reviewed-sources.json", claude.namelist())
            self.assertIn(packager.ROOT + "scripts/install-codex-skills.py", claude.namelist())
            self.assertNotIn(packager.ROOT + "scripts/register-local.ps1", claude.namelist())
        malicious = self.repo / "locales/zh-CN/skills/consult-tavernweave-library/evil.py"
        malicious.write_text("print('bad')\n", encoding="utf-8")
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "cannot replace executable"):
            packager.build(self.repo, commit, self.base / "malicious-locale")
        malicious.unlink()
        (self.repo / "host-adapters/tavernweave-front-door.md").write_bytes(b"Changed common rule\n")
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "stale locale revision"):
            packager.build(self.repo, commit, self.base / "stale-package")

    def test_antigravity_plugin_zips_are_built_and_localized(self):
        self.add_oce_fixture()
        self.install["codexSkillLanguages"] = ["zh-CN", "en"]
        for script in packager.CODEX_LOCALE_FILES:
            (self.repo / script).write_bytes(b"# validator\n")
        (self.repo / "scripts/build-antigravity-plugin.mjs").write_bytes(b"// agy builder\n")
        (self.repo / "host-adapters/antigravity/logo.svg").parent.mkdir(parents=True, exist_ok=True)
        (self.repo / "host-adapters/antigravity/logo.svg").write_bytes(b"<svg/>\n")
        (self.repo / "host-adapters/antigravity/README.md").write_bytes(b"# AGY Guide\n")
        (self.repo / "host-adapters/antigravity/tavernweave.md").write_bytes(b"---\nname: tavernweave\ndescription: EN\n---\nEN\n")
        (self.repo / "host-adapters/antigravity/tavernweave.zh-CN.md").write_bytes(b"---\nname: tavernweave\ndescription: ZH\n---\nZH\n")
        write_json(self.repo / "host-adapters/antigravity/plugin.template.json", {
            "name": "tavernweave-agent-skills", "author": {"name": "Fixture"},
        })
        write_json(self.repo / "host-adapters/antigravity/i18n.json", {
            "zh-CN": {"displayName": "TW中文", "description": "中文描述", "suggestedPrompts": ["你好"],
                      "presetAgent": "host-adapters/antigravity/tavernweave.zh-CN.md", "adapterRule": "## AGY 中文"},
            "en": {"displayName": "TW EN", "description": "EN desc", "suggestedPrompts": ["Hello"],
                   "presetAgent": "host-adapters/antigravity/tavernweave.md", "adapterRule": "## AGY EN"},
        })
        self.install["hostFrontDoor"]["managedBlock"] = "host-adapters/tavernweave-front-door.md"
        (self.repo / "host-adapters/tavernweave-front-door.md").write_text(
            "<!-- tavernweave-host-front-door:begin version=1.9.1 -->\nBase\n<!-- tavernweave-host-front-door:end -->\n",
            encoding="utf-8",
        )
        self.install["antigravityPlugin"] = {
            "status": "plugin-bundle",
            "packageManifest": "host-adapters/antigravity/plugin.template.json",
            "logo": "host-adapters/antigravity/logo.svg",
            "i18n": "host-adapters/antigravity/i18n.json",
            "presetAgent": "host-adapters/antigravity/tavernweave.md",
            "presetAgentZhCN": "host-adapters/antigravity/tavernweave.zh-CN.md",
            "guide": "host-adapters/antigravity/README.md",
            "buildScript": "scripts/build-antigravity-plugin.mjs",
            "frontDoor": "rules/AGENTS.md",
        }
        sources = {}
        def localize(relative, languages):
            source = self.repo / relative
            if not source.is_file():
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b"Original resource\n")
            sources[relative] = hashlib.sha256(source.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            for language in languages:
                out = self.repo / "locales" / language / relative
                out.parent.mkdir(parents=True, exist_ok=True)
                content = (
                    f"<!-- tavernweave-host-front-door:begin version=1.9.1 -->\n{language} FD\n<!-- tavernweave-host-front-door:end -->\n"
                    if relative.endswith("tavernweave-front-door.md")
                    else f"{language} localized resource\n"
                )
                out.write_text(content, encoding="utf-8")

        for name in self.install["skills"]:
            localize(f"skills/{name}/SKILL.md", ["zh-CN"])
            localize(f"skills/{name}/agents/openai.yaml", ["zh-CN"])
        lib_dir = self.repo / "skills/consult-tavernweave-library"
        (lib_dir / "references/st-guides").mkdir(parents=True, exist_ok=True)
        (lib_dir / "assets/picker").mkdir(parents=True, exist_ok=True)
        a0_zh = b"# A0 Chinese\n"
        (lib_dir / "references/st-guides/A0.md").write_bytes(a0_zh)
        a0_zh_hash = hashlib.sha256(a0_zh).hexdigest()
        picker_orig = b"window.TW_LIBRARY_MANIFEST = {};\n"
        (lib_dir / "assets/picker/manifest-data.js").write_bytes(picker_orig)
        write_json(lib_dir / "references/library-manifest.json", {
            "schemaVersion": 2, "snapshotVersion": "2026-08-18", "expectedCounts": {}, "screening": {},
            "sourceFiles": [],
            "documents": [{"id": "ST-A0", "type": "st-guide", "path": "references/st-guides/A0.md",
                           "targetHash": a0_zh_hash, "bytes": len(a0_zh)}],
            "assets": [{"path": "assets/picker/manifest-data.js",
                        "hash": hashlib.sha256(picker_orig).hexdigest(), "bytes": len(picker_orig)}],
        })
        localize("skills/consult-tavernweave-library/SKILL.md", ["en"])
        localize("skills/consult-tavernweave-library/references/st-guides/A0.md", ["en"])
        localize("host-adapters/tavernweave-front-door.md", ["zh-CN", "en"])
        write_json(self.repo / "locales/reviewed-sources.json", sources)
        write_json(self.repo / "locales/authoring-rules.json", {})
        self.save_manifests()
        commit = self.commit()
        receipt = packager.build(self.repo, commit, self.output)
        self.assertIn("Antigravity", receipt["archives"])
        self.assertIn("Antigravity-en", receipt["archives"])
        with zipfile.ZipFile(self.output / "TavernWeave-Antigravity-v1.9.1.zip") as zh_zip, \
                zipfile.ZipFile(self.output / "TavernWeave-Antigravity-en-v1.9.1.zip") as en_zip:
            for language, bundle in (("zh-CN", zh_zip), ("en", en_zip)):
                for relative, expected in OCE_FILES.items():
                    with self.subTest(language=language, path=relative):
                        self.assertEqual(bundle.read(packager.ROOT + relative), expected)
            self.assertIn(packager.ROOT + "plugin.json", zh_zip.namelist())
            self.assertIn(packager.ROOT + "build-receipt.json", zh_zip.namelist())
            self.assertIn(packager.ROOT + "build-receipt.json", en_zip.namelist())
            self.assertIn(packager.ROOT + "assets/logo.svg", zh_zip.namelist())
            self.assertFalse(any(p.endswith("/agents/openai.yaml") for p in zh_zip.namelist()))
            self.assertIn("zh-CN FD", zh_zip.read(packager.ROOT + "rules/AGENTS.md").decode("utf-8"))
            self.assertIn("en FD", en_zip.read(packager.ROOT + "rules/AGENTS.md").decode("utf-8"))
            en_lib = json.loads(en_zip.read(packager.ROOT + "skills/consult-tavernweave-library/references/library-manifest.json").decode("utf-8"))
            en_a0 = en_zip.read(packager.ROOT + "skills/consult-tavernweave-library/references/st-guides/A0.md")
            self.assertEqual(en_lib["documents"][0]["language"], "en")
            self.assertEqual(en_lib["documents"][0]["translatedFromHash"], a0_zh_hash)
            self.assertEqual(en_lib["documents"][0]["targetHash"], hashlib.sha256(en_a0).hexdigest())
            en_picker = en_zip.read(packager.ROOT + "skills/consult-tavernweave-library/assets/picker/manifest-data.js")
            self.assertEqual(en_lib["assets"][0]["hash"], hashlib.sha256(en_picker).hexdigest())

    def test_rejects_unsafe_and_colliding_paths(self):
        for name in ("/absolute", "C:/absolute", "a//b", "a/../b", "a\\b", "a/./b", "/".join(["p"] * 21)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                packager.safe_member(name, set())
        seen = set()
        packager.safe_member("Root/É.txt", seen)
        with self.assertRaisesRegex(ValueError, "collision"):
            packager.safe_member("root/e\u0301.TXT", seen)

    def test_rejects_missing_declared_dependency(self):
        self.install["requiredPaths"].append("docs/forgotten.md")
        self.save_manifests()
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "declared path missing"):
            packager.build(self.repo, commit, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_manifest_version_or_identity_drift(self):
        self.claude["version"] = "1.9.0"
        self.save_manifests()
        commit = self.commit()
        with self.assertRaisesRegex(ValueError, "identity or version mismatch"):
            packager.build(self.repo, commit, self.output)

    def test_rejects_output_inside_source(self):
        with self.assertRaisesRegex(ValueError, "outside source checkout"):
            packager.build(self.repo, "HEAD", self.repo / "build" / "plugin")
        self.assertFalse((self.repo / "build").exists())

    def test_detects_archive_byte_mismatch(self):
        commit = git(self.repo, "rev-parse", "HEAD")
        _commit, _tracked, selected = packager.committed_files(self.repo, commit)
        contents = packager.read_blobs(self.repo, selected)
        names = set(selected) - {packager.MANIFESTS["Claude-ZCode"]}
        broken = self.base / "broken.zip"
        stamp = (2026, 10, 13, 0, 0, 0)
        packager.write_zip(broken, names, contents, selected, stamp)
        replacement = self.base / "replacement.zip"
        with zipfile.ZipFile(broken) as original, zipfile.ZipFile(replacement, "w") as target:
            for info in original.infolist():
                data = original.read(info)
                if info.filename == packager.ROOT + "README.md":
                    data = b"tampered\n"
                target.writestr(info, data)
        with self.assertRaisesRegex(ValueError, "byte mismatch"):
            packager.verify_zip(replacement, names, contents, selected)


if __name__ == "__main__":
    unittest.main()

"""Offline OCE payload check for the working-tree DSH distribution path.

The Codex, Claude and Antigravity ZIP builder is covered with committed Git
fixtures in test_plugin_packages.py. DSH stages the current source tree, so
this checks its actual --check staging without creating a release archive.
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OCE_FILES = (
    "skills/sillytavern-runtime-debug/scripts/oce-console.mjs",
    "skills/sillytavern-runtime-debug/scripts/oce-console.cmd",
    "skills/sillytavern-runtime-debug/scripts/oce-console.html",
    "skills/sillytavern-runtime-debug/scripts/oce-lan-bridge.mjs",
    "skills/sillytavern-runtime-debug/references/oce-lan-pin-debug.md",
)


class OceDistributionTests(unittest.TestCase):
    def test_dsh_check_stage_carries_declared_oce_bytes(self):
        manifest = json.loads((ROOT / "tavernweave-install-manifest.json").read_text(encoding="utf-8"))
        package = json.loads((ROOT / "host-adapters/dsh/plugin/package.json").read_text(encoding="utf-8"))
        # The DSH checker synchronizes this source file if versions differ.
        # Refuse that side effect in a distribution test.
        self.assertEqual(package["version"], manifest["version"])
        for relative in OCE_FILES:
            self.assertIn(relative, manifest["requiredPaths"])
            self.assertTrue((ROOT / relative).is_file(), relative)

        external = os.environ.get("TW_TEST_ROOT")
        if external:
            Path(external).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="tw-oce-dsh-test-", dir=external) as temporary:
            result = subprocess.run(
                ["node", str(ROOT / "scripts/build-dsh-plugin.mjs"), "--check", "--keep", "--temp-root", temporary],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
            )
            summary = json.loads(result.stdout.strip().splitlines()[-1])
            self.assertEqual((summary["status"], summary["mode"]), ("ok", "check"))
            stages = list(Path(temporary).glob("tw-dsh-plugin-*/package"))
            self.assertEqual(len(stages), 1)
            for relative in OCE_FILES:
                with self.subTest(path=relative):
                    self.assertEqual((stages[0] / relative).read_bytes(), (ROOT / relative).read_bytes())


if __name__ == "__main__":
    unittest.main()

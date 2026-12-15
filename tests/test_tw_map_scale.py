"""CLI regression tests for manual map ground-scale surveys."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "tw-25d-map-builder" / "scripts" / "check_map_scale.py"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-scale"


def survey():
    return {"canvas": [300, 300], "worldMeters": [100, 100], "tolerance": 0.1,
            "samples": [
                {"id": "far-roof", "y": 20, "widthPx": 30, "widthMeters": 10,
                 "depthPx": 24, "depthMeters": 8, "note": "manual roof footprint"},
                {"id": "middle-roof", "y": 150, "widthPx": 45, "widthMeters": 15,
                 "depthPx": 30, "depthMeters": 10},
                {"id": "near-roof", "y": 280, "widthPx": 36, "widthMeters": 12,
                 "depthPx": 27, "depthMeters": 9},
                {"id": "far-lane", "y": 45, "widthPx": 18, "widthMeters": 6},
                {"id": "near-lane", "y": 270, "depthPx": 18, "depthMeters": 6},
            ]}


class MapScaleCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def run_cli(self, payload, report_name="report.json"):
        input_path = self.dir / "survey.json"
        input_path.write_text(json.dumps(payload), encoding="utf-8")
        report_path = self.dir / report_name
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--input", str(input_path),
                                 "--report", str(report_path)], capture_output=True, text=True,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False)
        return result, report_path

    def test_three_band_ground_footprints_and_single_axis_lines_pass(self):
        result, path = self.run_cli(survey())
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(report["passed"])
        self.assertEqual(report["groundPixelsPerMeter"]["east"], 3)
        self.assertEqual(report["groundPixelsPerMeter"]["south"], 3)
        self.assertEqual(len(report["samples"]), 5)
        for band in ("top", "middle", "bottom"):
            self.assertGreaterEqual(report["bands"][band]["east"]["count"], 1)
            self.assertGreaterEqual(report["bands"][band]["south"]["count"], 1)
            self.assertGreaterEqual(report["bands"][band]["footprintCount"], 1)
        self.assertEqual(report["samples"][0]["footprint"]["plannedMeters2"], 80)
        self.assertEqual(report["samples"][0]["footprint"]["ratioToPlan"], 1)
        self.assertEqual(report["samples"][0]["manualNote"], "manual roof footprint")
        self.assertIsNone(report["samples"][3]["south"])
        self.assertIsNone(report["samples"][3]["footprint"])
        self.assertEqual(report["nearFarDrift"]["east"]["bottomOverTopDeviation"], 0)
        self.assertIn("Manual", report["evidence"])

    def test_near_far_perspective_and_area_mismatch_fail_with_all_rows(self):
        payload = survey()
        near = payload["samples"][2]
        near["widthPx"] = 44
        near["depthPx"] = 33
        result, path = self.run_cli(payload)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(report["passed"])
        self.assertEqual(len(report["samples"]), 5)
        row = next(item for item in report["samples"] if item["id"] == "near-roof")
        self.assertGreater(row["east"]["deviation"], 0.1)
        self.assertGreater(row["south"]["deviation"], 0.1)
        self.assertGreater(row["footprint"]["deviation"], 0.1)
        self.assertTrue(any("near/far" in issue for issue in report["issues"]))

    def test_missing_band_or_area_evidence_fails_without_inventing_anchors(self):
        payload = survey()
        payload["samples"] = payload["samples"][:2]
        result, path = self.run_cli(payload)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(report["samples"]), 2)
        self.assertTrue(any("bottom: no east" in issue for issue in report["issues"]))
        self.assertTrue(any("bottom: no two-axis" in issue for issue in report["issues"]))
        payload = survey()
        payload["samples"] = [
            {"id": f"lane-{i}", "y": y, "widthPx": 30, "widthMeters": 10,
             "depthPx": 24, "depthMeters": 8} for i, y in enumerate((20, 150, 280))]
        for sample in payload["samples"]:
            sample.pop("depthPx")
            sample.pop("depthMeters")
        result, path = self.run_cli(payload, "line-only.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(report["samples"]), 3)
        self.assertTrue(all(row["footprint"] is None for row in report["samples"]))

    def test_axis_scale_mismatch_and_incomplete_pair_are_rejected(self):
        payload = survey()
        payload["worldMeters"] = [100, 80]
        result, path = self.run_cli(payload)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(any("unequal east/south" in issue for issue in report["issues"]))
        payload = survey()
        payload["samples"][0].pop("depthMeters")
        result, path = self.run_cli(payload, "incomplete.json")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(path.exists())
        self.assertIn("supplied together", result.stderr)

    def test_existing_report_is_never_overwritten(self):
        report_path = self.dir / "report.json"
        report_path.write_text("keep", encoding="utf-8")
        result, path = self.run_cli(survey())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(path.read_text(encoding="utf-8"), "keep")
        self.assertIn("already exists", result.stderr)


if __name__ == "__main__":
    unittest.main()

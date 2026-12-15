"""Small synthetic regression tests for registered map building cutouts."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import cv2  # noqa: F401
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError as exc:
    MISSING_IMAGE_DEPENDENCY = str(exc)
else:
    MISSING_IMAGE_DEPENDENCY = None


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "tw-25d-map-builder" / "scripts"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-buildings"
EXPOSURES = ("day", "dusk", "night", "moon")
CANVAS = (64, 48)


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(MISSING_IMAGE_DEPENDENCY is not None,
                 f"cv2, numpy and Pillow are required: {MISSING_IMAGE_DEPENDENCY}")
class BuildingExtractionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        cls.extractor = load_script("extract_map_buildings")
        cls.auditor = load_script("audit_map_cutouts")

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.frames = self.work / "frames"
        self.plates = self.work / "plates"
        self.outputs = self.work / "outputs"
        self.frames.mkdir()
        self.plates.mkdir()
        self.outputs.mkdir()
        self.spec_path = self.work / "outlines.json"
        self.spec = {
            "canvas": list(CANVAS),
            "buildings": [
                {"id": "houseA", "outline": [[9, 7], [29, 7], [29, 28], [9, 28]],
                 "holes": [[[16, 14], [22, 14], [22, 20], [16, 20]]],
                 "name": "Courtyard house", "locationId": "block-a", "zIndex": 2},
                {"id": "shopB", "outline": [[37, 10], [52, 10], [52, 31], [37, 31]],
                 "lightingProfile": "shop"},
            ],
        }
        self.make_frames()

    def make_frames(self):
        for index, key in enumerate(EXPOSURES):
            ground = (20 + index * 12, 45 + index * 5, 70 + index * 3)
            image = Image.new("RGB", CANVAS, ground)
            draw = ImageDraw.Draw(image)
            draw.rectangle((9, 7, 29, 28), fill=(190, 40 + index * 12, 25))
            draw.rectangle((16, 14, 22, 20), fill=ground)
            draw.rectangle((37, 10, 52, 31), fill=(25, 190, 35 + index * 12))
            image.save(self.frames / (key + ".png"))
            Image.new("RGB", CANVAS, (70 + index * 8, 90, 110)).save(
                self.plates / (key + ".png"))

    def write_spec(self):
        self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")

    def extract(self, name="layers", plates=None):
        self.write_spec()
        target = self.outputs / name
        bundle = self.extractor.extract(self.frames, self.spec_path, target, plates)
        return target, bundle

    def assert_rejected_without_output(self, expected, name="rejected", plates=None):
        self.write_spec()
        target = self.outputs / name
        with self.assertRaisesRegex((ValueError, OSError), expected):
            self.extractor.extract(self.frames, self.spec_path, target, plates)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.outputs.iterdir()), [])

    def test_rgba_hole_four_frames_registration_and_artist_patch(self):
        target, bundle = self.extract(plates=self.plates)
        self.assertEqual(bundle["canvas"], list(CANVAS))
        self.assertEqual(bundle["patchMethod"], "artist")
        self.assertEqual([row["id"] for row in bundle["buildings"]], ["houseA", "shopB"])
        self.assertEqual(bundle["buildings"][0]["locationId"], "block-a")

        layout = json.loads((target / "buildings.json").read_text(encoding="utf-8"))
        self.assertEqual(layout, bundle)
        for key in EXPOSURES:
            with Image.open(self.frames / (key + ".png")) as source:
                source_rgb = np.asarray(source)
            with Image.open(self.plates / (key + ".png")) as plate:
                plate_rgb = np.asarray(plate)
            with Image.open(target / ("sprites-" + key + ".png")) as sprite:
                atlas = np.asarray(sprite)
            with Image.open(target / ("patch-" + key + ".png")) as patch:
                patches = np.asarray(patch)
            self.assertEqual(atlas.shape, (bundle["atlas"][1], bundle["atlas"][0], 4))
            self.assertEqual(patches.shape, atlas.shape)
            self.assertTrue(np.all(atlas[atlas[:, :, 3] == 0, :3] == 0))
            self.assertTrue(np.all(patches[patches[:, :, 3] == 0, :3] == 0))
            for row in bundle["buildings"]:
                x, y, w, h = (row[n] for n in ("x", "y", "width", "height"))
                src = row["sourceRect"]
                u, v = src["x"], src["y"]
                crop = atlas[v:v+h, u:u+w]
                fill = patches[v:v+h, u:u+w]
                with Image.open(target / key / (row["id"] + ".png")) as cutout:
                    self.assertEqual(cutout.mode, "RGBA")
                    self.assertTrue(np.array_equal(np.asarray(cutout), crop))
                self.assertEqual(int(crop[0, 0, 3]), 0)
                active = crop[:, :, 3] == 255
                self.assertTrue(np.any(active))
                self.assertTrue(np.array_equal(crop[:, :, :3][active],
                                               source_rgb[y:y+h, x:x+w][active]))
                self.assertTrue(np.array_equal(fill[:, :, :3][active],
                                               plate_rgb[y:y+h, x:x+w][active]))
                self.assertTrue(np.all(fill[:, :, 3][active] > 0))
            house = bundle["buildings"][0]
            u, v = house["sourceRect"]["x"], house["sourceRect"]["y"]
            hx, hy = house["x"], house["y"]
            self.assertEqual(int(atlas[v + 17 - hy, u + 19 - hx, 3]), 0)
            self.assertEqual(int(atlas[v + 11 - hy, u + 12 - hx, 3]), 255)
            audit_manifest = target / ("cutouts-" + key + ".json")
            audit_data = json.loads(audit_manifest.read_text(encoding="utf-8"))
            self.assertEqual([item["id"] for item in audit_data["cutouts"]],
                             ["houseA", "shopB"])
            report = self.work / ("audit-" + key + ".json")
            code = self.auditor.main(["--manifest", str(audit_manifest),
                                      "--report-out", str(report), "--quiet"])
            result = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(code, 0, result)
            self.assertEqual(result["summary"]["cutouts_checked"], 2)
            self.assertEqual(result["summary"]["overlapping_pixels_total"], 0)

    def test_local_inpaint_emits_four_patch_frames(self):
        target, bundle = self.extract()
        self.assertEqual(bundle["patchMethod"], "local-inpaint")
        for key in EXPOSURES:
            with Image.open(target / bundle["patches"][key]) as patch:
                self.assertEqual(patch.mode, "RGBA")
                point = (bundle["buildings"][0]["sourceRect"]["x"] + 5,
                         bundle["buildings"][0]["sourceRect"]["y"] + 5)
                repaired = patch.getpixel(point)
                self.assertGreater(repaired[3], 0)
                with Image.open(self.frames / (key + ".png")) as source:
                    self.assertNotEqual(repaired[:3], source.getpixel((10, 8)))

    def test_existing_destination_is_untouched(self):
        target = self.outputs / "existing"
        target.mkdir()
        marker = target / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        self.write_spec()
        with self.assertRaisesRegex(ValueError, "new output directory"):
            self.extractor.extract(self.frames, self.spec_path, target)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_rejects_out_of_bounds_vertex(self):
        self.spec["buildings"][0]["outline"][0] = [65, 7]
        self.assert_rejected_without_output("outside the master")

    def test_rejects_duplicate_case_insensitive_id(self):
        self.spec["buildings"][1]["id"] = "HOUSEa"
        self.assert_rejected_without_output("duplicate building id")

    def test_rejects_empty_silhouette(self):
        self.spec["buildings"][0]["outline"] = [[12, 12], [12, 12], [12, 12]]
        self.spec["buildings"][0]["holes"] = []
        self.assert_rejected_without_output("Empty or degenerate")

    def test_rejects_hole_outside_building(self):
        self.spec["buildings"][0]["holes"] = [[[32, 10], [35, 10], [35, 13], [32, 13]]]
        self.assert_rejected_without_output("Hole not inside")

    def test_rejects_overlapping_alpha(self):
        self.spec["buildings"][1]["outline"] = [[24, 12], [42, 12], [42, 30], [24, 30]]
        self.assert_rejected_without_output("overlapping cutouts")

    def test_rejects_insufficient_background(self):
        self.spec["buildings"] = [{"id": "all", "outline": [[1, 1], [63, 1], [63, 47], [1, 47]]}]
        self.assert_rejected_without_output("Insufficient background")

    def test_rejects_frame_size_mismatch_without_partial_output(self):
        Image.new("RGB", (63, 48)).save(self.frames / "night.png")
        self.assert_rejected_without_output("night.png: expected")

    def test_rejects_rgba_frame_without_partial_output(self):
        Image.new("RGBA", CANVAS).save(self.frames / "moon.png")
        self.assert_rejected_without_output("moon.png: expected")

    def test_rejects_plate_size_mismatch_without_partial_output(self):
        Image.new("RGB", (63, 48)).save(self.plates / "dusk.png")
        self.assert_rejected_without_output("dusk.png: expected", plates=self.plates)

    def test_rejects_missing_exposure_without_partial_output(self):
        (self.frames / "night.png").unlink()
        self.assert_rejected_without_output("night.png")


if __name__ == "__main__":
    unittest.main()

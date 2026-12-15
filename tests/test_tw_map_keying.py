"""Regression checks for white-sheet sprite keying and its safety boundaries."""

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

try:
    import cv2  # noqa: F401
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError as exc:
    MISSING_IMAGE_DEPENDENCY = str(exc)
else:
    MISSING_IMAGE_DEPENDENCY = None


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "tw-25d-map-builder" / "scripts" / "key_map_sprites.py"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-keying"


def load_keyer():
    spec = importlib.util.spec_from_file_location("key_map_sprites", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(MISSING_IMAGE_DEPENDENCY is not None,
                 f"cv2, numpy and Pillow are required: {MISSING_IMAGE_DEPENDENCY}")
class KeyMapSpritesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        cls.keyer = load_keyer()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_white_wall_and_window_survive_exterior_keying(self):
        image = Image.new("RGB", (80, 70), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((13, 10, 63, 54), fill=(40, 35, 30))
        draw.rectangle((15, 12, 61, 52), fill="white")
        draw.rectangle((27, 25, 47, 40), fill=(20, 20, 20))
        draw.rectangle((30, 28, 44, 37), fill="white")
        image.putpixel((4, 4), (30, 30, 30))  # isolated dust
        source = self.work / "source.png"
        image.save(source)
        out = self.work / "sprites"
        report = self.keyer.extract(source, 1, 1, ["house"], out)
        row = report["sprites"][0]
        self.assertEqual(row["inputBBox"], [13, 10, 64, 55])
        self.assertEqual(row["outputSize"], [53, 47])
        self.assertEqual(row["removedMicroComponents"], 1)
        with Image.open(out / "house.png") as sprite:
            self.assertEqual(sprite.mode, "RGBA")
            self.assertEqual(sprite.getpixel((0, 0))[3], 0)
            self.assertEqual(sprite.getpixel((2, 2))[3], 255)  # white wall
            self.assertEqual(sprite.getpixel((30 - 13 + 1, 28 - 10 + 1))[3], 255)
        self.assertEqual(json.loads((out / "report.json").read_text(encoding="utf-8")), report)

    def test_grid_warning_for_truncation_and_detached_part(self):
        image = Image.new("RGB", (80, 40), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 8, 16, 31), fill=(90, 40, 30))
        draw.rectangle((48, 8, 68, 31), fill=(90, 40, 30))
        draw.rectangle((73, 17, 77, 21), fill=(90, 40, 30))
        source = self.work / "grid.png"
        image.save(source)
        report = self.keyer.extract(source, 2, 1, ["left", "right"], self.work / "out")
        left, right = report["sprites"]
        self.assertTrue(left["possiblyTruncated"])
        self.assertTrue(left["touchesCellEdge"]["left"])
        self.assertFalse(right["possiblyTruncated"])
        self.assertEqual(len(right["islandAreas"]), 2)
        self.assertTrue(any("detached-islands" in item for item in right["warnings"]))

    def test_transparent_source_preserves_white_and_partial_alpha(self):
        image = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 29, 29), fill=(255, 255, 255, 255))
        image.putpixel((10, 10), (250, 250, 250, 128))
        source = self.work / "transparent.png"
        image.save(source)
        report = self.keyer.extract(source, 1, 1, ["white_house"], self.work / "out")
        self.assertTrue(report["sprites"][0]["transparentSource"])
        with Image.open(self.work / "out" / "white_house.png") as sprite:
            self.assertEqual(sprite.getpixel((1, 1))[3], 128)
            self.assertEqual(sprite.getpixel((8, 8))[:3], (255, 255, 255))

    def test_existing_output_and_invalid_ids_never_overwritten(self):
        source = self.work / "source.png"
        Image.new("RGB", (40, 40), "white").save(source)
        out = self.work / "old"
        out.mkdir()
        marker = out / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "new output directory"):
            self.keyer.extract(source, 1, 1, ["house"], out)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate"):
            self.keyer.extract(source, 2, 1, ["same", "SAME"], self.work / "new")
        self.assertFalse((self.work / "new").exists())


if __name__ == "__main__":
    unittest.main()

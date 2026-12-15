"""Offline tests for map art provenance and small-displacement frame registration."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "tw-25d-map-builder" / "scripts"
TEST_ROOT = Path(os.environ.get("TW_TEST_ROOT") or tempfile.gettempdir()) / "tw-map-frames"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def tiny_png():
    """A valid RGB PNG without requiring Pillow for byte-copy tests."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x18\x30\x48\x60\x78\x90" * 2)) + chunk(b"IEND", b""))


class FrameTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)


class PrepareMapArtTests(FrameTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.prepare = load_script("prepare_map_art")

    def input_png(self):
        path = self.dir / "scene.png"
        path.write_bytes(tiny_png())
        return path

    def fake_restore(self, mode):
        script = self.dir / "restore_gpt_image.py"
        script.write_text('''
import argparse
import os
from pathlib import Path
from PIL import Image

cli = argparse.ArgumentParser()
cli.add_argument("input")
cli.add_argument("--outdir", required=True)
cli.add_argument("--device", required=True)
cli.add_argument("--preset", required=True)
cli.add_argument("--format", required=True)
args = cli.parse_args()
Path(__file__).with_suffix(".called").write_text("called", encoding="utf-8")
assert args.device == "cpu" and args.format == "png"
assert args.preset in ("safe", "balanced")
assert os.environ["GPTIMG_RESTORE_PURE_PYTHON"] == "1"
assert os.environ["PYTHONDONTWRITEBYTECODE"] == "1"
mode = MODE
if mode == "die":
    raise SystemExit(9)
if mode != "missing":
    with Image.open(args.input) as source:
        image = source.convert("RGBA")
    if mode == "resize":
        image = image.resize((image.width + 1, image.height))
    elif mode == "alpha":
        image.putpixel((0, 0), (80, 90, 100, 0))
    elif mode == "valid":
        image.putpixel((0, 0), (80, 90, 100, image.getpixel((0, 0))[3]))
    elif mode == "jpeg":
        image.convert("RGB").save(Path(args.outdir) / "sample_restored.png", format="JPEG")
        raise SystemExit(0)
    image.save(Path(args.outdir) / "sample_restored.png")
'''.replace('MODE', repr(mode)), encoding="utf-8")
        return script

    def test_gemini_and_original_copy_exact_bytes_without_calling_tool(self):
        source = self.input_png()
        script = self.fake_restore("die")
        for origin in ("gemini", "original"):
            with self.subTest(origin=origin):
                out = self.dir / origin
                receipt = self.prepare.prepare([source], origin, out, script=script)
                self.assertEqual((out / source.name).read_bytes(), source.read_bytes())
                self.assertEqual(receipt["mode"], "byte-copy")
                self.assertIsNone(receipt["externalCli"])
                self.assertIsNone(receipt["entrySha256"])
                self.assertEqual(receipt["images"][0]["inputSha256"], hashlib.sha256(source.read_bytes()).hexdigest())
                self.assertEqual(receipt["images"][0]["inputSha256"], receipt["images"][0]["outputSha256"])
                self.assertEqual(json.loads((out / "provenance.json").read_text(encoding="utf-8")), receipt)
        self.assertFalse(script.with_suffix(".called").exists())

    def test_gpt_requires_explicit_local_tool_and_keeps_destination_untouched(self):
        source = self.input_png()
        out = self.dir / "missing-tool"
        with self.assertRaisesRegex(ValueError, "trusted local restore_gpt_image.py"):
            self.prepare.prepare([source], "gpt", out)
        self.assertFalse(out.exists())
        wrong_name = self.dir / "other.py"
        wrong_name.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "restore_gpt_image.py"):
            self.prepare.prepare([source], "gpt", out, script=wrong_name)
        self.assertFalse(out.exists())

    @unittest.skipUnless(Image is not None, "Pillow is needed for GPT result verification")
    def test_gpt_safe_tool_receipt_and_image_checks(self):
        source = self.input_png()
        script = self.fake_restore("valid")
        out = self.dir / "restored"
        receipt = self.prepare.prepare([source], "gpt", out, script=script, preset="safe")
        self.assertTrue(script.with_suffix(".called").exists())
        self.assertEqual(receipt["source"], "gpt")
        self.assertEqual(receipt["mode"], "safe")
        self.assertEqual(receipt["entrySha256"], hashlib.sha256(script.read_bytes()).hexdigest())
        self.assertEqual(receipt["images"][0]["size"], [2, 2])
        self.assertGreater(max(receipt["images"][0]["maxAbsRgb"]), 0)
        with Image.open(out / "scene.png") as image:
            self.assertEqual(image.size, (2, 2))
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.getchannel("A").getextrema(), (255, 255))
        self.assertEqual(json.loads((out / "provenance.json").read_text(encoding="utf-8")), receipt)

    @unittest.skipUnless(Image is not None, "Pillow is needed for GPT result verification")
    def test_gpt_rejects_missing_changed_size_alpha_or_format_without_publishing(self):
        source = self.input_png()
        for mode in ("missing", "resize", "alpha", "jpeg"):
            with self.subTest(mode=mode):
                script = self.fake_restore(mode)
                out = self.dir / mode
                with self.assertRaisesRegex(ValueError, "No regular PNG|changed dimensions|changed alpha|changed dimensions or format"):
                    self.prepare.prepare([source], "gpt", out, script=script)
                self.assertFalse(out.exists())

    def test_duplicate_inputs_and_preexisting_output_are_rejected_without_overwrite(self):
        source = self.input_png()
        duplicate = self.dir / "SCENE.jpg"
        duplicate.write_bytes(b"different")
        out = self.dir / "existing"
        out.mkdir()
        marker = out / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "new output"):
            self.prepare.prepare([source], "original", out)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
        with self.assertRaisesRegex(ValueError, "distinct input stems"):
            self.prepare.prepare([source, duplicate], "original", self.dir / "new")
        self.assertFalse((self.dir / "new").exists())


@unittest.skipUnless(cv2 is not None and np is not None and hasattr(cv2, "SIFT_create"),
                     "OpenCV with SIFT and NumPy are needed for registration")
class RegisterMapFramesTests(FrameTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.register = load_script("register_map_frames")

    def make_pair(self):
        # Fixed abstract texture and landmarks across the full canvas, never a real map asset.
        rng = np.random.default_rng(761)
        height, width = 384, 384
        noise = rng.integers(20, 130, (height, width), dtype=np.uint8)
        day = np.stack((noise, np.clip(noise.astype(np.int16) + 18, 0, 255).astype(np.uint8),
                        np.clip(noise.astype(np.int16) + 34, 0, 255).astype(np.uint8)), axis=2)
        for y in range(18, height - 18, 35):
            for x in range(18, width - 18, 37):
                cv2.rectangle(day, (x, y), (x + 12, y + 9), (215, 170, 65), 1)
                cv2.circle(day, (x + 17, y + 18), 4, (35, 210, 220), -1)
        day_path, dusk_path = self.dir / "day.png", self.dir / "dusk.png"
        cv2.imwrite(str(day_path), day)
        moved = cv2.warpAffine(day, np.float32([[1, 0, 3], [0, 1, -2]]), (width, height),
                               flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        dusk = np.clip(moved.astype(np.int16) + np.array([3, 5, 8]), 0, 255).astype(np.uint8)
        cv2.imwrite(str(dusk_path), dusk)
        return day_path, dusk_path

    def test_known_small_translation_registers_and_reports_holdout(self):
        day, dusk = self.make_pair()
        out = self.dir / "registered"
        report = self.register.register_frames(day, [f"dusk={dusk}"], out)
        self.assertEqual((report["width"], report["height"]), (384, 384))
        self.assertEqual(report["daySha256"], hashlib.sha256(day.read_bytes()).hexdigest())
        self.assertEqual((out / "day.png").read_bytes(), day.read_bytes())
        row = report["frames"]["dusk"]
        self.assertGreaterEqual(row["matches"], 50)
        self.assertGreaterEqual(row["cellsOf16"], 8)
        self.assertGreaterEqual(row["holdout"], 10)
        self.assertGreater(row["beforePx"]["p90"], row["afterPx"]["p90"])
        self.assertLess(row["afterPx"]["p90"], 2)
        self.assertEqual(json.loads((out / "registration.json").read_text(encoding="utf-8")), report)
        registered = cv2.imread(str(out / "dusk.png"))
        master = cv2.imread(str(day))
        # Ignore replicated border and expected exposure shift; inspect geometry using grayscale edges.
        inner = np.s_[20:-20, 20:-20]
        error = np.abs(cv2.Laplacian(registered, cv2.CV_32F)[inner] -
                       cv2.Laplacian(master, cv2.CV_32F)[inner]).mean()
        self.assertLess(error, 18)

    def test_duplicate_bad_names_size_and_alpha_do_not_publish(self):
        day, dusk = self.make_pair()
        cases = [([f"day={dusk}"], "unique lowercase"),
                 ([f"Dusk={dusk}"], "unique lowercase"),
                 ([f"dusk={day}"], "different input")]
        for index, (variants, message) in enumerate(cases):
            with self.subTest(case=index):
                out = self.dir / f"bad-{index}"
                with self.assertRaisesRegex(ValueError, message):
                    self.register.register_frames(day, variants, out)
                self.assertFalse(out.exists())
        copy = self.dir / "duplicate.png"
        copy.write_bytes(day.read_bytes())
        with self.assertRaisesRegex(ValueError, "duplicate exposure"):
            self.register.register_frames(day, [f"copy={copy}"], self.dir / "duplicate-out")
        self.assertFalse((self.dir / "duplicate-out").exists())
        too_small = self.dir / "small.png"
        cv2.imwrite(str(too_small), cv2.imread(str(dusk))[:380])
        with self.assertRaisesRegex(ValueError, "Different dimensions"):
            self.register.register_frames(day, [f"small={too_small}"], self.dir / "small-out")
        self.assertFalse((self.dir / "small-out").exists())
        rgba = self.dir / "alpha.png"
        cv2.imwrite(str(rgba), cv2.cvtColor(cv2.imread(str(dusk)), cv2.COLOR_BGR2BGRA))
        with self.assertRaisesRegex(ValueError, "opaque, 8-bit RGB"):
            self.register.register_frames(day, [f"alpha={rgba}"], self.dir / "alpha-out")
        self.assertFalse((self.dir / "alpha-out").exists())
        out = self.dir / "existing"
        out.mkdir()
        marker = out / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "new output"):
            self.register.register_frames(day, [f"dusk={dusk}"], out)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_translation_beyond_small_displacement_limit_is_rejected(self):
        day, _ = self.make_pair()
        master = cv2.imread(str(day))
        far = self.dir / "far.png"
        shifted = cv2.warpAffine(master, np.float32([[1, 0, 40], [0, 1, -32]]),
                                 (384, 384), borderMode=cv2.BORDER_REPLICATE)
        cv2.imwrite(str(far), shifted)
        out = self.dir / "far-out"
        with self.assertRaisesRegex(ValueError, "Frames disagree|Too few reciprocal matches"):
            self.register.register_frames(day, [f"far={far}"], out)
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()

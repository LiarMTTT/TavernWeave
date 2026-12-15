#!/usr/bin/env python3
"""Register near-identical map exposures to a fixed day frame, without enlarging it.

This is a small-displacement alignment tool, not a perspective or repaint tool.
Each crop, layer, and floor must be reviewed in its own coordinate space.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

MAX_PIXELS = 16_000_000
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(MAX_PIXELS))


def _dependencies():
    global cv, np
    try:
        import cv2 as cv
        import numpy as np
    except ImportError as exc:
        raise ValueError("Registration needs local OpenCV (SIFT) and NumPy.") from exc
    if not hasattr(cv, "SIFT_create"):
        raise ValueError("This OpenCV build lacks SIFT.")
    cv.setRNGSeed(106)
    cv.setNumThreads(2)


def _read(path):
    data = path.read_bytes()
    im = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_UNCHANGED)
    if im is None or im.ndim != 3 or im.shape[2] != 3 or im.dtype != np.uint8:
        raise ValueError(f"{path.name}: supply opaque, 8-bit RGB art")
    h, w = im.shape[:2]
    if min(w, h) < 128 or w*h > MAX_PIXELS:
        raise ValueError("Use frames with sides >=128 px and at most 16 MP each.")
    return im, hashlib.sha256(data).hexdigest()


def _features(im):
    light = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    norm = cv.createCLAHE(clipLimit=2.5, tileGridSize=(12, 22)).apply(light)
    points, desc = cv.SIFT_create(nfeatures=8500, contrastThreshold=.025).detectAndCompute(norm, None)
    if desc is None or len(points) < 50:
        raise ValueError("Too few features. Supply a textured reference or align manually.")
    xy = np.array([p.pt for p in points], dtype=np.float32)
    return xy, np.sqrt(desc/np.maximum(desc.sum(axis=1, keepdims=True), .001))


def _matches(ref, frame, limit):
    a, desc = ref
    b, other = frame
    search = cv.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=48))

    def pairs(x, y):
        return {m.queryIdx: m.trainIdx for m, n in search.knnMatch(x, y, k=2)
                if m.distance < .75 * n.distance}

    forward, reverse = pairs(desc, other), pairs(other, desc)
    both = [(i, j) for i, j in forward.items() if reverse.get(j) == i]
    if len(both) < 50:
        raise ValueError("Too few reciprocal matches. Check viewpoint and landmarks.")
    ra, rb = np.asarray(both).T
    delta = b[rb] - a[ra]
    keep = np.linalg.norm(delta, axis=1) <= limit
    if keep.sum() < max(50, .70 * len(both)):
        raise ValueError("Frames disagree. Check crop, camera and architecture.")
    return a[ra[keep]], delta[keep]


def _surface(shape, pts, delta):
    # Weighted sparse displacement. Reject outliers at two scales, then smooth
    # over local neighborhoods. The full image is resampled only once.
    h, w = shape
    step = max(3, round(min(h, w)/140))
    gw, gh = 1 + w//step, 1 + h//step
    grid = np.rint((pts+.5) * [gw/w, gh/h] - .5).astype(int)
    x, y = grid[:, 0], grid[:, 1]
    field = np.broadcast_to(np.median(delta, axis=0), (gh, gw, 2)).copy()
    for sigma, cap in [(12, 5.), (7, 2.5), (4, 1.5)]:
        err = np.linalg.norm(delta - field[y, x], axis=1)
        weights = 1/(1 + (err/cap)**4)
        arr = np.zeros((gh, gw, 3), np.float32)
        np.add.at(arr, (y, x), np.column_stack((weights, weights[:, None]*delta)))
        blur = cv.GaussianBlur(arr, (0, 0), sigma)
        field = (blur[:, :, 1:] + .00035*field)/(blur[:, :, :1] + .00035)
    return field


def _errors(v):
    d = np.percentile(np.linalg.norm(v, axis=1), [50, 90, 95, 99])
    return dict(zip(["p50", "p90", "p95", "p99"], np.round(d, 3).tolist()))


def _register(ref, im, shape, limit):
    h, w = shape
    if abs(im.shape[0]-h) > 2 or abs(im.shape[1]-w) > 2:
        raise ValueError("Different dimensions. Check cropping and aspect ratio first.")
    pts, delta = _matches(ref, _features(im), limit)
    # Split by location so multiple features from the same corner stay together.
    cells = np.floor(pts/[w/4, h/4]).astype(int)
    covered = len(set(map(tuple, cells)))
    if covered < 8:
        raise ValueError("Insufficient spatial coverage. Check the whole map manually.")
    boxes = np.floor(pts / 24).astype(int)
    withheld = (boxes[:, 0]*23 + boxes[:, 1]*7) % 5 == 0
    if min(withheld.sum(), (~withheld).sum()) < 10:
        raise ValueError("Not enough independent samples to check alignment.")
    test = _surface(shape, pts[~withheld], delta[~withheld])
    loc = ((pts[withheld]+.5) * [test.shape[1]/w, test.shape[0]/h] - .5).astype(np.float32)
    expected = cv.remap(test, loc[:, None, :], None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)[:, 0]
    before = _errors(delta[withheld])
    after = _errors(delta[withheld] - expected)
    if after["p90"] > min(3, before["p90"] + .35):
        raise ValueError("Inconsistent check points. Revisit the source variants.")
    flow = _surface(shape, pts, delta)
    warped = np.empty((h, w, 3), np.uint8)
    # Blocked output keeps coordinate allocations small even for tall maps.
    for y in range(0, h, 384):
        stop = min(y+384, h)
        py, px = np.mgrid[y:stop, 0:w].astype(np.float32)
        field = cv.remap(flow, (px+.5)*flow.shape[1]/w-.5, (py+.5)*flow.shape[0]/h-.5,
                         cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
        warped[y:stop] = cv.remap(im, px+field[:, :, 0], py+field[:, :, 1],
                                   cv.INTER_LANCZOS4, borderMode=cv.BORDER_REPLICATE)
    return warped, {"matches": len(pts), "cellsOf16": covered, "holdout": int(withheld.sum()),
                    "beforePx": before, "afterPx": after}


def register_frames(day, variants, out):
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new output directory.")
    paths = {"day": day}
    for raw in variants:
        key, sep, path = raw.partition("=")
        if (not sep or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", key)
                or key in paths or key in {"aux", "con", "prn", "nul"}
                or re.fullmatch(r"(com|lpt)[0-9]", key)):
            raise ValueError("Expected a unique lowercase frame name and path, e.g. dusk=evening.png")
        paths[key] = Path(path)
    if len(paths) < 2 or len(set(p.resolve() for p in paths.values())) != len(paths):
        raise ValueError("Supply different input files.")
    _dependencies()
    master, digest = _read(day)
    h, w = master.shape[:2]
    ref = _features(master)
    del master
    stats = {"width": w, "height": h, "daySha256": digest, "frames": {},
             "method": "Reciprocal SIFT, spatial holdout, local displacement. Inspect all doors and lamps."}
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/"frames"
        stage.mkdir()
        shutil.copyfile(day, stage/("day" + day.suffix.lower()))
        for key, path in list(paths.items())[1:]:
            image, frame_hash = _read(path)
            if frame_hash == digest or any(frame_hash == row["inputSha256"] for row in stats["frames"].values()):
                raise ValueError(f"{key}: duplicate exposure")
            result, row = _register(ref, image, (h, w), max(8, min(24, min(h, w)*.027)))
            ok, encoded = cv.imencode(".png", result)
            if not ok:
                raise ValueError(f"Failed encoding {key}")
            row.update(inputSha256=frame_hash, outputSha256=hashlib.sha256(encoded).hexdigest())
            (stage/(key + ".png")).write_bytes(encoded.tobytes())
            stats["frames"][key] = row
            del result, image, encoded
        (stage/"registration.json").write_text(json.dumps(stats, indent=2)+"\n", encoding="utf-8")
        if out.exists() or out.is_symlink():
            raise ValueError("Destination appeared during registration.")
        stage.rename(out)
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--day", type=Path, required=True)
    cli.add_argument("--frame", action="append", required=True, help="dusk=path.png (repeat for each exposure)")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        print(json.dumps(register_frames(args.day, args.frame, args.out)))
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))

#!/usr/bin/env python3
"""Cut registered RGBA buildings and small lift patches from an opaque frame set.

Use a traced silhouette for each object. Never apply one style's outline to a
different drawing. The inpainted strip under a lifted base needs visual review.
"""
import argparse
import json
import math
import os
from pathlib import Path
import re
import tempfile

MAX_PIXELS = 16_000_000
EXPOSURES = ("day", "dusk", "night", "moon")
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(MAX_PIXELS))


def _points(raw, width, height):
    if not isinstance(raw, list) or not 3 <= len(raw) <= 2048:
        raise ValueError("Supply 3 to 2048 vertices per ring")
    points = []
    for point in raw:
        if (not isinstance(point, list) or len(point) != 2
                or not all(type(v) in {int, float} and math.isfinite(v) for v in point)
                or not 0 <= point[0] <= width or not 0 <= point[1] <= height):
            raise ValueError("Vertex is outside the master or invalid")
        points.append(point)
    return points


def _mask(layer, width, height, cv, np):
    outer = _points(layer.get("outline"), width, height)
    holes = [_points(h, width, height) for h in layer.get("holes", [])]
    x = max(0, math.floor(min(p[0] for p in outer)) - 4)
    y = max(0, math.floor(min(p[1] for p in outer)) - 4)
    w = min(width, math.ceil(max(p[0] for p in outer)) + 5) - x
    h = min(height, math.ceil(max(p[1] for p in outer)) + 5) - y
    if w*h > 4_000_000:
        raise ValueError("Work on smaller building layers")
    def path(points):
        return np.rint((np.asarray(points) - [x, y]) * 4).astype(np.int32)
    aa = np.zeros((h*4, w*4), np.uint8)
    cv.fillPoly(aa, [path(outer)], 255)
    for ring in holes:
        if not all(cv.pointPolygonTest(path(outer), tuple(v.tolist()), False) > 0 for v in path(ring)):
            raise ValueError("Hole not inside the silhouette")
        cv.fillPoly(aa, [path(ring)], 0)
    alpha = cv.resize(aa, (w, h), interpolation=cv.INTER_AREA)
    if np.count_nonzero(alpha >= 128) < 8:
        raise ValueError("Empty or degenerate silhouette")
    return x, y, w, h, alpha


def _layout(spec, cv, np):
    width, height = spec["canvas"]
    if (type(width) is not int or type(height) is not int or min(width, height) < 8
            or max(width, height) > 30000 or width * height > MAX_PIXELS):
        raise ValueError("Invalid master dimensions")
    if not isinstance(spec.get("buildings"), list) or not 1 <= len(spec["buildings"]) <= 1024:
        raise ValueError("Supply a nonempty list of at most 1024 buildings")
    used = np.zeros((height, width), np.uint8)
    ids = set()
    layers = []
    for item in spec["buildings"]:
        key = item["id"]
        if (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", key)
                or key.casefold() in ids or re.fullmatch(r"(?i:aux|prn|nul|con|com[0-9]|lpt[0-9])", key)):
            raise ValueError("Invalid or duplicate building id")
        ids.add(key.casefold())
        x, y, w, h, alpha = _mask(item, width, height, cv, np)
        area = used[y:y+h, x:x+w]
        if np.any((area > 0) & (alpha > 0)):
            raise ValueError(f"{key}: overlapping cutouts. Split visible boundaries first.")
        # A padded box may contain part of a neighbouring silhouette.
        np.maximum(area, alpha, out=area)
        for field in ("occluded", "backup"):
            if field in item and not isinstance(item[field], bool):
                raise ValueError(f"{key}: {field} must be a boolean")
        layer = {name: item[name] for name in ("id", "outline", "holes", "name", "lightingProfile",
                                               "backup", "locationId", "zIndex", "occluded") if name in item}
        layer.update(x=x, y=y, width=w, height=h)
        layers.append((layer, alpha))
    if np.count_nonzero(used) > width*height*.88:
        raise ValueError("Insufficient background for local patching")
    cap = max(min(width, 1536), max(layer["width"]+2 for layer, _ in layers))
    left, top, band, right = 1, 1, 0, 0
    for layer, _ in sorted(layers, key=lambda pair: -pair[0]["height"]):
        w, h = layer["width"], layer["height"]
        if left + w + 1 > cap:
            left, top, band = 1, top+band+2, 0
        layer["sourceRect"] = {"x": left, "y": top, "width": w, "height": h}
        left += w+2
        right = max(right, left)
        band = max(band, h)
    bottom = top + band + 1
    if right*bottom > MAX_PIXELS or max(right, bottom) > 8192:
        raise ValueError("Atlas too large. Partition into smaller districts.")
    return layers, used, right, bottom


def extract(frames, outlines, out, plates=None):
    import cv2 as cv
    import numpy as np
    cv.setNumThreads(2)
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new output directory")
    spec = json.loads(outlines.read_text(encoding="utf-8"))
    layers, used, aw, ah = _layout(spec, cv, np)
    height, width = used.shape

    def decode(path):
        im = cv.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv.IMREAD_UNCHANGED)
        if im is None or im.shape != (height, width, 3) or im.dtype != np.uint8:
            raise ValueError(f"{path.name}: expected a registered opaque 8-bit RGB frame at {width}x{height}")
        return im

    def png(path, array):
        ok, result = cv.imencode(".png", array)
        if not ok:
            raise ValueError("Failed to encode PNG")
        path.write_bytes(result.tobytes())

    def save(path, obj):
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

    out.parent.mkdir(exist_ok=True, parents=True)
    mask = cv.dilate(np.uint8(used > 0)*255, np.ones((5, 5), np.uint8))
    if np.all(mask):
        raise ValueError("No visible background left for patching")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/"layers"
        stage.mkdir()
        bundle = {"canvas": [width, height], "atlas": [aw, ah], "mask": "sprites-day.png",
                  "patches": {}, "buildings": [row for row, _ in layers],
                  "patchMethod": "artist" if plates else "local-inpaint"}
        for key in EXPOSURES:
            image = decode(frames/(key+".png"))
            # Only the narrow exposed area under the moving sprite is shown.
            clean = decode(plates/(key+".png")) if plates else cv.inpaint(image, mask, 4, cv.INPAINT_NS)
            patch = np.zeros((ah, aw, 4), dtype=np.uint8)
            atlas = np.zeros_like(patch)
            (stage/key).mkdir()
            audit = {"canvas": [width, height], "cutouts": []}
            for layer, alpha in layers:
                x, y, w, h = (layer[n] for n in ("x", "y", "width", "height"))
                src = layer["sourceRect"]
                u, v = src["x"], src["y"]
                crop = atlas[v:v+h, u:u+w]
                crop[:, :, :3] = image[y:y+h, x:x+w]
                crop[:, :, 3] = alpha
                crop[alpha == 0, :3] = 0
                fill = patch[v:v+h, u:u+w]
                fill[:, :, :3] = clean[y:y+h, x:x+w]
                cover = cv.dilate(alpha, np.ones((5, 5), np.uint8))
                fill[:, :, 3] = cv.GaussianBlur(cover, (3, 3), .6)
                # Keep foreground trees, courtyards and other visible owners.
                if layer.get("occluded") or layer.get("holes"):
                    fill[:, :, 3] = alpha
                neighbours = (used[y:y+h, x:x+w] > 0) & (alpha == 0)
                fill[neighbours, 3] = 0
                fill[fill[:, :, 3] == 0, :3] = 0
                name = key + "/" + layer["id"] + ".png"
                png(stage/name, crop)
                audit["cutouts"].append({"id": layer["id"], "file": name, "x": x, "y": y})
            save(stage/("cutouts-"+key+".json"), audit)
            png(stage/("sprites-"+key+".png"), atlas)
            bundle["patches"][key] = "patch-"+key+".png"
            png(stage/bundle["patches"][key], patch)
            del image, clean, atlas, patch
        save(stage/"buildings.json", bundle)
        if out.exists() or out.is_symlink():
            raise ValueError("Output already exists")
        stage.rename(out)
    return bundle


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--frames", required=True, type=Path, help="day/dusk/night/moon.png")
    cli.add_argument("--outlines", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--plates", type=Path, help="Optional artist-painted backgrounds with identical file names")
    args = cli.parse_args()
    try:
        data = extract(args.frames, args.outlines, args.out, args.plates)
        print(f"{len(data['buildings'])} buildings x {len(EXPOSURES)} exposures. Review lift edges.")
    except (OSError, ImportError, KeyError, TypeError, ValueError) as exc:
        cli.error(str(exc))

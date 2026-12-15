#!/usr/bin/env python3
"""Key a white-backed building sheet into tightly cropped transparent sprites.

Only near-white pixels connected to a cell's outside are removed. Enclosed white
walls and windows remain opaque. A transparent source is treated as authoritative.
The output directory must be new, so an earlier batch is never overwritten.
"""

import argparse
import json
from pathlib import Path
import re


MAX_PIXELS = 32_000_000
ID_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)),
            *(f"lpt{i}" for i in range(10))}


def _dependencies():
    try:
        import cv2
        import numpy as np
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow, NumPy and OpenCV are required") from exc
    cv2.setNumThreads(2)
    return cv2, np, Image


def _validate_ids(ids, count):
    if len(ids) != count:
        raise ValueError(f"Expected {count} ids in row-major order")
    seen = set()
    for key in ids:
        folded = key.casefold()
        if not ID_PATTERN.fullmatch(key) or folded in RESERVED or folded in seen:
            raise ValueError(f"Invalid or duplicate id: {key!r}")
        seen.add(folded)


def _outside_background(rgb, cv, np):
    """Find exterior neutral light pixels while sealing one-pixel outline gaps."""
    lo = rgb.min(axis=2).astype(np.int16)
    hi = rgb.max(axis=2).astype(np.int16)
    near_white = (lo >= 218) & ((hi - lo) <= 28)
    barrier = cv.morphologyEx((~near_white).astype(np.uint8), cv.MORPH_CLOSE,
                              np.ones((3, 3), np.uint8))
    passable = near_white & (barrier == 0)
    count, labels = cv.connectedComponents(passable.astype(np.uint8), connectivity=4)
    if count == 1:
        return np.zeros(passable.shape, dtype=bool)
    edge_labels = np.unique(np.concatenate((labels[0], labels[-1],
                                            labels[:, 0], labels[:, -1])))
    return passable & np.isin(labels, edge_labels[edge_labels != 0])


def _key_cell(cell, cv, np):
    rgb = cell[:, :, :3]
    source_alpha = cell[:, :, 3]
    transparent_source = bool(np.any(source_alpha < 255))
    if transparent_source:
        alpha = source_alpha.copy()
    else:
        outside = _outside_background(rgb, cv, np)
        alpha = np.where(outside, 0, 255).astype(np.uint8)

    # Remove dust while keeping substantial detached parts (for example a
    # church's nearby annex). Report those islands for an artist to inspect.
    n, labels, stats, _ = cv.connectedComponentsWithStats(
        (alpha > 0).astype(np.uint8), connectivity=8)
    minimum = max(6, int(cell.shape[0] * cell.shape[1] * .000015))
    removed = 0
    islands = []
    for index in range(1, n):
        area = int(stats[index, cv.CC_STAT_AREA])
        if area < minimum:
            alpha[labels == index] = 0
            removed += 1
        else:
            islands.append(area)
    if not islands:
        raise ValueError("No building pixels found in a grid cell")

    yy, xx = np.nonzero(alpha)
    x0, y0, x1, y1 = int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1
    touch = {"left": bool(np.any(alpha[:, 0])),
             "top": bool(np.any(alpha[0, :])),
             "right": bool(np.any(alpha[:, -1])),
             "bottom": bool(np.any(alpha[-1, :]))}
    rgba = cell[y0:y1, x0:x1].copy()
    rgba[:, :, 3] = alpha[y0:y1, x0:x1]
    rgba[rgba[:, :, 3] == 0, :3] = 0
    rgba = np.pad(rgba, ((1, 1), (1, 1), (0, 0)), mode="constant")
    return rgba, (x0, y0, x1, y1), touch, sorted(islands, reverse=True), removed, transparent_source


def extract(input_path, cols, rows, ids, out):
    """Write a fresh sprite directory and return its report."""
    cv, np, Image = _dependencies()
    input_path = Path(input_path)
    out = Path(out)
    if cols < 1 or rows < 1 or cols * rows > 1024:
        raise ValueError("Grid must have 1 to 1024 cells")
    _validate_ids(ids, cols * rows)
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new output directory; existing outputs are untouched")
    with Image.open(input_path) as image:
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("Sheet is too large")
        if image.width < cols * 8 or image.height < rows * 8:
            raise ValueError("Grid cells are too small")
        sheet = np.asarray(image.convert("RGBA")).copy()
    height, width = sheet.shape[:2]
    pending = []
    report = {"input": str(input_path), "sheetSize": [width, height],
              "grid": [cols, rows], "sprites": []}
    for index, key in enumerate(ids):
        row, col = divmod(index, cols)
        gx0, gx1 = width * col // cols, width * (col + 1) // cols
        gy0, gy1 = height * row // rows, height * (row + 1) // rows
        rgba, bbox, touch, islands, removed, transparent = _key_cell(
            sheet[gy0:gy1, gx0:gx1], cv, np)
        global_bbox = [gx0 + bbox[0], gy0 + bbox[1], gx0 + bbox[2], gy0 + bbox[3]]
        warnings = []
        if any(touch.values()):
            warnings.append("touches-cell-edge: possible truncation or grid misalignment")
        if len(islands) > 1:
            warnings.append("detached-islands: review separate visible parts")
        report["sprites"].append({"id": key, "cell": [gx0, gy0, gx1, gy1],
                                  "inputBBox": global_bbox,
                                  "bboxInCell": list(bbox),
                                  "outputSize": [rgba.shape[1], rgba.shape[0]],
                                  "touchesCellEdge": touch,
                                  "possiblyTruncated": any(touch.values()),
                                  "islandAreas": islands,
                                  "removedMicroComponents": removed,
                                  "transparentSource": transparent,
                                  "warnings": warnings})
        pending.append((key, rgba))

    # All cells must validate before any output directory is created.
    out.mkdir(parents=True)
    for key, rgba in pending:
        Image.fromarray(rgba, "RGBA").save(out / f"{key}.png")
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--cols", required=True, type=int)
    parser.add_argument("--rows", required=True, type=int)
    parser.add_argument("--ids", required=True, nargs="+")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        report = extract(args.input, args.cols, args.rows, args.ids, args.out)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps({"out": str(args.out), "sprites": len(report["sprites"]),
                      "warnings": sum(bool(row["warnings"]) for row in report["sprites"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

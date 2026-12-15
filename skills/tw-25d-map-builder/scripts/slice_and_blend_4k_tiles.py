#!/usr/bin/env python3
"""
tools/slice_and_blend_4k_tiles.py
=================================
Quadrant (`2x2`) or Vertical (`1x3` / `1x4` for `9:21` portrait maps) Overlap
Slicer & Seamless Super-Resolution Merger for TavernWeave (TW) 2.5D Base Maps.

Subcommands:
1. `slice`:
   Slices a draft base map into uniform, overlapping grid tiles (`--grid 2x2`,
   `1x3`, `1x4`, or arbitrary `COLSxROWS`; `--overlap 0.15`) and writes
   `tiles_manifest.json` with exact pixel coordinates and neighbor overlap
   metadata so each tile can be upscaled 2x (or Nx) independently.
2. `merge`:
   Reads independently upscaled tiles + `tiles_manifest.json`, performs:
     a) Perceptual OkLab (or linear/sRGB) graph damped least-squares gain/offset
        normalization across all overlap pairs;
     b) Iterative separable box-filtered low-frequency luminance & color-field
        alignment across overlap zones with full-tile C1 raised-cosine decay
        (eliminating bright boxes and color-temperature seams while preserving
        100% of high-frequency super-resolved detail);
     c) Exact partition-of-unity 2D raised-cosine feathering across all 2-way
        overlap strips and 4-way quadrant intersections;
   and outputs the seamless 4K/5K merged master PNG or WebP.

Dependencies: Python 3.9+ standard library, Pillow (`PIL`), `numpy`.
Zero dependency on `scipy` or `cv2` (uses exact O(N) `np.cumsum` box-filter
pyramids and pure-NumPy OkLab color transforms).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# Perceptual OkLab <-> sRGB vectorized transforms (pure NumPy)
# ---------------------------------------------------------------------------


def srgb_to_linear(srgb: np.ndarray) -> np.ndarray:
    """Convert [0, 1] sRGB float32 array to linear RGB."""
    s = np.clip(srgb, 0.0, 1.0)
    return np.where(
        s <= 0.04045,
        s / 12.92,
        np.power((s + 0.055) / 1.055, 2.4),
    ).astype(np.float32)


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    """Convert linear RGB float32 array to [0, 1] sRGB."""
    c = np.clip(lin, 0.0, 1.0)
    return np.where(
        c <= 0.0031308,
        c * 12.92,
        1.055 * np.power(np.maximum(c, 1e-12), 1.0 / 2.4) - 0.055,
    ).astype(np.float32)


def srgb_to_oklab(srgb: np.ndarray) -> np.ndarray:
    """Convert HxWx3 [0, 1] sRGB float32 array to perceptual OkLab (L, a, b)."""
    lin = srgb_to_linear(srgb)
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = np.cbrt(np.maximum(l, 0.0))
    m_ = np.cbrt(np.maximum(m, 0.0))
    s_ = np.cbrt(np.maximum(s, 0.0))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_

    return np.stack([L, A, B], axis=-1).astype(np.float32)


def oklab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """Convert HxWx3 OkLab (L, a, b) float32 array back to [0, 1] sRGB."""
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]

    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    lin = np.stack([r, g, b], axis=-1)
    return linear_to_srgb(lin)


# ---------------------------------------------------------------------------
# Fast O(N) pure-NumPy 1D/2D Box-Filter Pyramid (`np.cumsum` integral blur)
# ---------------------------------------------------------------------------


def box_blur_1d(arr: np.ndarray, radius: int, axis: int, passes: int = 3) -> np.ndarray:
    """
    O(N) 1D multi-pass box blur along `axis` via cumulative sums (`np.cumsum`).
    3 passes closely approximate a smooth Gaussian low-pass kernel with zero
    dependency on `scipy` or `cv2`.
    """
    if radius <= 0 or arr.shape[axis] <= 1:
        return arr.astype(np.float32, copy=True)

    out = arr.astype(np.float32, copy=True)
    n = out.shape[axis]
    eff_rad = min(radius, max(1, n - 1))
    pad_mode = "reflect" if eff_rad < n else "edge"
    window = 2 * eff_rad + 1

    pad_spec = [(0, 0)] * out.ndim
    pad_spec[axis] = (eff_rad, eff_rad)

    zero_shape = list(out.shape)
    zero_shape[axis] = 1

    for _ in range(passes):
        padded = np.pad(out, pad_spec, mode=pad_mode)
        zero_prefix = np.zeros(zero_shape, dtype=np.float64)
        with_zero = np.concatenate([zero_prefix, padded.astype(np.float64)], axis=axis)
        csum = np.cumsum(with_zero, axis=axis, dtype=np.float64)

        sl_hi = [slice(None)] * out.ndim
        sl_lo = [slice(None)] * out.ndim
        sl_hi[axis] = slice(window, None)
        sl_lo[axis] = slice(None, -window)
        out = ((csum[tuple(sl_hi)] - csum[tuple(sl_lo)]) / float(window)).astype(np.float32)

    return out


def box_blur_2d(arr: np.ndarray, radius_y: int, radius_x: int, passes: int = 3) -> np.ndarray:
    """Separable O(N) 2D multi-pass box filter on HxWxC arrays."""
    tmp = box_blur_1d(arr, radius=radius_x, axis=1, passes=passes)
    return box_blur_1d(tmp, radius=radius_y, axis=0, passes=passes)


# ---------------------------------------------------------------------------
# Grid geometry & subcommand `slice`
# ---------------------------------------------------------------------------


def parse_grid_spec(grid_str: str) -> Tuple[int, int]:
    """Parse `COLSxROWS` string such as `2x2`, `1x3`, or `1x4`."""
    parts = grid_str.lower().strip().split("x")
    if len(parts) != 2:
        raise ValueError(f"Invalid --grid '{grid_str}': expected COLSxROWS (e.g. 2x2, 1x3, 1x4).")
    cols, rows = int(parts[0]), int(parts[1])
    if cols < 1 or rows < 1:
        raise ValueError(f"Invalid --grid '{grid_str}': cols and rows must both be >= 1.")
    return cols, rows


def compute_axis_intervals(length: int, count: int, overlap_frac: float) -> List[Tuple[int, int]]:
    """
    Partition `[0, length)` into `count` uniform-length intervals `[p0, p1)`
    such that adjacent intervals overlap by approximately `overlap_frac * tile_span`
    and cover `[0, length)` cleanly without out-of-bounds padding.
    """
    if count > length:
        raise ValueError(f"Grid has {count} tiles on a {length} px axis; tiles cannot be distinct.")
    if count == 1:
        return [(0, length)]

    if not (0.0 < overlap_frac < 0.5):
        raise ValueError(f"--overlap must be strictly between 0.0 and 0.5 (got {overlap_frac}).")

    # Solve: count * tile_span - (count - 1) * (overlap_frac * tile_span) >= length
    denom = count - (count - 1) * overlap_frac
    tile_span = int(math.ceil(length / denom))
    # Round up to even pixel dimension where possible for friendly 2x AI upscaling
    if tile_span < length and (tile_span % 2 == 1):
        tile_span += 1
    tile_span = min(length, max(4, tile_span))

    intervals: List[Tuple[int, int]] = []
    usable_travel = length - tile_span
    for idx in range(count):
        p0 = int(round(idx * usable_travel / float(count - 1)))
        p1 = p0 + tile_span
        if idx == count - 1:
            p0 = length - tile_span
            p1 = length
        intervals.append((p0, p1))

    # Guarantee strictly positive overlap between every consecutive pair
    for idx in range(count - 1):
        if intervals[idx + 1][0] <= intervals[idx][0]:
            raise ValueError(f"Grid produces duplicate tile positions on {length} px axis.")
        ov = intervals[idx][1] - intervals[idx + 1][0]
        if ov < 2:
            raise ValueError(
                f"Overlap too narrow ({ov} px) for axis length {length} with {count} tiles; "
                f"increase --overlap or reduce grid subdivisions."
            )
    return intervals


def cmd_slice(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"[ERROR] Input image does not exist: {input_path}", file=sys.stderr)
        return 2

    cols, rows = parse_grid_spec(args.grid)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(args.manifest_out) if args.manifest_out else (out_dir / "tiles_manifest.json")

    with Image.open(input_path) as src_img:
        has_alpha = "A" in src_img.getbands() or "transparency" in src_img.info
        work_mode = "RGBA" if has_alpha else "RGB"
        img = src_img.convert(work_mode)
        width, height = img.size

        x_intervals = compute_axis_intervals(width, cols, args.overlap)
        y_intervals = compute_axis_intervals(height, rows, args.overlap)

        ext = args.format.lower().lstrip(".")
        if ext not in {"png", "webp"}:
            raise ValueError(f"Unsupported --format '{args.format}'; choose png or webp.")

        tiles_meta: List[Dict[str, Any]] = []
        for r, (y0, y1) in enumerate(y_intervals):
            for c, (x0, x1) in enumerate(x_intervals):
                tile_id = f"tile_r{r}_c{c}"
                filename = f"{args.prefix}{tile_id}.{ext}"
                tile_path = out_dir / filename
                crop = img.crop((x0, y0, x1, y1))
                if ext == "png":
                    crop.save(tile_path, format="PNG")
                else:
                    crop.save(tile_path, format="WEBP", lossless=True, quality=100)

                neighbors: Dict[str, Any] = {}
                if c > 0:
                    prev_x0, prev_x1 = x_intervals[c - 1]
                    neighbors["left"] = {
                        "neighbor_id": f"tile_r{r}_c{c - 1}",
                        "overlap_box_canvas": [x0, y0, prev_x1, y1],
                        "overlap_width_px": prev_x1 - x0,
                    }
                if c + 1 < cols:
                    next_x0, _ = x_intervals[c + 1]
                    neighbors["right"] = {
                        "neighbor_id": f"tile_r{r}_c{c + 1}",
                        "overlap_box_canvas": [next_x0, y0, x1, y1],
                        "overlap_width_px": x1 - next_x0,
                    }
                if r > 0:
                    prev_y0, prev_y1 = y_intervals[r - 1]
                    neighbors["top"] = {
                        "neighbor_id": f"tile_r{r - 1}_c{c}",
                        "overlap_box_canvas": [x0, y0, x1, prev_y1],
                        "overlap_height_px": prev_y1 - y0,
                    }
                if r + 1 < rows:
                    next_y0, _ = y_intervals[r + 1]
                    neighbors["bottom"] = {
                        "neighbor_id": f"tile_r{r + 1}_c{c}",
                        "overlap_box_canvas": [x0, next_y0, x1, y1],
                        "overlap_height_px": y1 - next_y0,
                    }

                tiles_meta.append(
                    {
                        "id": tile_id,
                        "index": r * cols + c,
                        "row": r,
                        "col": c,
                        "filename": filename,
                        "x0": x0,
                        "y0": y0,
                        "x1": x1,
                        "y1": y1,
                        "width": x1 - x0,
                        "height": y1 - y0,
                        "neighbors": neighbors,
                    }
                )

    manifest: Dict[str, Any] = {
        "schema": "tw.tiles_manifest.v1",
        "source_image": input_path.name,
        "source_width": width,
        "source_height": height,
        "mode": work_mode,
        "grid": f"{cols}x{rows}",
        "cols": cols,
        "rows": rows,
        "requested_overlap": args.overlap,
        "recommended_upscale_factor": args.scale_hint,
        "expected_merged_width": int(round(width * args.scale_hint)),
        "expected_merged_height": int(round(height * args.scale_hint)),
        "x_intervals": [list(iv) for iv in x_intervals],
        "y_intervals": [list(iv) for iv in y_intervals],
        "tiles": tiles_meta,
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    elapsed = time.perf_counter() - t0
    tw0, th0 = tiles_meta[0]["width"], tiles_meta[0]["height"]
    print(
        f"[TW-SLICE:OK] {width}x{height} -> {len(tiles_meta)} tiles ({cols}x{rows}, "
        f"each {tw0}x{th0}, overlap={args.overlap:.0%}) in {elapsed:.3f}s\n"
        f"  Manifest: {manifest_path}"
    )
    return 0


# ---------------------------------------------------------------------------
# Subcommand `merge`: Tile Resolution, Low-Freq Alignment & Cosine Blending
# ---------------------------------------------------------------------------


def _resolve_upscaled_tile_path(
    tiles_dir: Path,
    tile_rec: Dict[str, Any],
) -> Path:
    """Locate an upscaled tile file, tolerating common upscaler suffixes or extension swaps."""
    fname = str(tile_rec["filename"])
    direct = tiles_dir / fname

    stem = Path(fname).stem
    tile_id = str(tile_rec["id"])
    candidate_stems = [
        f"{stem}_2x",
        f"{stem}_x2",
        f"{stem}_upscaled",
        f"{stem}_4k",
        tile_id,
        f"{tile_id}_2x",
        f"{tile_id}_upscaled",
        stem,
    ]
    for s in candidate_stems:
        for ext in (".png", ".webp", ".jpg", ".jpeg"):
            cand = tiles_dir / f"{s}{ext}"
            if cand.is_file():
                return cand

    if direct.is_file():
        return direct

    raise FileNotFoundError(
        f"Could not find upscaled tile for '{tile_id}' (expected '{direct}' or *_2x/*_upscaled variant)."
    )


def _solve_graph_gain_and_offset(
    tiles_work: Dict[Tuple[int, int], np.ndarray],
    x_ivs: List[Tuple[int, int]],
    y_ivs: List[Tuple[int, int]],
    cols: int,
    rows: int,
    is_oklab: bool,
) -> None:
    """
    Stage 1 Global Overlap Graph Alignment (in-place on `tiles_work`):
    Solves a damped linear least-squares system across all adjacent overlap
    pairs so tile-to-tile exposure gain and color-temperature offsets are
    globally balanced without drift accumulation along 1x3 / 1x4 chains.
    """
    n_tiles = rows * cols
    if n_tiles <= 1:
        return

    # Collect all adjacent overlap pairs: (idx_a, idx_b, slice_a, slice_b)
    pairs: List[Tuple[int, int, Tuple[slice, slice], Tuple[slice, slice]]] = []
    for r in range(rows):
        for c in range(cols):
            idx_a = r * cols + c
            x0_a, x1_a = x_ivs[c]
            y0_a, y1_a = y_ivs[r]
            if c + 1 < cols:
                idx_b = r * cols + (c + 1)
                x0_b, _ = x_ivs[c + 1]
                ov_w = x1_a - x0_b
                sl_a = (slice(0, y1_a - y0_a), slice((x1_a - x0_a) - ov_w, x1_a - x0_a))
                sl_b = (slice(0, y1_a - y0_a), slice(0, ov_w))
                pairs.append((idx_a, idx_b, sl_a, sl_b))
            if r + 1 < rows:
                idx_b = (r + 1) * cols + c
                y0_b, _ = y_ivs[r + 1]
                ov_h = y1_a - y0_b
                sl_a = (slice((y1_a - y0_a) - ov_h, y1_a - y0_a), slice(0, x1_a - x0_a))
                sl_b = (slice(0, ov_h), slice(0, x1_a - x0_a))
                pairs.append((idx_a, idx_b, sl_a, sl_b))

    if not pairs:
        return

    # 1a. Damped log-gain solver on luminance / RGB channels
    gain_channels = [0] if is_oklab else [0, 1, 2]
    reg_gain = 0.35
    for ch in gain_channels:
        a_rows: List[np.ndarray] = []
        b_vals: List[float] = []
        for idx_a, idx_b, sl_a, sl_b in pairs:
            ra, ca = divmod(idx_a, cols)
            rb, cb = divmod(idx_b, cols)
            patch_a = tiles_work[(ra, ca)][sl_a[0], sl_a[1], ch]
            patch_b = tiles_work[(rb, cb)][sl_b[0], sl_b[1], ch]
            std_a = float(np.std(patch_a))
            std_b = float(np.std(patch_b))
            if std_a > 0.015 and std_b > 0.015:
                row_vec = np.zeros((n_tiles,), dtype=np.float64)
                row_vec[idx_a] = 1.0
                row_vec[idx_b] = -1.0
                a_rows.append(row_vec)
                b_vals.append(math.log(std_b / std_a))

        if a_rows:
            # Anchor average log-gain = 0 + gentle Tikhonov regularization
            anchor = np.full((1, n_tiles), 2.0, dtype=np.float64)
            reg_mat = np.eye(n_tiles, dtype=np.float64) * reg_gain
            mat = np.vstack([np.asarray(a_rows), anchor, reg_mat])
            rhs = np.concatenate(
                [np.asarray(b_vals, dtype=np.float64), np.zeros((1 + n_tiles,), dtype=np.float64)]
            )
            log_gains, _, _, _ = np.linalg.lstsq(mat, rhs, rcond=None)
            gains = np.clip(np.exp(log_gains), 0.85, 1.18)
            for r in range(rows):
                for c in range(cols):
                    g = float(gains[r * cols + c])
                    arr = tiles_work[(r, c)][..., ch]
                    mean_v = float(np.mean(arr))
                    tiles_work[(r, c)][..., ch] = (mean_v + (arr - mean_v) * g).astype(np.float32)

    # 1b. Exact damped least-squares additive offset solver across all 3 channels
    reg_off = 0.05
    for ch in range(3):
        a_rows = []
        b_vals = []
        for idx_a, idx_b, sl_a, sl_b in pairs:
            ra, ca = divmod(idx_a, cols)
            rb, cb = divmod(idx_b, cols)
            mean_a = float(np.mean(tiles_work[(ra, ca)][sl_a[0], sl_a[1], ch]))
            mean_b = float(np.mean(tiles_work[(rb, cb)][sl_b[0], sl_b[1], ch]))
            row_vec = np.zeros((n_tiles,), dtype=np.float64)
            row_vec[idx_a] = 1.0
            row_vec[idx_b] = -1.0
            a_rows.append(row_vec)
            b_vals.append(mean_b - mean_a)

        anchor = np.full((1, n_tiles), 2.5, dtype=np.float64)
        reg_mat = np.eye(n_tiles, dtype=np.float64) * reg_off
        mat = np.vstack([np.asarray(a_rows), anchor, reg_mat])
        rhs = np.concatenate(
            [np.asarray(b_vals, dtype=np.float64), np.zeros((1 + n_tiles,), dtype=np.float64)]
        )
        offsets, _, _, _ = np.linalg.lstsq(mat, rhs, rcond=None)
        max_shift = 0.18 if (not is_oklab or ch == 0) else 0.08
        offsets = np.clip(offsets, -max_shift, max_shift)
        for r in range(rows):
            for c in range(cols):
                tiles_work[(r, c)][..., ch] += np.float32(offsets[r * cols + c])


def _raised_cosine_edge_decay(length: int, plateau_px: int, from_end: bool = False) -> np.ndarray:
    """
    Smooth C1 1D decay profile across `length` pixels:
      - Holds `1.0` inside the seam half-overlap `[0, plateau_px)`
      - Decays via `0.5 * (1 + cos(pi * u))` to `0.0` across `[plateau_px, decay_end)`
        spanning 85% of the tile so zero abrupt box edges can ever appear.
    """
    coords = np.arange(length, dtype=np.float32)
    if from_end:
        coords = (length - 1) - coords
    decay_end = max(float(plateau_px + 2), 0.88 * float(length))
    u = np.clip((coords - float(plateau_px)) / max(1.0, decay_end - float(plateau_px)), 0.0, 1.0)
    w = 0.5 * (1.0 + np.cos(np.pi * u))
    return w.astype(np.float32)


def _align_local_lowfreq_fields(
    tiles_work: Dict[Tuple[int, int], np.ndarray],
    x_ivs: List[Tuple[int, int]],
    y_ivs: List[Tuple[int, int]],
    cols: int,
    rows: int,
    passes: int,
    blur_radius: Optional[int],
) -> None:
    """
    Stage 2 Local Low-Frequency Luminance/Color-Field Alignment (in-place):
    Iteratively computes separable box-filtered low-frequency seam residuals
    `0.5 * (neighbor - self)` along every shared overlap strip and propagates
    each smoothed 1D/2D boundary correction smoothly across the entire tile via
    C1 raised-cosine decay.
    """
    if rows * cols <= 1 or passes <= 0:
        return

    sample_h, sample_w, _ = tiles_work[(0, 0)].shape
    auto_rad = max(24, min(sample_h, sample_w) // 10)
    rad = blur_radius if (blur_radius is not None and blur_radius > 0) else auto_rad

    for _ in range(passes):
        updates: Dict[Tuple[int, int], np.ndarray] = {}
        for r in range(rows):
            for c in range(cols):
                cur = tiles_work[(r, c)]
                th, tw, _ = cur.shape
                x0, x1 = x_ivs[c]
                y0, y1 = y_ivs[r]

                acc_field = np.zeros((th, tw, 3), dtype=np.float32)
                acc_weight = np.zeros((th, tw, 1), dtype=np.float32)

                # Top neighbor overlap
                if r > 0:
                    nbr = tiles_work[(r - 1, c)]
                    _, py1 = y_ivs[r - 1]
                    ov_h = py1 - y0
                    res_strip = 0.5 * (nbr[nbr.shape[0] - ov_h :, :, :] - cur[:ov_h, :, :])
                    # Collapse across overlap height (seam-weighted) & box-blur tangentially along X
                    wy_seam = np.sin(np.linspace(0.15 * np.pi, 0.85 * np.pi, ov_h, dtype=np.float32))
                    wy_seam /= np.sum(wy_seam)
                    prof_x = np.tensordot(wy_seam, res_strip, axes=([0], [0]))[None, :, :]  # 1 x tw x 3
                    prof_x = box_blur_1d(prof_x, radius=rad, axis=1, passes=3)
                    decay_y = _raised_cosine_edge_decay(th, plateau_px=ov_h // 2, from_end=False)[:, None, None]
                    acc_field += decay_y * prof_x
                    acc_weight += decay_y

                # Bottom neighbor overlap
                if r + 1 < rows:
                    nbr = tiles_work[(r + 1, c)]
                    ny0, _ = y_ivs[r + 1]
                    ov_h = y1 - ny0
                    res_strip = 0.5 * (nbr[:ov_h, :, :] - cur[th - ov_h :, :, :])
                    wy_seam = np.sin(np.linspace(0.15 * np.pi, 0.85 * np.pi, ov_h, dtype=np.float32))
                    wy_seam /= np.sum(wy_seam)
                    prof_x = np.tensordot(wy_seam, res_strip, axes=([0], [0]))[None, :, :]
                    prof_x = box_blur_1d(prof_x, radius=rad, axis=1, passes=3)
                    decay_y = _raised_cosine_edge_decay(th, plateau_px=ov_h // 2, from_end=True)[:, None, None]
                    acc_field += decay_y * prof_x
                    acc_weight += decay_y

                # Left neighbor overlap
                if c > 0:
                    nbr = tiles_work[(r, c - 1)]
                    _, px1 = x_ivs[c - 1]
                    ov_w = px1 - x0
                    res_strip = 0.5 * (nbr[:, nbr.shape[1] - ov_w :, :] - cur[:, :ov_w, :])
                    wx_seam = np.sin(np.linspace(0.15 * np.pi, 0.85 * np.pi, ov_w, dtype=np.float32))
                    wx_seam /= np.sum(wx_seam)
                    prof_y = np.tensordot(res_strip, wx_seam, axes=([1], [0]))[:, None, :]  # th x 1 x 3
                    prof_y = box_blur_1d(prof_y, radius=rad, axis=0, passes=3)
                    decay_x = _raised_cosine_edge_decay(tw, plateau_px=ov_w // 2, from_end=False)[None, :, None]
                    acc_field += decay_x * prof_y
                    acc_weight += decay_x

                # Right neighbor overlap
                if c + 1 < cols:
                    nbr = tiles_work[(r, c + 1)]
                    nx0, _ = x_ivs[c + 1]
                    ov_w = x1 - nx0
                    res_strip = 0.5 * (nbr[:, :ov_w, :] - cur[:, tw - ov_w :, :])
                    wx_seam = np.sin(np.linspace(0.15 * np.pi, 0.85 * np.pi, ov_w, dtype=np.float32))
                    wx_seam /= np.sum(wx_seam)
                    prof_y = np.tensordot(res_strip, wx_seam, axes=([1], [0]))[:, None, :]
                    prof_y = box_blur_1d(prof_y, radius=rad, axis=0, passes=3)
                    decay_x = _raised_cosine_edge_decay(tw, plateau_px=ov_w // 2, from_end=True)[None, :, None]
                    acc_field += decay_x * prof_y
                    acc_weight += decay_x

                # Normalize where perpendicular overlap decays intersect (e.g. 2x2 corners)
                norm_denom = np.maximum(acc_weight, 1.0)
                updates[(r, c)] = acc_field / norm_denom

        for key, delta in updates.items():
            tiles_work[key] += delta


def _build_1d_raised_cosine_weights(
    intervals: List[Tuple[int, int]],
    idx: int,
) -> np.ndarray:
    """
    Construct exact partition-of-unity 1D raised-cosine feathering weights for
    interval `idx` among `intervals`.

    On every shared overlap `[a, b]` of width `L = b - a`:
      - Leading tile ramps down as `0.5 * (1 + cos(pi * (x + 0.5 - a) / L))`
      - Trailing tile ramps up as `0.5 * (1 - cos(pi * (x + 0.5 - a) / L))`
    These two weights sum identically to `1.0` at every pixel center!
    """
    p0, p1 = intervals[idx]
    span = p1 - p0
    w = np.ones((span,), dtype=np.float32)

    if idx > 0:
        _, prev_p1 = intervals[idx - 1]
        ov_left = prev_p1 - p0
        if ov_left > 0:
            t = (np.arange(ov_left, dtype=np.float32) + 0.5) / float(ov_left)
            w[:ov_left] *= 0.5 * (1.0 - np.cos(np.pi * t))

    if idx + 1 < len(intervals):
        next_p0, _ = intervals[idx + 1]
        ov_right = p1 - next_p0
        if ov_right > 0:
            t = (np.arange(ov_right, dtype=np.float32) + 0.5) / float(ov_right)
            w[span - ov_right :] *= 0.5 * (1.0 + np.cos(np.pi * t))

    return w


def cmd_merge(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print(f"[ERROR] Manifest file not found: {manifest_path}", file=sys.stderr)
        return 2

    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    tiles_dir = Path(args.tiles_dir) if args.tiles_dir else manifest_path.parent
    if not tiles_dir.is_dir():
        print(f"[ERROR] Tiles directory not found: {tiles_dir}", file=sys.stderr)
        return 2

    cols = int(manifest["cols"])
    rows = int(manifest["rows"])
    src_w = int(manifest["source_width"])
    src_h = int(manifest["source_height"])
    tiles_list: List[Dict[str, Any]] = manifest["tiles"]
    if cols < 1 or rows < 1 or src_w < 1 or src_h < 1 or len(tiles_list) != cols * rows:
        raise ValueError("Manifest grid, canvas, or tile count is invalid")
    positions = [(int(t["row"]), int(t["col"])) for t in tiles_list]
    if set(positions) != {(r, c) for r in range(rows) for c in range(cols)}:
        raise ValueError("Manifest must contain each grid position exactly once")

    # Resolve tile image paths and detect upscale factor if `--scale` is omitted
    resolved_paths: Dict[Tuple[int, int], Path] = {}
    actual_sizes: Dict[Tuple[int, int], Tuple[int, int]] = {}
    detected_scales: List[float] = []
    has_alpha = False

    for rec in tiles_list:
        r, c = int(rec["row"]), int(rec["col"])
        tp = _resolve_upscaled_tile_path(tiles_dir, rec)
        resolved_paths[(r, c)] = tp
        with Image.open(tp) as probe:
            uw, uh = probe.size
            actual_sizes[(r, c)] = (uw, uh)
            if "A" in probe.getbands() or "transparency" in probe.info:
                has_alpha = True
        detected_scales.append(uw / float(rec["width"]))
        detected_scales.append(uh / float(rec["height"]))

    if args.scale is not None:
        scale_x = scale_y = float(args.scale)
    else:
        med_scale = float(np.median(detected_scales))
        # Snap clean near-integer scale factors (e.g. 1.998 -> 2.0 when AI upscaler rounded to multiple of 8/64)
        nearest_half = round(med_scale * 2.0) / 2.0
        if abs(med_scale - nearest_half) < 0.03 and nearest_half >= 1.0:
            med_scale = nearest_half
        scale_x = scale_y = med_scale

    if not math.isfinite(scale_x) or scale_x <= 0:
        raise ValueError("Upscale factor must be finite and greater than zero")
    expected_scale = float(args.scale if args.scale is not None else manifest.get("recommended_upscale_factor", 1.0))
    if not math.isfinite(expected_scale) or expected_scale <= 0:
        raise ValueError("Expected upscale factor must be finite and greater than zero")
    if abs(scale_x - expected_scale) / expected_scale > 0.03:
        raise ValueError(f"Detected {scale_x:.3f}x tiles, expected {expected_scale:.3f}x; check --tiles-dir or --scale")

    out_w = int(round(src_w * scale_x))
    out_h = int(round(src_h * scale_y))
    if out_w < 1 or out_h < 1:
        raise ValueError("Upscale factor produces an empty merged canvas")
    if out_w * out_h > 24_000_000:
        raise ValueError("Merged canvas exceeds 24 million pixels; reduce scale or process in smaller stages")

    # Scale axis intervals accurately to merged target pixel coordinates
    raw_x_ivs = manifest.get("x_intervals")
    raw_y_ivs = manifest.get("y_intervals")
    if not raw_x_ivs or not raw_y_ivs:
        # Reconstruct from tile records if manifest came from custom tool
        col_map = {int(t["col"]): (int(t["x0"]), int(t["x1"])) for t in tiles_list}
        row_map = {int(t["row"]): (int(t["y0"]), int(t["y1"])) for t in tiles_list}
        raw_x_ivs = [col_map[c] for c in range(cols)]
        raw_y_ivs = [row_map[r] for r in range(rows)]
    for axis, intervals, length, count in (("x", raw_x_ivs, src_w, cols), ("y", raw_y_ivs, src_h, rows)):
        if len(intervals) != count or intervals[0][0] != 0 or intervals[-1][1] != length:
            raise ValueError(f"Manifest {axis} intervals do not cover the source canvas")
        for i, (start, end) in enumerate(intervals):
            if start < 0 or end > length or start >= end:
                raise ValueError(f"Manifest {axis} interval {i} is invalid")
            if i and (start <= intervals[i - 1][0] or start >= intervals[i - 1][1]):
                raise ValueError(f"Manifest {axis} intervals must have distinct starts and positive overlap")
            if i >= 2 and start < intervals[i - 2][1]:
                raise ValueError(f"Manifest {axis} intervals overlap more than two tiles")
    for rec in tiles_list:
        r, c = int(rec["row"]), int(rec["col"])
        x0, x1 = raw_x_ivs[c]
        y0, y1 = raw_y_ivs[r]
        if (int(rec["x0"]), int(rec["y0"]), int(rec["x1"]), int(rec["y1"])) != (x0, y0, x1, y1):
            raise ValueError(f"Manifest tile {r},{c} coordinates disagree with axis intervals")
        if (int(rec["width"]), int(rec["height"])) != (x1 - x0, y1 - y0):
            raise ValueError(f"Manifest tile {r},{c} dimensions disagree with axis intervals")

    scaled_x_ivs: List[Tuple[int, int]] = []
    for idx, (x0, x1) in enumerate(raw_x_ivs):
        sx0 = 0 if idx == 0 else int(round(x0 * scale_x))
        sx1 = out_w if idx == cols - 1 else int(round(x1 * scale_x))
        scaled_x_ivs.append((sx0, sx1))

    scaled_y_ivs: List[Tuple[int, int]] = []
    for idx, (y0, y1) in enumerate(raw_y_ivs):
        sy0 = 0 if idx == 0 else int(round(y0 * scale_y))
        sy1 = out_h if idx == rows - 1 else int(round(y1 * scale_y))
        scaled_y_ivs.append((sy0, sy1))

    use_oklab = args.color_space == "oklab"
    tiles_color: Dict[Tuple[int, int], np.ndarray] = {}
    tiles_alpha: Dict[Tuple[int, int], np.ndarray] = {}

    for r in range(rows):
        sy0, sy1 = scaled_y_ivs[r]
        target_th = sy1 - sy0
        for c in range(cols):
            sx0, sx1 = scaled_x_ivs[c]
            target_tw = sx1 - sx0
            tp = resolved_paths[(r, c)]
            actual_w, actual_h = actual_sizes[(r, c)]
            if abs(actual_w - target_tw) > max(2, target_tw * 0.03) or abs(actual_h - target_th) > max(2, target_th * 0.03):
                raise ValueError(
                    f"Tile {r},{c} is {actual_w}x{actual_h}, expected about {target_tw}x{target_th}; wrong image or scale"
                )
            with Image.open(tp) as timg:
                conv = timg.convert("RGBA" if has_alpha else "RGB")
                if conv.size != (target_tw, target_th):
                    conv = conv.resize((target_tw, target_th), Image.Resampling.LANCZOS)
                arr = np.asarray(conv, dtype=np.float32) / 255.0

            rgb = arr[..., :3]
            tiles_color[(r, c)] = srgb_to_oklab(rgb) if use_oklab else rgb.copy()
            if has_alpha:
                tiles_alpha[(r, c)] = arr[..., 3]

    # Perform overlap luminance / color-field alignment
    align_mode = args.align_mode
    if has_alpha and align_mode != "none" and any(np.any(a < 1.0) for a in tiles_alpha.values()):
        raise ValueError("Color alignment of transparent tiles is unsupported; use --align-mode none")
    if align_mode in {"hybrid", "affine"}:
        _solve_graph_gain_and_offset(
            tiles_work=tiles_color,
            x_ivs=scaled_x_ivs,
            y_ivs=scaled_y_ivs,
            cols=cols,
            rows=rows,
            is_oklab=use_oklab,
        )

    if align_mode in {"hybrid", "field"}:
        _align_local_lowfreq_fields(
            tiles_work=tiles_color,
            x_ivs=scaled_x_ivs,
            y_ivs=scaled_y_ivs,
            cols=cols,
            rows=rows,
            passes=args.field_passes,
            blur_radius=args.blur_radius,
        )

    # Convert aligned color buffers back to [0, 1] sRGB and blend with 2D raised-cosine windows
    canvas_rgb = np.zeros((out_h, out_w, 3), dtype=np.float32)
    canvas_wsum = np.zeros((out_h, out_w, 1), dtype=np.float32)
    canvas_rgb_weight = np.zeros((out_h, out_w, 1), dtype=np.float32) if has_alpha else None
    canvas_alpha = np.zeros((out_h, out_w), dtype=np.float32) if has_alpha else None

    wx_list = [_build_1d_raised_cosine_weights(scaled_x_ivs, c) for c in range(cols)]
    wy_list = [_build_1d_raised_cosine_weights(scaled_y_ivs, r) for r in range(rows)]

    for r in range(rows):
        sy0, sy1 = scaled_y_ivs[r]
        wy = wy_list[r][:, None]
        for c in range(cols):
            sx0, sx1 = scaled_x_ivs[c]
            wx = wx_list[c][None, :]
            w2d = (wy * wx)[:, :, None]  # th x tw x 1

            tile_srgb = (
                oklab_to_srgb(tiles_color[(r, c)])
                if use_oklab
                else np.clip(tiles_color[(r, c)], 0.0, 1.0)
            )
            if has_alpha and canvas_rgb_weight is not None:
                color_weight = w2d * tiles_alpha[(r, c)][:, :, None]
                canvas_rgb[sy0:sy1, sx0:sx1, :] += tile_srgb * color_weight
                canvas_rgb_weight[sy0:sy1, sx0:sx1, :] += color_weight
            else:
                canvas_rgb[sy0:sy1, sx0:sx1, :] += tile_srgb * w2d
            canvas_wsum[sy0:sy1, sx0:sx1, :] += w2d
            if has_alpha and canvas_alpha is not None:
                canvas_alpha[sy0:sy1, sx0:sx1] += tiles_alpha[(r, c)] * w2d[:, :, 0]

    # Exact partition-of-unity safety normalization
    canvas_rgb /= np.maximum(canvas_rgb_weight if canvas_rgb_weight is not None else canvas_wsum, 1e-6)
    out_u8_rgb = np.clip(np.rint(canvas_rgb * 255.0), 0.0, 255.0).astype(np.uint8)

    if has_alpha and canvas_alpha is not None:
        canvas_alpha /= np.maximum(canvas_wsum[:, :, 0], 1e-6)
        out_u8_a = np.clip(np.rint(canvas_alpha * 255.0), 0.0, 255.0).astype(np.uint8)
        final_arr = np.dstack([out_u8_rgb, out_u8_a])
        pil_out = Image.fromarray(final_arr, mode="RGBA")
    else:
        pil_out = Image.fromarray(out_u8_rgb, mode="RGB")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_ext = out_path.suffix.lower()
    if out_ext not in {".png", ".webp"}:
        raise ValueError("--output must end with .png or .webp")
    if out_ext == ".webp":
        pil_out.save(
            out_path,
            format="WEBP",
            lossless=bool(args.webp_lossless),
            quality=int(args.webp_quality),
            method=4,
        )
    else:
        pil_out.save(out_path, format="PNG")

    elapsed = time.perf_counter() - t0
    print(
        f"[TW-MERGE:OK] Merged {rows * cols} tiles ({cols}x{rows}, scale={scale_x:.2f}x, "
        f"align={align_mode}/{args.color_space}) -> {out_w}x{out_h} at '{out_path}' ({elapsed:.3f}s)"
    )
    return 0


# ---------------------------------------------------------------------------
# CLI Parser
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slice_and_blend_4k_tiles.py",
        description=(
            "Quadrant (2x2) or Vertical (1x3 / 1x4 for 9:21 portrait maps) Overlap "
            "Slicer & Seamless Low-Frequency-Aligned 4K/5K Merger for TW Maps."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # --- `slice` subcommand ---
    p_slice = subparsers.add_parser(
        "slice",
        help="Slice a draft base map into uniform overlapping tiles + tiles_manifest.json.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p_slice.add_argument(
        "--input",
        "-i",
        required=True,
        help="Path to the draft base map image (PNG/WebP/JPEG).",
    )
    p_slice.add_argument(
        "--out-dir",
        "-o",
        required=True,
        help="Output directory for sliced tile images and tiles_manifest.json.",
    )
    p_slice.add_argument(
        "--manifest-out",
        default=None,
        help="Optional explicit output path for tiles_manifest.json (defaults to <out-dir>/tiles_manifest.json).",
    )
    p_slice.add_argument(
        "--grid",
        default="2x2",
        help="Tile grid layout COLSxROWS (e.g. '2x2' quadrant, '1x3' or '1x4' vertical 9:21 portrait).",
    )
    p_slice.add_argument(
        "--overlap",
        type=float,
        default=0.15,
        help="Fractional overlap between adjacent tiles (0.02..0.49, e.g. 0.15 for 15%% overlap).",
    )
    p_slice.add_argument(
        "--scale-hint",
        type=float,
        default=2.0,
        help="Recommended independent per-tile upscale factor recorded in tiles_manifest.json.",
    )
    p_slice.add_argument(
        "--format",
        choices=["png", "webp"],
        default="png",
        help="Image format for sliced draft tiles.",
    )
    p_slice.add_argument(
        "--prefix",
        default="",
        help="Optional filename prefix prepended to each sliced tile (e.g. 'day_').",
    )
    p_slice.set_defaults(func=cmd_slice)

    # --- `merge` subcommand ---
    p_merge = subparsers.add_parser(
        "merge",
        help="Align low-frequency color/luminance fields and raised-cosine feather upscaled tiles into a 4K/5K master.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p_merge.add_argument(
        "--manifest",
        "-m",
        required=True,
        help="Path to tiles_manifest.json produced by `slice`.",
    )
    p_merge.add_argument(
        "--tiles-dir",
        "-t",
        default=None,
        help="Directory containing upscaled tiles (defaults to the directory containing --manifest).",
    )
    p_merge.add_argument(
        "--output",
        "-o",
        required=True,
        help="Output path for the seamless merged 4K/5K master (.png or .webp).",
    )
    p_merge.add_argument(
        "--scale",
        type=float,
        default=None,
        help="Explicit upscale factor (e.g. 2.0); auto-detected from upscaled tile dimensions if omitted.",
    )
    p_merge.add_argument(
        "--color-space",
        choices=["oklab", "rgb"],
        default="oklab",
        help="Working color space for low-frequency luminance/color-temperature field alignment.",
    )
    p_merge.add_argument(
        "--align-mode",
        choices=["hybrid", "field", "affine", "none"],
        default="hybrid",
        help=(
            "Overlap alignment strategy: 'hybrid' (graph least-squares gain/offset + "
            "box-filtered low-frequency spatial field), 'field' (spatial field only), "
            "'affine' (per-tile gain/offset only), or 'none' (cosine feathering only)."
        ),
    )
    p_merge.add_argument(
        "--field-passes",
        type=int,
        default=4,
        help="Number of symmetric Jacobi low-frequency seam-field relaxation passes.",
    )
    p_merge.add_argument(
        "--blur-radius",
        type=int,
        default=None,
        help="Override 1D/2D box-filter smoothing radius in upscaled pixels (auto-scaled if omitted).",
    )
    p_merge.add_argument(
        "--webp-quality",
        type=int,
        default=95,
        help="WebP compression quality (1..100) when --output ends with .webp.",
    )
    p_merge.add_argument(
        "--webp-lossless",
        action="store_true",
        help="Save lossless WebP when --output ends with .webp.",
    )
    p_merge.set_defaults(func=cmd_merge)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

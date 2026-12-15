#!/usr/bin/env python3
"""
tools/audit_map_cutouts.py
==========================
Automated Hard-Assertion QA Auditor for TavernWeave (TW) 2.5D Outdoor Map Base
Images & Independent Building Cutout Layers.

Checks performed:
1. Base map 4-edge pixel-stretch stripe detection (`--base-maps`):
   Compares outer border row/column step-to-step normal gradients, tangential
   variance, duplicate clamp-run lengths, and gradient continuity ratios against
   interior reference bands across all 4 borders (top, bottom, left, right),
   plus cross-variant canvas dimension consistency.
2. Independent RGBA building cutout layer checks (`--cutouts-dir` + optional
   `--manifest`):
   a) Single 8-connected component check (`alpha > --alpha-tol`) via an exact,
      pure-NumPy + stdlib RLE Union-Find solver (zero requirement on `scipy` or
      `cv2`), flagging any stray floating grass/dust islands whose pixel area
      exceeds `--min-island-px`.
   b) All-pairs `0 px` pixel-overlap matrix check across all N building layers
      in global canvas coordinates, reporting exact overlapping pixel counts and
      bounding boxes for every pair `(A, B)` where `alpha_A > tol` and
      `alpha_B > tol`, asserting `0` overlapping pixels.
3. Structured JSON QA report (`--report-out`) and optional visual QA highlight
   overlay PNG (`--heatmap-out`), exiting with code `0` on pass and `1` on any
   assertion failure.

Dependencies: Python 3.9+ standard library, Pillow (`PIL`), `numpy`.
Optional (graceful fallback if absent): `scipy`, `cv2`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

try:
    from scipy import ndimage as _scipy_ndimage  # type: ignore
except ImportError:
    _scipy_ndimage = None

try:
    import cv2 as _cv2  # type: ignore
except ImportError:
    _cv2 = None


SUPPORTED_IMAGE_EXTS = {".png", ".webp"}


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class EdgeBandAudit:
    edge: str
    border_band_px: int
    interior_band_px: int
    duplicate_clamp_run_px: int
    border_normal_grad_mean: float
    interior_normal_grad_mean: float
    normal_grad_continuity_ratio: float
    border_tangential_grad_mean: float
    border_line_std_mean: float
    interior_line_std_mean: float
    variance_continuity_ratio: float
    normal_to_tangent_ratio: float
    flagged_stripe_artifact: bool
    reasons: List[str] = field(default_factory=list)


@dataclass
class BaseMapAudit:
    file: str
    path: str
    width: int
    height: int
    mode: str
    edges: Dict[str, EdgeBandAudit]
    passed: bool
    failure_reasons: List[str] = field(default_factory=list)


@dataclass
class ComponentInfo:
    component_id: int
    pixel_count: int
    bbox_local: Tuple[int, int, int, int]   # (x, y, w, h)
    bbox_global: Tuple[int, int, int, int]  # (x, y, w, h)


@dataclass
class CutoutAudit:
    layer_index: int
    layer_id: str
    file: str
    path: str
    width: int
    height: int
    offset_x: int
    offset_y: int
    opaque_pixel_count: int
    active_bbox_global: Optional[Tuple[int, int, int, int]]  # (x, y, w, h)
    total_components: int
    primary_component: Optional[ComponentInfo]
    sub_threshold_islands: List[ComponentInfo]
    flagged_islands: List[ComponentInfo]
    passed: bool
    failure_reasons: List[str] = field(default_factory=list)


@dataclass
class OverlapPairRecord:
    index_a: int
    index_b: int
    id_a: str
    id_b: str
    overlap_pixels: int
    bbox_global: Tuple[int, int, int, int]        # (x, y, w, h)
    bounds_min_max: Tuple[int, int, int, int]     # (x0, y0, x1_incl, y1_incl)


# ---------------------------------------------------------------------------
# 1. Base map 4-edge pixel-stretch stripe detector
# ---------------------------------------------------------------------------


def _extract_oriented_strip(rgb: np.ndarray, edge: str) -> np.ndarray:
    """
    Re-orient an HxWxC float32 RGB array so row 0 is ALWAYS the outermost edge
    line and increasing row index moves inward along the inward normal, while
    columns run tangentially along the border.
    """
    if edge == "top":
        return rgb
    if edge == "bottom":
        return rgb[::-1, :, :]
    if edge == "left":
        return np.transpose(rgb, (1, 0, 2))
    if edge == "right":
        return np.transpose(rgb[:, ::-1, :], (1, 0, 2))
    raise ValueError(f"Unknown edge: {edge}")


def audit_single_edge(
    rgb: np.ndarray,
    edge: str,
    edge_band: int,
    interior_band: int,
    clamp_diff_tol: float,
    max_clamp_run_px: int,
    min_grad_continuity: float,
    min_tangent_activity: float,
) -> EdgeBandAudit:
    """
    Detect 4-edge pixel-stretch / border-clamp stripe artifacts on one edge.

    Pixel-stretch stripes occur when outpainting, padding, or aspect-crop
    workflows repeat or linearly stretch edge pixels perpendicular to the image
    boundary. Their signature is:
      - Non-trivial tangential variation along the edge (`tangential_grad >=
        min_tangent_activity`, distinguishing textured stretch stripes from a
        genuinely uniform solid sky/frame); AND
      - Near-zero inward normal step-to-step gradient (`|line[i+1] - line[i]|`)
        across multiple consecutive outer rows/columns, OR a sharp collapse in
        normal-gradient continuity relative to the adjacent interior band.
    """
    oriented = _extract_oriented_strip(rgb, edge)
    depth, length, _ = oriented.shape

    b_px = max(2, min(edge_band, depth // 4))
    i_start = b_px
    i_end = max(i_start + 4, min(b_px + interior_band, depth // 2))
    i_px = i_end - i_start

    if length > 1:
        tangential_diffs = np.mean(
            np.abs(oriented[:i_end, 1:, :] - oriented[:i_end, :-1, :]),
            axis=(1, 2),
        )
    else:
        tangential_diffs = np.zeros((i_end,), dtype=np.float32)

    normal_diffs = np.mean(
        np.abs(oriented[1 : i_end + 1, :, :] - oriented[:i_end, :, :]),
        axis=(1, 2),
    )

    line_stds = np.mean(np.std(oriented[:i_end, :, :], axis=1), axis=1)

    border_norm = float(np.mean(normal_diffs[:b_px]))
    interior_norm = float(np.mean(normal_diffs[i_start:i_end]))
    border_tang = float(np.mean(tangential_diffs[:b_px]))
    border_std = float(np.mean(line_stds[:b_px]))
    interior_std = float(np.mean(line_stds[i_start:i_end]))

    eps = 1e-4
    grad_cont_ratio = border_norm / max(interior_norm, eps)
    var_cont_ratio = border_std / max(interior_std, eps)
    norm_to_tang_ratio = border_norm / max(border_tang, eps)

    dup_run = 0
    scan_limit = min(max(b_px * 2, max_clamp_run_px + 2), len(normal_diffs))
    for step_idx in range(scan_limit):
        if (
            normal_diffs[step_idx] <= clamp_diff_tol
            and tangential_diffs[step_idx] >= min_tangent_activity
        ):
            dup_run += 1
        else:
            break

    reasons: List[str] = []
    if dup_run >= max_clamp_run_px:
        reasons.append(
            f"{edge} outer border exhibits {dup_run} consecutive clamped/stretched "
            f"lines (normal_diff <= {clamp_diff_tol:.2f}, max allowed < {max_clamp_run_px})"
        )

    if (
        border_tang >= min_tangent_activity
        and interior_norm >= min_tangent_activity * 0.5
        and grad_cont_ratio < min_grad_continuity
        and norm_to_tang_ratio < min_grad_continuity
    ):
        reasons.append(
            f"{edge} border normal-gradient continuity collapsed "
            f"(border={border_norm:.3f} vs interior={interior_norm:.3f}, "
            f"ratio={grad_cont_ratio:.3f} < {min_grad_continuity:.3f}, "
            f"normal/tangent={norm_to_tang_ratio:.3f})"
        )

    return EdgeBandAudit(
        edge=edge,
        border_band_px=int(b_px),
        interior_band_px=int(i_px),
        duplicate_clamp_run_px=int(dup_run),
        border_normal_grad_mean=round(border_norm, 4),
        interior_normal_grad_mean=round(interior_norm, 4),
        normal_grad_continuity_ratio=round(grad_cont_ratio, 4),
        border_tangential_grad_mean=round(border_tang, 4),
        border_line_std_mean=round(border_std, 4),
        interior_line_std_mean=round(interior_std, 4),
        variance_continuity_ratio=round(var_cont_ratio, 4),
        normal_to_tangent_ratio=round(norm_to_tang_ratio, 4),
        flagged_stripe_artifact=bool(reasons),
        reasons=reasons,
    )


def audit_base_maps(
    base_map_paths: Sequence[Path],
    edge_band: int,
    interior_band: int,
    clamp_diff_tol: float,
    max_clamp_run_px: int,
    min_grad_continuity: float,
    min_tangent_activity: float,
) -> Tuple[List[BaseMapAudit], Optional[Tuple[int, int]], List[str]]:
    """Audit all provided base map variants and check resolution consistency."""
    audits: List[BaseMapAudit] = []
    global_errors: List[str] = []
    reference_size: Optional[Tuple[int, int]] = None
    reference_name: Optional[str] = None

    for path in base_map_paths:
        if not path.is_file():
            global_errors.append(f"Base map file not found: {path}")
            audits.append(
                BaseMapAudit(
                    file=path.name,
                    path=str(path),
                    width=0,
                    height=0,
                    mode="MISSING",
                    edges={},
                    passed=False,
                    failure_reasons=[f"File does not exist: {path}"],
                )
            )
            continue

        with Image.open(path) as img:
            orig_mode = img.mode
            width, height = img.size
            rgb = np.asarray(img.convert("RGB"), dtype=np.float32)

        failure_reasons: List[str] = []
        if reference_size is None:
            reference_size = (width, height)
            reference_name = path.name
        elif (width, height) != reference_size:
            msg = (
                f"Resolution mismatch: {path.name} is {width}x{height}, "
                f"expected {reference_size[0]}x{reference_size[1]} (matching {reference_name})"
            )
            failure_reasons.append(msg)
            global_errors.append(msg)

        if width < 16 or height < 16:
            failure_reasons.append(
                f"Base map {path.name} dimensions ({width}x{height}) are too small to audit (< 16x16)"
            )
            edges_dict: Dict[str, EdgeBandAudit] = {}
        else:
            edges_dict = {}
            for edge_name in ("top", "bottom", "left", "right"):
                ea = audit_single_edge(
                    rgb=rgb,
                    edge=edge_name,
                    edge_band=edge_band,
                    interior_band=interior_band,
                    clamp_diff_tol=clamp_diff_tol,
                    max_clamp_run_px=max_clamp_run_px,
                    min_grad_continuity=min_grad_continuity,
                    min_tangent_activity=min_tangent_activity,
                )
                edges_dict[edge_name] = ea
                if ea.flagged_stripe_artifact:
                    failure_reasons.extend(ea.reasons)

        audits.append(
            BaseMapAudit(
                file=path.name,
                path=str(path),
                width=width,
                height=height,
                mode=orig_mode,
                edges=edges_dict,
                passed=not bool(failure_reasons),
                failure_reasons=failure_reasons,
            )
        )

    return audits, reference_size, global_errors


# ---------------------------------------------------------------------------
# 2. Pure-NumPy + stdlib 8-Connected Component Labeling (RLE + Union-Find)
# ---------------------------------------------------------------------------


def find_connected_components_8(
    mask: np.ndarray,
    min_island_px: int = 0,
    build_flagged_mask: bool = False,
) -> Tuple[List[Tuple[int, Tuple[int, int, int, int]]], Optional[np.ndarray]]:
    """
    Exact 8-connected component analysis on a 2D boolean numpy array `mask`.

    Uses vectorized horizontal Run-Length Encoding (RLE) + Disjoint-Set
    Union-Find in pure Python + NumPy (zero dependency on `scipy` or `cv2`),
    completing in a few milliseconds even on 4K/5K cutouts.

    Returns:
      - List of `(pixel_count, (x, y, w, h))` sorted descending by `pixel_count`.
      - Optional boolean mask containing only flagged secondary islands whose
        pixel area strictly exceeds `min_island_px`.
    """
    if mask.size == 0 or not np.any(mask):
        return [], None

    ys, xs = np.nonzero(mask)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    sub = mask[y0:y1, x0:x1]
    sub_h, sub_w = sub.shape

    padded = np.zeros((sub_h, sub_w + 2), dtype=np.int8)
    padded[:, 1:-1] = sub.view(np.int8)
    diffs = padded[:, 1:] - padded[:, :-1]

    start_rows, start_cols = np.nonzero(diffs == 1)
    _, end_cols_excl = np.nonzero(diffs == -1)

    num_runs = len(start_rows)
    if num_runs == 0:
        return [], None

    end_cols_incl = end_cols_excl - 1

    parent = list(range(num_runs))
    comp_area = (end_cols_incl - start_cols + 1).tolist()
    comp_min_x = (start_cols + x0).tolist()
    comp_max_x = (end_cols_incl + x0).tolist()
    comp_min_y = (start_rows + y0).tolist()
    comp_max_y = (start_rows + y0).tolist()

    def find(i: int) -> int:
        root = i
        while parent[root] != root:
            root = parent[root]
        while parent[i] != root:
            nxt = parent[i]
            parent[i] = root
            i = nxt
        return root

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra == rb:
            return
        if comp_area[ra] < comp_area[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        comp_area[ra] += comp_area[rb]
        if comp_min_x[rb] < comp_min_x[ra]:
            comp_min_x[ra] = comp_min_x[rb]
        if comp_max_x[rb] > comp_max_x[ra]:
            comp_max_x[ra] = comp_max_x[rb]
        if comp_min_y[rb] < comp_min_y[ra]:
            comp_min_y[ra] = comp_min_y[rb]
        if comp_max_y[rb] > comp_max_y[ra]:
            comp_max_y[ra] = comp_max_y[rb]

    row_boundaries = np.flatnonzero(np.diff(start_rows) != 0) + 1
    row_splits = [0] + row_boundaries.tolist() + [num_runs]

    s_rows_list = start_rows.tolist()
    s_cols_list = start_cols.tolist()
    e_cols_list = end_cols_incl.tolist()

    prev_slice: Optional[Tuple[int, int, int]] = None
    for k in range(len(row_splits) - 1):
        i0, i1 = row_splits[k], row_splits[k + 1]
        curr_row_y = s_rows_list[i0]
        if prev_slice is not None and prev_slice[0] == curr_row_y - 1:
            p0, p1 = prev_slice[1], prev_slice[2]
            pi, ci = p0, i0
            while pi < p1 and ci < i1:
                ps, pe = s_cols_list[pi], e_cols_list[pi]
                cs, ce = s_cols_list[ci], e_cols_list[ci]
                if ps <= ce + 1 and cs <= pe + 1:
                    union(pi, ci)
                if pe < ce:
                    pi += 1
                else:
                    ci += 1
        prev_slice = (curr_row_y, i0, i1)

    roots_seen: Dict[int, int] = {}
    components: List[Tuple[int, Tuple[int, int, int, int]]] = []
    for idx in range(num_runs):
        r = find(idx)
        if r not in roots_seen:
            roots_seen[r] = len(components)
            bx = comp_min_x[r]
            by = comp_min_y[r]
            bw = comp_max_x[r] - bx + 1
            bh = comp_max_y[r] - by + 1
            components.append((int(comp_area[r]), (int(bx), int(by), int(bw), int(bh))))

    components.sort(key=lambda item: (-item[0], item[1][1], item[1][0]))

    flagged_mask: Optional[np.ndarray] = None
    if build_flagged_mask and len(components) > 1:
        best_root = max(
            roots_seen.keys(),
            key=lambda rt: (comp_area[rt], -comp_min_y[rt], -comp_min_x[rt]),
        )
        sub_flag = np.zeros_like(sub, dtype=bool)
        has_any = False
        for idx in range(num_runs):
            rt = find(idx)
            if rt != best_root and comp_area[rt] > min_island_px:
                sub_flag[s_rows_list[idx], s_cols_list[idx] : e_cols_list[idx] + 1] = True
                has_any = True
        if has_any:
            full_sec = np.zeros_like(mask, dtype=bool)
            full_sec[y0:y1, x0:x1] = sub_flag
            flagged_mask = full_sec

    return components, flagged_mask


# ---------------------------------------------------------------------------
# 3. Manifest parsing & Cutout / Overlap Matrix auditing
# ---------------------------------------------------------------------------


@dataclass
class CutoutEntrySpec:
    layer_id: str
    path: Path
    offset_x: int = 0
    offset_y: int = 0
    expected_width: Optional[int] = None
    expected_height: Optional[int] = None


def load_cutout_specs(
    cutouts_dir: Optional[Path],
    manifest_path: Optional[Path],
    layer_kind: Optional[str] = None,
    canvas_override: Optional[Tuple[int, int]] = None,
) -> Tuple[List[CutoutEntrySpec], Optional[Tuple[int, int]]]:
    """
    Resolve independent RGBA building cutout files and optional `(x, y)` offsets
    from `--cutouts-dir` and/or `--manifest`.
    """
    manifest_canvas: Optional[Tuple[int, int]] = None
    ordered_specs: List[CutoutEntrySpec] = []
    generic_layers = False

    if manifest_path is not None:
        with manifest_path.open("r", encoding="utf-8") as f:
            raw = json.load(f)

        if isinstance(raw, dict):
            canvas_obj = raw.get("canvas") or raw.get("resolution") or raw.get("size")
            if isinstance(canvas_obj, dict) and "width" in canvas_obj and "height" in canvas_obj:
                manifest_canvas = (int(canvas_obj["width"]), int(canvas_obj["height"]))
            elif isinstance(canvas_obj, (list, tuple)) and len(canvas_obj) == 2:
                manifest_canvas = (int(canvas_obj[0]), int(canvas_obj[1]))
            elif "width" in raw and "height" in raw:
                manifest_canvas = (int(raw["width"]), int(raw["height"]))

            items = (
                raw.get("cutouts")
                or raw.get("buildings")
                or raw.get("layers")
                or raw.get("sprites")
            )
            if items is None:
                non_meta = {
                    k: v
                    for k, v in raw.items()
                    if isinstance(v, dict) and k not in {"canvas", "resolution", "size", "meta"}
                }
                items = [{"id": k, **v} for k, v in non_meta.items()]
            elif isinstance(items, dict):
                items = [{"id": k, **(v if isinstance(v, dict) else {"file": v})} for k, v in items.items()]
        elif isinstance(raw, list):
            items = raw
        else:
            raise ValueError(f"Unsupported manifest JSON top-level type in {manifest_path}")

        entries = [item for item in items if isinstance(item, dict)]
        has_cutout = any("cutoutFile" in item and "bbox4k" in item for item in entries)
        has_mask = any("maskFile" in item and "maskBox" in item for item in entries)
        generic_layers = has_cutout or has_mask
        if layer_kind is not None and not generic_layers:
            raise ValueError("--layer-kind requires cutoutFile/bbox4k or maskFile/maskBox records")
        if generic_layers:
            if len(entries) != len(items):
                raise ValueError("Layer manifest records must all be JSON objects")
            if layer_kind is None:
                if has_cutout and has_mask:
                    raise ValueError("Manifest has cutoutFile/bbox4k and maskFile/maskBox; choose --layer-kind cutout or mask")
                layer_kind = "cutout" if has_cutout else "mask"
            if manifest_canvas is None and canvas_override is None:
                raise ValueError("Layer manifest has no reliable canvas; provide --canvas WIDTHxHEIGHT")
            if manifest_canvas and canvas_override and manifest_canvas != canvas_override:
                raise ValueError(f"--canvas {canvas_override} differs from manifest canvas {manifest_canvas}")

        for item in items:
            if not isinstance(item, dict):
                continue
            expected_width = expected_height = None
            if generic_layers:
                file_key, box_key = (
                    ("cutoutFile", "bbox4k") if layer_kind == "cutout" else ("maskFile", "maskBox")
                )
                if file_key not in item or box_key not in item:
                    raise ValueError(f"Selected --layer-kind {layer_kind} requires {file_key} and {box_key} in every record")
                file_rel = item[file_key]
                box = item[box_key]
                if not isinstance(box, (list, tuple)) or len(box) != 4:
                    raise ValueError(f"{box_key} must be [x, y, width, height]")
                try:
                    numbers = [float(value) for value in box]
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{box_key} must contain integer pixel coordinates") from exc
                if not all(math.isfinite(value) and value.is_integer() for value in numbers):
                    raise ValueError(f"{box_key} must contain finite integer pixel coordinates")
                ox, oy, expected_width, expected_height = map(int, numbers)
                if expected_width <= 0 or expected_height <= 0:
                    raise ValueError(f"{box_key} width and height must be positive")
            else:
                file_rel = (
                    item.get("file")
                    or item.get("src")
                    or item.get("image")
                    or item.get("cutout")
                    or item.get("path")
                    or item.get("id")
                )
            if not file_rel:
                if generic_layers:
                    raise ValueError(f"Selected --layer-kind {layer_kind} has an empty file field")
                continue
            layer_id = str(item.get("id") or item.get("name") or Path(str(file_rel)).stem)
            if not generic_layers:
                if "offset" in item and isinstance(item["offset"], (list, tuple)) and len(item["offset"]) >= 2:
                    ox, oy = int(item["offset"][0]), int(item["offset"][1])
                elif "pos" in item and isinstance(item["pos"], (list, tuple)) and len(item["pos"]) >= 2:
                    ox, oy = int(item["pos"][0]), int(item["pos"][1])
                else:
                    ox = int(item.get("x", item.get("left", 0)))
                    oy = int(item.get("y", item.get("top", 0)))

            file_str = str(file_rel)
            candidates: List[Path] = []
            if cutouts_dir is not None:
                candidates.append(cutouts_dir / file_str)
                candidates.append(cutouts_dir / Path(file_str).name)
            candidates.append(manifest_path.parent / file_str)
            if not Path(file_str).suffix:
                for ext in (".png", ".webp"):
                    if cutouts_dir is not None:
                        candidates.append(cutouts_dir / (file_str + ext))

            chosen = next((c for c in candidates if c.is_file()), candidates[0])
            ordered_specs.append(
                CutoutEntrySpec(
                    layer_id=layer_id,
                    path=chosen,
                    offset_x=ox,
                    offset_y=oy,
                    expected_width=expected_width,
                    expected_height=expected_height,
                )
            )

    if not generic_layers and cutouts_dir is not None and cutouts_dir.is_dir():
        seen_paths = {os.path.abspath(s.path) for s in ordered_specs if s.path.exists()}
        for entry in sorted(cutouts_dir.iterdir(), key=lambda p: p.name):
            if entry.is_file() and entry.suffix.lower() in SUPPORTED_IMAGE_EXTS:
                abs_p = os.path.abspath(entry)
                if abs_p not in seen_paths:
                    ordered_specs.append(
                        CutoutEntrySpec(
                            layer_id=entry.stem,
                            path=entry,
                            offset_x=0,
                            offset_y=0,
                        )
                    )
                    seen_paths.add(abs_p)

    return ordered_specs, manifest_canvas


@dataclass
class _LoadedMaskWindow:
    gx0: int
    gy0: int
    gx1: int
    gy1: int
    mask_crop: np.ndarray


def audit_cutouts_and_overlaps(
    specs: Sequence[CutoutEntrySpec],
    alpha_tol: int,
    min_island_px: int,
    allow_empty_cutouts: bool,
    canvas_hint: Optional[Tuple[int, int]],
    need_visual_buffers: bool,
) -> Tuple[
    List[CutoutAudit],
    List[List[int]],
    List[OverlapPairRecord],
    Tuple[int, int],
    Optional[np.ndarray],
    Optional[np.ndarray],
]:
    """
    Run:
      1. Single 8-connected component check on every cutout sprite.
      2. All-pairs N x N exact pixel-overlap matrix check (`alpha > alpha_tol`).
    """
    n_layers = len(specs)
    cutout_audits: List[CutoutAudit] = []
    windows: List[Optional[_LoadedMaskWindow]] = []
    secondary_windows: List[Optional[_LoadedMaskWindow]] = []

    max_x = canvas_hint[0] if canvas_hint else 0
    max_y = canvas_hint[1] if canvas_hint else 0

    for idx, spec in enumerate(specs):
        if not spec.path.is_file():
            cutout_audits.append(
                CutoutAudit(
                    layer_index=idx,
                    layer_id=spec.layer_id,
                    file=spec.path.name,
                    path=str(spec.path),
                    width=0,
                    height=0,
                    offset_x=spec.offset_x,
                    offset_y=spec.offset_y,
                    opaque_pixel_count=0,
                    active_bbox_global=None,
                    total_components=0,
                    primary_component=None,
                    sub_threshold_islands=[],
                    flagged_islands=[],
                    passed=False,
                    failure_reasons=[f"Cutout file missing: {spec.path}"],
                )
            )
            windows.append(None)
            secondary_windows.append(None)
            continue

        with Image.open(spec.path) as img:
            has_alpha = "A" in img.getbands() or "transparency" in img.info
            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8)

        h, w, _ = rgba.shape
        max_x = max(max_x, spec.offset_x + w)
        max_y = max(max_y, spec.offset_y + h)

        alpha = rgba[:, :, 3]
        active_mask = alpha > alpha_tol
        opaque_px = int(np.count_nonzero(active_mask))

        failure_reasons: List[str] = []
        if not has_alpha:
            failure_reasons.append("Cutout has no alpha channel or palette transparency")
        if spec.expected_width is not None and (w, h) != (spec.expected_width, spec.expected_height):
            failure_reasons.append(
                f"Image dimensions {w}x{h} differ from manifest box "
                f"{spec.expected_width}x{spec.expected_height}"
            )
        if opaque_px == 0:
            if not allow_empty_cutouts:
                failure_reasons.append(
                    f"Cutout has 0 pixels with alpha > {alpha_tol} (completely transparent)"
                )
            cutout_audits.append(
                CutoutAudit(
                    layer_index=idx,
                    layer_id=spec.layer_id,
                    file=spec.path.name,
                    path=str(spec.path),
                    width=w,
                    height=h,
                    offset_x=spec.offset_x,
                    offset_y=spec.offset_y,
                    opaque_pixel_count=0,
                    active_bbox_global=None,
                    total_components=0,
                    primary_component=None,
                    sub_threshold_islands=[],
                    flagged_islands=[],
                    passed=not bool(failure_reasons),
                    failure_reasons=failure_reasons,
                )
            )
            windows.append(None)
            secondary_windows.append(None)
            continue

        comps_raw, sec_mask = find_connected_components_8(
            active_mask,
            min_island_px=min_island_px,
            build_flagged_mask=need_visual_buffers,
        )

        comp_infos: List[ComponentInfo] = []
        for cid, (area, (lx, ly, lw, lh)) in enumerate(comps_raw):
            comp_infos.append(
                ComponentInfo(
                    component_id=cid,
                    pixel_count=area,
                    bbox_local=(lx, ly, lw, lh),
                    bbox_global=(lx + spec.offset_x, ly + spec.offset_y, lw, lh),
                )
            )

        primary = comp_infos[0] if comp_infos else None
        secondary = comp_infos[1:] if len(comp_infos) > 1 else []
        flagged = [c for c in secondary if c.pixel_count > min_island_px]
        sub_thresh = [c for c in secondary if c.pixel_count <= min_island_px]

        if flagged:
            worst = flagged[0]
            failure_reasons.append(
                f"Detected {len(flagged)} stray floating island(s) above --min-island-px={min_island_px} "
                f"(largest stray island: {worst.pixel_count} px at global bbox {worst.bbox_global})"
            )

        ys, xs = np.nonzero(active_mask)
        ly0, ly1 = int(ys.min()), int(ys.max()) + 1
        lx0, lx1 = int(xs.min()), int(xs.max()) + 1
        gx0, gy0 = lx0 + spec.offset_x, ly0 + spec.offset_y
        gx1, gy1 = lx1 + spec.offset_x, ly1 + spec.offset_y

        windows.append(
            _LoadedMaskWindow(
                gx0=gx0,
                gy0=gy0,
                gx1=gx1,
                gy1=gy1,
                mask_crop=np.ascontiguousarray(active_mask[ly0:ly1, lx0:lx1]),
            )
        )

        if need_visual_buffers and sec_mask is not None:
            sys_y, sys_x = np.nonzero(sec_mask)
            if sys_y.size > 0:
                sy0, sy1 = int(sys_y.min()), int(sys_y.max()) + 1
                sx0, sx1 = int(sys_x.min()), int(sys_x.max()) + 1
                secondary_windows.append(
                    _LoadedMaskWindow(
                        gx0=sx0 + spec.offset_x,
                        gy0=sy0 + spec.offset_y,
                        gx1=sx1 + spec.offset_x,
                        gy1=sy1 + spec.offset_y,
                        mask_crop=np.ascontiguousarray(sec_mask[sy0:sy1, sx0:sx1]),
                    )
                )
            else:
                secondary_windows.append(None)
        else:
            secondary_windows.append(None)

        cutout_audits.append(
            CutoutAudit(
                layer_index=idx,
                layer_id=spec.layer_id,
                file=spec.path.name,
                path=str(spec.path),
                width=w,
                height=h,
                offset_x=spec.offset_x,
                offset_y=spec.offset_y,
                opaque_pixel_count=opaque_px,
                active_bbox_global=(gx0, gy0, gx1 - gx0, gy1 - gy0),
                total_components=len(comp_infos),
                primary_component=primary,
                sub_threshold_islands=sub_thresh,
                flagged_islands=flagged,
                passed=not bool(failure_reasons),
                failure_reasons=failure_reasons,
            )
        )

    canvas_w = max(1, canvas_hint[0] if canvas_hint else max_x)
    canvas_h = max(1, canvas_hint[1] if canvas_hint else max_y)

    overlap_matrix: List[List[int]] = [[0] * n_layers for _ in range(n_layers)]
    overlapping_pairs: List[OverlapPairRecord] = []

    for i in range(n_layers):
        wi = windows[i]
        if wi is None:
            continue
        for j in range(i + 1, n_layers):
            wj = windows[j]
            if wj is None:
                continue
            ix0 = max(wi.gx0, wj.gx0)
            iy0 = max(wi.gy0, wj.gy0)
            ix1 = min(wi.gx1, wj.gx1)
            iy1 = min(wi.gy1, wj.gy1)
            if ix0 >= ix1 or iy0 >= iy1:
                continue

            sub_i = wi.mask_crop[iy0 - wi.gy0 : iy1 - wi.gy0, ix0 - wi.gx0 : ix1 - wi.gx0]
            sub_j = wj.mask_crop[iy0 - wj.gy0 : iy1 - wj.gy0, ix0 - wj.gx0 : ix1 - wj.gx0]
            ov_mask = sub_i & sub_j
            ov_count = int(np.count_nonzero(ov_mask))
            if ov_count > 0:
                overlap_matrix[i][j] = ov_count
                overlap_matrix[j][i] = ov_count
                oys, oxs = np.nonzero(ov_mask)
                ox0 = ix0 + int(oxs.min())
                oy0 = iy0 + int(oys.min())
                ox1_incl = ix0 + int(oxs.max())
                oy1_incl = iy0 + int(oys.max())
                bbox_glob = (ox0, oy0, ox1_incl - ox0 + 1, oy1_incl - oy0 + 1)
                rec = OverlapPairRecord(
                    index_a=i,
                    index_b=j,
                    id_a=specs[i].layer_id,
                    id_b=specs[j].layer_id,
                    overlap_pixels=ov_count,
                    bbox_global=bbox_glob,
                    bounds_min_max=(ox0, oy0, ox1_incl, oy1_incl),
                )
                overlapping_pairs.append(rec)

                msg_i = (
                    f"Overlaps with '{specs[j].layer_id}' (#{j}) by {ov_count} px "
                    f"at global bbox {bbox_glob}"
                )
                msg_j = (
                    f"Overlaps with '{specs[i].layer_id}' (#{i}) by {ov_count} px "
                    f"at global bbox {bbox_glob}"
                )
                cutout_audits[i].failure_reasons.append(msg_i)
                cutout_audits[i].passed = False
                cutout_audits[j].failure_reasons.append(msg_j)
                cutout_audits[j].passed = False

    occupancy_map: Optional[np.ndarray] = None
    island_map: Optional[np.ndarray] = None
    if need_visual_buffers:
        occupancy_map = np.zeros((canvas_h, canvas_w), dtype=np.uint16)
        island_map = np.zeros((canvas_h, canvas_w), dtype=bool)
        for wi in windows:
            if wi is None:
                continue
            cx0 = max(0, wi.gx0)
            cy0 = max(0, wi.gy0)
            cx1 = min(canvas_w, wi.gx1)
            cy1 = min(canvas_h, wi.gy1)
            if cx0 < cx1 and cy0 < cy1:
                crop = wi.mask_crop[cy0 - wi.gy0 : cy1 - wi.gy0, cx0 - wi.gx0 : cx1 - wi.gx0]
                occupancy_map[cy0:cy1, cx0:cx1] += crop.astype(np.uint16)

        for sw in secondary_windows:
            if sw is None:
                continue
            cx0 = max(0, sw.gx0)
            cy0 = max(0, sw.gy0)
            cx1 = min(canvas_w, sw.gx1)
            cy1 = min(canvas_h, sw.gy1)
            if cx0 < cx1 and cy0 < cy1:
                crop = sw.mask_crop[cy0 - sw.gy0 : cy1 - sw.gy0, cx0 - sw.gx0 : cx1 - sw.gx0]
                island_map[cy0:cy1, cx0:cx1] |= crop

    return (
        cutout_audits,
        overlap_matrix,
        overlapping_pairs,
        (canvas_w, canvas_h),
        occupancy_map,
        island_map,
    )


# ---------------------------------------------------------------------------
# 4. Visual QA Heatmap / Highlight PNG Renderer
# ---------------------------------------------------------------------------


def render_qa_heatmap(
    out_path: Path,
    canvas_size: Tuple[int, int],
    base_map_paths: Sequence[Path],
    occupancy_map: np.ndarray,
    island_map: np.ndarray,
    cutout_audits: Sequence[CutoutAudit],
    overlapping_pairs: Sequence[OverlapPairRecord],
) -> None:
    """
    Render a diagnostic QA overlay PNG:
      - Darkened/desaturated first valid base map (or dark slate) background
      - Emerald tint (`occupancy == 1`) for clean single-owner building pixels
      - High-visibility orange/amber highlight + bounding box for stray islands
      - Vivid red/magenta highlight + bounding box for multi-building overlaps (`occupancy >= 2`)
    """
    canvas_w, canvas_h = canvas_size
    bg = np.full((canvas_h, canvas_w, 3), 24, dtype=np.float32)

    for bp in base_map_paths:
        if bp.is_file():
            with Image.open(bp) as bimg:
                resized = bimg.convert("RGB")
                if resized.size != (canvas_w, canvas_h):
                    resized = resized.resize((canvas_w, canvas_h), Image.Resampling.BILINEAR)
                arr = np.asarray(resized, dtype=np.float32)
                luma = (
                    0.299 * arr[:, :, 0]
                    + 0.587 * arr[:, :, 1]
                    + 0.114 * arr[:, :, 2]
                )[:, :, None]
                bg = 0.28 * arr + 0.18 * luma
            break

    out_rgb = bg.copy()

    clean_mask = (occupancy_map == 1) & (~island_map)
    if np.any(clean_mask):
        out_rgb[clean_mask, 0] = out_rgb[clean_mask, 0] * 0.55 + 20.0
        out_rgb[clean_mask, 1] = out_rgb[clean_mask, 1] * 0.55 + 185.0 * 0.45
        out_rgb[clean_mask, 2] = out_rgb[clean_mask, 2] * 0.55 + 140.0 * 0.45

    if np.any(island_map):
        out_rgb[island_map, 0] = 255.0
        out_rgb[island_map, 1] = 165.0
        out_rgb[island_map, 2] = 0.0

    ov2 = occupancy_map == 2
    if np.any(ov2):
        out_rgb[ov2, 0] = 255.0
        out_rgb[ov2, 1] = 32.0
        out_rgb[ov2, 2] = 64.0

    ov3 = occupancy_map >= 3
    if np.any(ov3):
        out_rgb[ov3, 0] = 255.0
        out_rgb[ov3, 1] = 0.0
        out_rgb[ov3, 2] = 255.0

    pil_out = Image.fromarray(np.clip(out_rgb, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(pil_out)

    for ca in cutout_audits:
        for isl in ca.flagged_islands:
            ix, iy, iw, ih = isl.bbox_global
            pad = 3
            draw.rectangle(
                [ix - pad, iy - pad, ix + iw - 1 + pad, iy + ih - 1 + pad],
                outline=(255, 190, 30),
                width=2,
            )

    for ov in overlapping_pairs:
        ox, oy, ow, oh = ov.bbox_global
        pad = 4
        draw.rectangle(
            [ox - pad, oy - pad, ox + ow - 1 + pad, oy + oh - 1 + pad],
            outline=(255, 240, 60),
            width=2,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pil_out.save(out_path, format="PNG")


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def parse_canvas_spec(value: str) -> Tuple[int, int]:
    parts = value.lower().split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("--canvas must be WIDTHxHEIGHT")
    try:
        width, height = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--canvas must be WIDTHxHEIGHT") from exc
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("--canvas width and height must be positive")
    return width, height


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audit_map_cutouts.py",
        description=(
            "Hard-Assertion QA Auditor for TavernWeave (TW) 2.5D Outdoor Map Base "
            "Images & Independent RGBA Building Cutout Layers."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--base-maps",
        nargs="*",
        default=[],
        metavar="IMG",
        help="Base map variant image paths (e.g. day.png dusk.png night.png empty.png).",
    )
    parser.add_argument(
        "--cutouts-dir",
        type=str,
        default=None,
        help="Directory containing independent RGBA building cutout .png/.webp sprites.",
    )
    parser.add_argument(
        "--manifest",
        type=str,
        default=None,
        help="Optional manifest JSON specifying cutout filenames, IDs, and (x, y) placement offsets.",
    )
    parser.add_argument(
        "--layer-kind",
        choices=["cutout", "mask"],
        default=None,
        help="Select cutoutFile+bbox4k or maskFile+maskBox when a manifest contains both layer forms.",
    )
    parser.add_argument(
        "--canvas",
        type=parse_canvas_spec,
        default=None,
        metavar="WIDTHxHEIGHT",
        help="Explicit canvas dimensions required when a layer manifest has no canvas metadata.",
    )
    parser.add_argument(
        "--alpha-tol",
        type=int,
        default=0,
        help="Alpha threshold (0..254); pixels with alpha > --alpha-tol are treated as active solid cutout pixels.",
    )
    parser.add_argument(
        "--min-island-px",
        type=int,
        default=0,
        help=(
            "Maximum tolerated pixel count for secondary disconnected islands; "
            "any stray floating island with area > --min-island-px fails the single-component assertion."
        ),
    )
    parser.add_argument(
        "--allow-empty-cutouts",
        action="store_true",
        help="Do not fail when a cutout sprite has 0 active pixels above --alpha-tol.",
    )
    parser.add_argument(
        "--edge-band",
        type=int,
        default=12,
        help="Outer border band thickness (in pixels) inspected for 4-edge pixel-stretch stripes.",
    )
    parser.add_argument(
        "--interior-band",
        type=int,
        default=48,
        help="Adjacent interior reference band thickness (in pixels) for gradient/variance continuity.",
    )
    parser.add_argument(
        "--clamp-diff-tol",
        type=float,
        default=1.25,
        help="Max per-channel step difference (0..255 scale) treated as a repeated/clamped edge pixel line.",
    )
    parser.add_argument(
        "--max-clamp-run-px",
        type=int,
        default=3,
        help="Fail base-map edge check if >= this many consecutive outer pixel lines are clamped/repeated.",
    )
    parser.add_argument(
        "--min-grad-continuity",
        type=float,
        default=0.15,
        help="Minimum allowed border-to-interior normal-gradient continuity ratio on textured edges.",
    )
    parser.add_argument(
        "--min-tangent-activity",
        type=float,
        default=2.0,
        help="Minimum tangential mean gradient (0..255) distinguishing textured edges from solid fills.",
    )
    parser.add_argument(
        "--report-out",
        type=str,
        default="qa_cutout_audit_report.json",
        help="Output path for the structured JSON QA audit report.",
    )
    parser.add_argument(
        "--heatmap-out",
        type=str,
        default=None,
        help="Optional output PNG path highlighting pixel overlaps and stray floating islands.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress human-readable console summary (still writes --report-out and sets exit code).",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if not args.base_maps and not args.cutouts_dir and not args.manifest:
        parser.error("Provide at least one of --base-maps, --cutouts-dir, or --manifest.")

    if not (0 <= args.alpha_tol <= 254):
        parser.error("--alpha-tol must be between 0 and 254.")
    if args.min_island_px < 0:
        parser.error("--min-island-px must be >= 0.")

    t0 = time.perf_counter()

    base_map_paths = [Path(p) for p in args.base_maps]
    cutouts_dir = Path(args.cutouts_dir) if args.cutouts_dir else None
    manifest_path = Path(args.manifest) if args.manifest else None

    if cutouts_dir is not None and not cutouts_dir.is_dir():
        print(f"[ERROR] --cutouts-dir does not exist or is not a directory: {cutouts_dir}", file=sys.stderr)
        return 2
    if manifest_path is not None and not manifest_path.is_file():
        print(f"[ERROR] --manifest file does not exist: {manifest_path}", file=sys.stderr)
        return 2

    base_audits, base_canvas_size, base_global_errors = audit_base_maps(
        base_map_paths=base_map_paths,
        edge_band=args.edge_band,
        interior_band=args.interior_band,
        clamp_diff_tol=args.clamp_diff_tol,
        max_clamp_run_px=args.max_clamp_run_px,
        min_grad_continuity=args.min_grad_continuity,
        min_tangent_activity=args.min_tangent_activity,
    )

    try:
        cutout_specs, manifest_canvas = load_cutout_specs(
            cutouts_dir, manifest_path, layer_kind=args.layer_kind, canvas_override=args.canvas
        )
    except (TypeError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    canvas_hint = base_canvas_size or args.canvas or manifest_canvas
    if manifest_canvas and base_canvas_size and manifest_canvas != base_canvas_size:
        base_global_errors.append(
            f"Manifest canvas {manifest_canvas} differs from base map {base_canvas_size}"
        )
    if manifest_canvas and args.canvas and manifest_canvas != args.canvas:
        base_global_errors.append(
            f"--canvas {args.canvas} differs from manifest canvas {manifest_canvas}"
        )
    if args.canvas and base_canvas_size and args.canvas != base_canvas_size:
        base_global_errors.append(
            f"--canvas {args.canvas} differs from base map {base_canvas_size}"
        )
    if (cutouts_dir or manifest_path) and not cutout_specs:
        base_global_errors.append("No cutout images were found to audit")
    if canvas_hint and (canvas_hint[0] <= 0 or canvas_hint[1] <= 0):
        base_global_errors.append(f"Invalid canvas dimensions: {canvas_hint}")
        canvas_hint = None

    need_heatmap = args.heatmap_out is not None
    (
        cutout_audits,
        overlap_matrix,
        overlapping_pairs,
        resolved_canvas,
        occupancy_map,
        island_map,
    ) = audit_cutouts_and_overlaps(
        specs=cutout_specs,
        alpha_tol=args.alpha_tol,
        min_island_px=args.min_island_px,
        allow_empty_cutouts=args.allow_empty_cutouts,
        canvas_hint=canvas_hint,
        need_visual_buffers=need_heatmap,
    )
    for cutout in cutout_audits:
        bbox = cutout.active_bbox_global
        if bbox is None:
            continue
        x, y, w, h = bbox
        if x < 0 or y < 0 or (canvas_hint and (x + w > canvas_hint[0] or y + h > canvas_hint[1])):
            cutout.failure_reasons.append(
                f"Active pixels outside canvas {canvas_hint or resolved_canvas}: {bbox}"
            )
            cutout.passed = False

    if need_heatmap and occupancy_map is not None and island_map is not None:
        render_qa_heatmap(
            out_path=Path(args.heatmap_out),
            canvas_size=resolved_canvas,
            base_map_paths=base_map_paths,
            occupancy_map=occupancy_map,
            island_map=island_map,
            cutout_audits=cutout_audits,
            overlapping_pairs=overlapping_pairs,
        )

    base_maps_passed = all(b.passed for b in base_audits) and not base_global_errors
    cutouts_components_passed = all(
        not c.flagged_islands and (c.opaque_pixel_count > 0 or args.allow_empty_cutouts)
        for c in cutout_audits
    )
    zero_overlap_passed = len(overlapping_pairs) == 0
    overall_passed = bool(base_maps_passed and all(c.passed for c in cutout_audits) and zero_overlap_passed)

    total_overlap_px = sum(p.overlap_pixels for p in overlapping_pairs)
    total_flagged_islands = sum(len(c.flagged_islands) for c in cutout_audits)
    elapsed_s = round(time.perf_counter() - t0, 4)

    report: Dict[str, Any] = {
        "schema": "tw.qa.cutout_audit.v1",
        "passed": overall_passed,
        "elapsed_seconds": elapsed_s,
        "parameters": {
            "alpha_tol": args.alpha_tol,
            "layer_kind": args.layer_kind,
            "canvas_override": list(args.canvas) if args.canvas else None,
            "min_island_px": args.min_island_px,
            "allow_empty_cutouts": args.allow_empty_cutouts,
            "edge_band": args.edge_band,
            "interior_band": args.interior_band,
            "clamp_diff_tol": args.clamp_diff_tol,
            "max_clamp_run_px": args.max_clamp_run_px,
            "min_grad_continuity": args.min_grad_continuity,
            "min_tangent_activity": args.min_tangent_activity,
            "backends": {
                "scipy_available": _scipy_ndimage is not None,
                "cv2_available": _cv2 is not None,
                "connected_components_solver": "pure_numpy_rle_union_find_8conn",
            },
        },
        "summary": {
            "canvas_width": resolved_canvas[0],
            "canvas_height": resolved_canvas[1],
            "base_maps_checked": len(base_audits),
            "base_maps_passed": base_maps_passed,
            "cutouts_checked": len(cutout_audits),
            "cutouts_single_component_passed": cutouts_components_passed,
            "flagged_stray_islands_total": total_flagged_islands,
            "pairwise_combinations_checked": (len(cutout_audits) * (len(cutout_audits) - 1)) // 2,
            "overlapping_pairs_count": len(overlapping_pairs),
            "overlapping_pixels_total": total_overlap_px,
            "zero_overlap_assertion_passed": zero_overlap_passed,
            "heatmap_output": str(args.heatmap_out) if args.heatmap_out else None,
        },
        "base_map_audits": [asdict(b) for b in base_audits],
        "cutout_audits": [asdict(c) for c in cutout_audits],
        "overlap_matrix": {
            "layer_ids": [c.layer_id for c in cutout_audits],
            "matrix_px": overlap_matrix,
            "overlapping_pairs": [asdict(p) for p in overlapping_pairs],
        },
    }

    if args.report_out:
        report_path = Path(args.report_out)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with report_path.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    if not args.quiet:
        status_str = "PASS" if overall_passed else "FAIL"
        print(
            f"[TW-AUDIT:{status_str}] base_maps={len(base_audits)} "
            f"cutouts={len(cutout_audits)} stray_islands={total_flagged_islands} "
            f"overlap_pairs={len(overlapping_pairs)} overlap_px={total_overlap_px} "
            f"({elapsed_s:.3f}s)"
        )
        for b in base_audits:
            if not b.passed:
                for r in b.failure_reasons:
                    print(f"  [BASE-FAIL] {b.file}: {r}")
        for c in cutout_audits:
            for isl in c.flagged_islands:
                print(
                    f"  [ISLAND-FAIL] {c.layer_id} ({c.file}): stray island "
                    f"{isl.pixel_count} px at global bbox {isl.bbox_global}"
                )
            if not c.flagged_islands and not c.passed:
                for r in c.failure_reasons:
                    if not r.startswith("Overlaps with"):
                        print(f"  [CUTOUT-FAIL] {c.layer_id} ({c.file}): {r}")
        for ov in overlapping_pairs:
            print(
                f"  [OVERLAP-FAIL] ({ov.id_a}, {ov.id_b}): "
                f"{ov.overlap_pixels} px at global bbox {ov.bbox_global}"
            )
        if args.report_out:
            print(f"  Report written to: {args.report_out}")
        if args.heatmap_out:
            print(f"  Heatmap written to: {args.heatmap_out}")

    return 0 if overall_passed else 1


if __name__ == "__main__":
    sys.exit(main())

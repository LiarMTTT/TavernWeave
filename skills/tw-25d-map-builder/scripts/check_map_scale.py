#!/usr/bin/env python3
"""Audit manually measured ground-plane scale across a top-down map.

Only roof footprints and horizontal ground references are meaningful here.
Facade height and unrectified diagonal bounding boxes are not ground distances.
This tool checks supplied measurements; it never invents visual anchors.
"""

import argparse
import json
import math
from pathlib import Path
import statistics
import sys


BANDS = ("top", "middle", "bottom")
AXES = (("east", "width"), ("south", "depth"))


def _positive(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be a finite positive number")
    return float(value)


def _pair(value, label):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{label} must be [width, height]")
    return [_positive(item, label) for item in value]


def _band(y, height):
    return BANDS[min(2, int(3 * y / height))]


def _axis(px, meters, target):
    actual = px / meters
    expected_px = target * meters
    ratio = actual / target
    return {"pixels": px, "meters": meters, "pixelsPerMeter": actual,
            "expectedPixels": expected_px, "ratioToPlan": ratio, "deviation": ratio - 1}


def audit(survey):
    """Return a full report. A failed audit is data, not a thrown exception."""
    if not isinstance(survey, dict):
        raise ValueError("survey must be a JSON object")
    canvas = _pair(survey.get("canvas"), "canvas")
    if any(not value.is_integer() for value in canvas):
        raise ValueError("canvas must use whole pixels")
    world = _pair(survey.get("worldMeters"), "worldMeters")
    tolerance = survey.get("tolerance", 0.1)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or not 0 <= tolerance < 1:
        raise ValueError("tolerance must be a finite number from 0 up to but excluding 1")
    samples = survey.get("samples")
    if not isinstance(samples, list):
        raise ValueError("samples must be an array of manual ground-plane measurements")
    targets = {"east": canvas[0] / world[0], "south": canvas[1] / world[1]}
    axis_ratio = targets["east"] / targets["south"]
    # Camera looking down from horizontal, aligned to the north/south axis.
    # A constant depth compression is legitimate under parallel projection.
    elevation = _positive(survey.get("elevationDegrees", 90), "elevationDegrees")
    if elevation > 90:
        raise ValueError("elevationDegrees must be at most 90")
    normalized_ratio = axis_ratio * math.sin(math.radians(elevation))
    report = {"schemaVersion": 1, "passed": False,
              "canvas": [int(value) for value in canvas], "worldMeters": world,
              "tolerance": tolerance,
              "groundPixelsPerMeter": {**targets, "eastOverSouth": axis_ratio,
                                       "elevationDegrees": elevation, "axisDeviation": normalized_ratio - 1},
              "samples": [], "bands": {}, "nearFarDrift": {}, "issues": [],
              "evidence": "Manual ground-plane measurements supplied by the operator; not verified from pixels by this tool."}
    issues = report["issues"]
    if abs(normalized_ratio - 1) > tolerance:
        issues.append("Canvas and worldMeters imply unequal east/south ground pixels per meter after projection correction")
    seen = set()
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"samples[{index}] must be an object")
        identifier = sample.get("id")
        if not isinstance(identifier, str) or not identifier.strip() or identifier in seen:
            raise ValueError(f"samples[{index}].id must be unique nonempty text")
        seen.add(identifier)
        y = sample.get("y")
        if isinstance(y, bool) or not isinstance(y, (int, float)) or not math.isfinite(y) or not 0 <= y < canvas[1]:
            raise ValueError(f"{identifier}.y must be an absolute pixel from 0 to canvas height - 1")
        note = sample.get("note")
        if note is not None and not isinstance(note, str):
            raise ValueError(f"{identifier}.note must be text when supplied")
        row = {"id": identifier, "y": y, "band": _band(y, canvas[1]), "manualNote": note,
               "east": None,
               "south": None, "footprint": None, "axisRatioToPlan": None, "passed": True}
        for axis, stem in AXES:
            px_key, meters_key = stem + "Px", stem + "Meters"
            if (px_key in sample) != (meters_key in sample):
                raise ValueError(f"{identifier}: {px_key} and {meters_key} must be supplied together")
            if px_key in sample:
                px = _positive(sample[px_key], identifier + "." + px_key)
                meters = _positive(sample[meters_key], identifier + "." + meters_key)
                row[axis] = _axis(px, meters, targets[axis])
                if abs(row[axis]["deviation"]) > tolerance:
                    issues.append(f"{identifier}: {axis} ground length differs from plan")
                    row["passed"] = False
        if row["east"] is None and row["south"] is None:
            raise ValueError(f"{identifier}: supply at least one complete ground-plane axis")
        if row["east"] is not None and row["south"] is not None:
            east, south = row["east"], row["south"]
            area_ratio = east["ratioToPlan"] * south["ratioToPlan"]
            row["footprint"] = {"measuredPixels2": east["pixels"] * south["pixels"],
                                "plannedMeters2": east["meters"] * south["meters"],
                                "expectedPixels2": east["expectedPixels"] * south["expectedPixels"],
                                "ratioToPlan": area_ratio, "deviation": area_ratio - 1}
            row["axisRatioToPlan"] = east["ratioToPlan"] / south["ratioToPlan"]
            if abs(area_ratio - 1) > tolerance:
                issues.append(f"{identifier}: projected ground area differs from plan")
                row["passed"] = False
            if abs(row["axisRatioToPlan"] - 1) > tolerance:
                issues.append(f"{identifier}: east/south length ratio differs from plan")
                row["passed"] = False
        report["samples"].append(row)
    for band in BANDS:
        group = [row for row in report["samples"] if row["band"] == band]
        entry = {"sampleIds": [row["id"] for row in group],
                 "footprintCount": sum(row["footprint"] is not None for row in group)}
        for axis, _ in AXES:
            measured = [row[axis] for row in group if row[axis] is not None]
            entry[axis] = {"count": len(measured),
                           "medianPixelsPerMeter": statistics.median(item["pixelsPerMeter"] for item in measured) if measured else None,
                           "medianRatioToPlan": statistics.median(item["ratioToPlan"] for item in measured) if measured else None}
            if not measured:
                issues.append(f"{band}: no {axis} ground length measurement")
        if entry["footprintCount"] == 0:
            issues.append(f"{band}: no two-axis roof footprint or other ground area anchor")
        report["bands"][band] = entry
    for axis, _ in AXES:
        far = report["bands"]["top"][axis]["medianPixelsPerMeter"]
        near = report["bands"]["bottom"][axis]["medianPixelsPerMeter"]
        drift = None if far is None or near is None else near / far - 1
        report["nearFarDrift"][axis] = {"bottomOverTopDeviation": drift}
        if drift is not None and abs(drift) > tolerance:
            issues.append(f"{axis}: near/far ground scale drift exceeds tolerance")
    report["passed"] = not issues
    return report


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", required=True, type=Path, help="manual JSON survey")
    cli.add_argument("--report", required=True, type=Path, help="new JSON report path")
    args = cli.parse_args(argv)
    if args.report.exists() or args.report.is_symlink():
        print("report already exists; choose a new file", file=sys.stderr)
        return 2
    try:
        survey = json.loads(args.input.read_text(encoding="utf-8"))
        report = audit(survey)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
    except (OSError, ValueError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(f"{'PASS' if report['passed'] else 'FAIL'}: {len(report['samples'])} manual samples, {len(report['issues'])} issues")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

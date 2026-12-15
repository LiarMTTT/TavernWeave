#!/usr/bin/env python3
"""Prepare source art before registering a time series. No installer or model.

Pass a trusted local hehee9/gpt-image-restore CLI explicitly for GPT originals.
All other origins are copied verbatim and never execute the external program.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _compare(original, restored):
    from PIL import Image, ImageChops, ImageStat
    with Image.open(original) as src, Image.open(restored) as dst:
        if src.size != dst.size or dst.format != "PNG":
            raise ValueError("Reject result with changed dimensions or format")
        if getattr(src, "n_frames", 1) != 1 or getattr(dst, "n_frames", 1) != 1:
            raise ValueError("Use still images only")
        a, b = src.convert("RGBA"), dst.convert("RGBA")
        if a.getchannel("A").tobytes() != b.getchannel("A").tobytes():
            raise ValueError("Reject changed alpha")
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        return {"size": list(src.size), "meanAbsRgb": ImageStat.Stat(diff).mean,
                "maxAbsRgb": [hi for lo, hi in diff.getextrema()]}


def prepare(inputs, source, out, script=None, preset="safe"):
    if source not in {"gpt", "gemini", "original"} or preset not in {"safe", "balanced"}:
        raise ValueError("Declare a supported origin and preset")
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new output directory")
    if not inputs or len({p.stem.casefold() for p in inputs}) != len(inputs):
        raise ValueError("Use distinct input stems")
    for p in inputs:
        if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Expected original PNG, JPEG or WebP files")
    use_tool = source == "gpt"
    if use_tool:
        if not script or not script.is_file() or script.name != "restore_gpt_image.py":
            raise ValueError("For GPT supply --script pointing to a trusted local restore_gpt_image.py")
        try:
            from PIL import Image  # noqa: F401
        except ImportError as exc:
            raise ValueError("Local Pillow is required for result verification") from exc
    receipt = {"source": source, "mode": preset if use_tool else "byte-copy",
               "externalCli": "hehee9/gpt-image-restore" if use_tool else None,
               "entrySha256": digest(script) if use_tool else None, "images": []}
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)
        stage = folder/"output"
        stage.mkdir()
        for i, p in enumerate(inputs):
            row = {"input": p.name, "inputSha256": digest(p)}
            dest = stage/(p.stem+".png" if use_tool else p.name)
            if use_tool:
                job = folder/str(i)
                job.mkdir()
                # Work on an isolated copy. No path from a map manifest is executed.
                sample = job/("sample"+p.suffix.lower())
                shutil.copyfile(p, sample)
                env = dict(os.environ, GPTIMG_RESTORE_PURE_PYTHON="1", PYTHONDONTWRITEBYTECODE="1")
                subprocess.run([sys.executable, "-B", "-X", "utf8", str(script.resolve()), str(sample.resolve()),
                                "--outdir", str(job.resolve()), "--device", "cpu", "--preset", preset,
                                "--format", "png"], check=True, env=env, cwd=job, timeout=600)
                generated = job/"sample_restored.png"
                if not generated.is_file() or generated.is_symlink():
                    raise ValueError("No regular PNG output from restoration")
                row.update(_compare(p, generated))
                shutil.copyfile(generated, dest)
            else:
                shutil.copyfile(p, dest)
            row.update(output=dest.name, outputSha256=digest(dest))
            if not use_tool and row["outputSha256"] != row["inputSha256"]:
                raise ValueError("Pass-through changed file contents")
            receipt["images"].append(row)
        (stage/"provenance.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        if out.exists() or out.is_symlink():
            raise ValueError("Destination appeared while preparing images")
        stage.rename(out)
    return receipt


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", required=True, choices=["gpt", "gemini", "original"])
    cli.add_argument("--input", required=True, nargs="+", type=Path)
    cli.add_argument("--script", type=Path, help="Explicit trusted path, never downloaded by this command")
    cli.add_argument("--preset", choices=["safe", "balanced"], default="safe")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        report = prepare(args.input, args.source, args.out, args.script, args.preset)
        print(f"{len(report['images'])} files, {report['mode']}. Inspect textures and tiny light sources.")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))

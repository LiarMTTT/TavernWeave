#!/usr/bin/env python3
"""Describe the map image handoff. No discovery, credentials, network or image calls."""
import argparse
import json

DEFAULT_MODEL = "gemini-nano-banana-3"


def plan(available=(), *, gpt_trial=False):
    model = "gpt-image" if gpt_trial else DEFAULT_MODEL
    return {
        "requested": model,
        "status": "check-permission" if model in available else "handoff-originals-masks-prompts",
        "automaticFallback": False,
        "generated": False,
        "source": "gpt" if gpt_trial else "gemini",
        "denoise": "safe-on-copy" if gpt_trial else "skip",
        "stages": ["master", "day-dusk-night-moon", "clock-24h", "visible-cutouts",
                   "restore-occlusions", "inspect-lifts", "interiors-by-building"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--available", action="append", default=[],
                        help="Session tools verified by the caller, one model per flag")
    parser.add_argument("--gpt-trial", action="store_true",
                        help="Explicitly requested one-run GPT Image trial only")
    args = parser.parse_args()
    print(json.dumps(plan(args.available, gpt_trial=args.gpt_trial), indent=2))

#!/usr/bin/env python3
"""Generate a review queue; name similarity must never authorize flashing."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mcu_update_manager.profiles import load_profiles  # noqa: E402


def key(value: str) -> str:
    value = value.casefold().replace("big tree tech", "bigtreetech")
    value = re.sub(r"\busb\s*[-/]\s*can\b", " ", value)
    value = re.sub(r"\b(?:usb|canbus|can|bridge|mode)\b", " ", value)
    return re.sub(r"[^a-z0-9]+", "", value)


def generate(catalog: Path, revision: str = "unspecified") -> str:
    data = json.loads(catalog.read_text(encoding="utf-8"))
    profiles = load_profiles([ROOT / "profiles"])
    out = ["# EZFlash Guide Comparison", "", f"Source revision: {revision}",
           "Source: https://github.com/Klipper-EZFlash/klipper-ezflash/blob/main/klipper_ezflash/boards/boards.json", "",
           "Generated from the EZFlash board catalogue; candidates are name matches, not verified equivalence.",
           "No firmware settings, chip compatibility or electrical safety have been validated by this report.", "",
           "| EZFlash category / vendor / board / variant | CPU | Boot entry | Our profile candidates | Status |", "| --- | --- | --- | --- | --- |"]
    count = 0
    for category, vendors in data.items():
        for vendor, boards in vendors.items():
            for board, variants in boards.items():
                for variant, entry in variants.items():
                    count += 1
                    variant_key = key(vendor + " " + variant)
                    board_key = key(vendor + " " + board)
                    candidates = [p for p in profiles if key(p.name) == variant_key]
                    board_only = False
                    if not candidates and board_key != variant_key:
                        candidates = [p for p in profiles if key(p.name) == board_key]
                        board_only = bool(candidates)
                    guided = [p for p in candidates if p.initial_flash.get("physical_steps")]
                    status = ("board name only: review variant" if board_only else
                              "candidate with guide: review CPU/revision" if guided else
                              "candidate missing guide: review" if candidates else "no exact name candidate")
                    cpu = str(entry.get("mcu", {}).get("mcu") or "unknown")
                    guide = "available" if entry.get("instructions", {}).get("bootrom_entry") else "missing"
                    ids = ", ".join(p.id for p in candidates) or "-"
                    label = f"{category} / {vendor} / {board} / {variant}".replace("|", "/")
                    out.append(f"| {label} | {cpu} | {guide} | {ids} | {status} |")
    out.insert(2, f"EZFlash variants processed: {count}.")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revision", default="unspecified")
    args = parser.parse_args()
    args.output.write_text(generate(args.catalog, args.revision), encoding="utf-8")


if __name__ == "__main__":
    main()

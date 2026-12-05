#!/usr/bin/env python3
"""Generate a catalog inventory, not a claim of hardware testing."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mcu_update_manager.dfu_flash import profile_catalog

catalog = profile_catalog([ROOT / "profiles"])
lines = ["# Hardware catalog", "",
         f"**{len(catalog)} profiles** including USB/CAN/CPU variants, not independently tested boards.",
         "A complete configuration does not guarantee hardware validation. Check the exact",
         "revision, processor, pins and offsets before confirming. Vendor firmware is separate.", "",
         "| Vendor | Board / variant | Build settings | Initial flash targets |",
         "| --- | --- | --- | --- |"]
for item in sorted(catalog, key=lambda x: (str(x["vendor"]), str(x["name"]))):
    readiness = "Complete" if item["verification"]["ready"] else "Incomplete / review required"
    targets = ", ".join(t["label"] for t in item["targets"]) or "Not offered"
    lines.append(f"| {item['vendor']} | {item['name']} | {readiness} | {targets} |")
lines += ["", "Generated from the catalog by tools/hardware_list.py.",
          "See [CONTRIBUTING](../CONTRIBUTING.md) to request or add hardware.", ""]
(ROOT / "docs/hardware.md").write_text("\n".join(lines), encoding="utf-8")

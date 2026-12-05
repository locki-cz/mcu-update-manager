#!/usr/bin/env python3
"""Report missing configuration without claiming that other fields are verified."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mcu_update_manager.profiles import automatic_build_ready, load_profiles  # noqa: E402


def missing_fields(build):
    fields = (("architecture", "architektura"), ("processor", "procesor"),
              ("clock_reference", "takt"), ("bootloader_offset", "offset"),
              ("communication", "rozhrani"))
    missing = [label for field, label in fields if not build.get(field)]
    communication = str(build.get("communication") or "")
    if communication in {"canbus", "usb_to_canbus_bridge"} and not (
        build.get("can_rx_pin") and build.get("can_tx_pin") or
        build.get("can_rx_gpio") and build.get("can_tx_gpio")
    ):
        missing.append("CAN RX/TX")
    return missing


def generate():
    profiles = load_profiles([ROOT / "profiles"])
    selected = [p for p in profiles if p.family in {"mainboard", "toolhead", "mmu", "adapter"}
                and not automatic_build_ready(p.build)]
    counts = Counter(p.family for p in selected)
    lines = ["# Neuplne profily pro Klipper / Kalico", "",
             f"Celkem {len(selected)} zaznamu; podle kategorie: {dict(counts)}.",
             "Jde o zaznamy v katalogu, nikoliv pocet jedinecnych desek. USB, CAN a obecne zaznamy se mohou opakovat.",
             "Chybejici pole jsou zjistena ze souboru, nikoliv dukaz, ze informace neexistuje. Uvedene hodnoty nejsou timto reportem overene.",
             "U RP2040 muze byt offset urcovan jinak; vyzadovani offsetu nize je jen voditko k posouzeni, nikoliv validace.", "",
             "| Profil | ID | Chybejici pole v buildu | Katapult | Prvni flash | Zdroj |",
             "| --- | --- | --- | --- | --- | --- |"]
    for profile in selected:
        missing = ", ".join(missing_fields(profile.build)) or "zadna z kontrolovanych; vyzaduje overeni"
        boot = "neuveden" if not profile.bootloader else "uveden" if automatic_build_ready(profile.bootloader) else "neuplny / neovereny"
        method = str(profile.initial_flash.get("method") or "neuveden")
        source = f"[odkaz]({profile.source[0]})" if profile.source else "chybi"
        lines.append(f"| {profile.name} | `{profile.id}` | {missing} | {boot} | {method} | {source} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: report_incomplete_profiles.py OUTPUT")
    Path(sys.argv[1]).write_text(generate(), encoding="utf-8")

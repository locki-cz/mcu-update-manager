"""Exact Kconfig assignments: comments and prefix matches are not evidence."""
import re


def parse_config(text):
    values = {}
    for line in text.splitlines():
        match = re.fullmatch(r"(CONFIG_[A-Za-z0-9_]+)=(.+)", line)
        unset = re.fullmatch(r"# (CONFIG_[A-Za-z0-9_]+) is not set", line)
        if not match and not unset:
            continue
        key, value = (match[1], match[2]) if match else (unset[1], "n")
        if key in values:
            raise ValueError(f"Duplicate Kconfig assignment: {key}")
        values[key] = value
    return values


def require_assignments(requested, resolved):
    expected, actual = parse_config(requested), parse_config(resolved)
    missing = [key for key, value in expected.items() if actual.get(key) != value]
    if missing:
        raise ValueError("Resolved configuration changed requested settings: " + ", ".join(missing))

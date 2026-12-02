#!/usr/bin/env python3
"""Check a market-research record (swarmjob research JSON) before sending or when reviewing.

Offline, standard library only. Reads one JSON file, prints findings, never opens links.
Exit codes: 0 no error, 1 at least one error, 2 input unusable.
"""
import json
import re
import sys
from urllib.parse import urlsplit

LIMITS = {"summary": (120, 1200), "competition": (30, 800), "risks": (0, 600)}
NUMBERS = {  # field: (minimum, maximum)
    "customers": (10, 1_000_000_000),
    "wtp_usd_month": (1, 100_000),
    "cost_usd_month": (0, 100_000),
    "days_to_cash": (1, 720),
}
# A token is a run starting with a digit; "12k", "1.5m" or "3,10" are not read as numbers at all.
TOKEN_RE = re.compile(r"(?<![\w.,])\d[\w.,]*")
NUMBER_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def numbers_in(text):
    tokens = (t.rstrip(".,") for t in TOKEN_RE.findall(text))
    return {float(t.replace(",", "")) for t in tokens if NUMBER_RE.fullmatch(t)}


def scenarios(customers, wtp, cost):
    """Yearly size and margin if 3, 10 or 25 percent of the reachable buyers pay."""
    out = {"size": customers * wtp * 12}
    for share in (3, 10, 25):
        out[f"margin_{share}"] = round(share * customers * (wtp - cost) * 12 / 100, 2)
    return out


def is_https(url):
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    return parts.scheme == "https" and bool(host) and "." in host and not any(c.isspace() for c in url)


def check_sources(sources):
    if not isinstance(sources, list):
        return [("error", "sources must be a list")]
    found, urls = [], []
    for position, source in enumerate(sources, start=1):
        url = source.get("url") if isinstance(source, dict) else None
        title = source.get("title") if isinstance(source, dict) else None
        if not isinstance(url, str) or not isinstance(title, str):
            found.append(("error", f"source {position}: needs url and title as text"))
        if isinstance(url, str):
            urls.append(url)
            if not is_https(url):
                found.append(("error", f"source is not an https link with a host: {url[:80]}"))
        if isinstance(title, str) and len(title) > 120:
            found.append(("error", f"source title over 120 characters: {title[:50]}..."))
    if len({u for u in urls if is_https(u)}) < 2:
        found.append(("error", "fewer than 2 different https sources"))
    if len(urls) != len(set(urls)):
        found.append(("warn", "a source URL is listed twice"))
    return found


def check(record):
    """Return a list of (level, message); level is 'error' or 'warn'."""
    found = []
    text = ""
    for field, (low, high) in LIMITS.items():
        value = record.get(field, "")
        if not isinstance(value, str):
            found.append(("error", f"{field} is not text"))
            continue
        text += " " + value
        if not low <= len(value) <= high:
            found.append(("error", f"{field}: {len(value)} characters, allowed {low}-{high}"))

    values = {}
    for field, (low, high) in NUMBERS.items():
        value = record.get(field)
        if field == "days_to_cash" and value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int):
            found.append(("error", f"{field} must be a whole number"))
        elif not low <= value <= high:
            found.append(("error", f"{field}: {value} outside {low}-{high}"))
        else:
            values[field] = value

    if {"wtp_usd_month", "cost_usd_month"} <= values.keys():
        if values["cost_usd_month"] >= values["wtp_usd_month"]:
            found.append(("error", "cost_usd_month is not lower than wtp_usd_month"))

    # Numbers are not linked to fields: a match elsewhere in the text can hide a mistake, and an
    # unrelated number can look like one. So these findings are hints (warnings), never errors.
    stated = numbers_in(text)
    for field, value in values.items():
        if float(value) in stated:
            continue
        shifted = [value * f for f in (0.1, 10, 0.01, 100)]
        close = sorted(n for n in stated if any(abs(n - s) < 1e-9 for s in shifted))
        hint = f"; {close[0]:g} is, check for a factor 10 or 100 mistake" if close else ""
        found.append(("warn", f"{field}={value} is never stated in the text{hint}"))

    found.extend(check_sources(record.get("sources")))
    return found


def main(argv):
    if len(argv) != 2:
        print("usage: precheck.py research.json", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as handle:
            record = json.load(handle)
        if not isinstance(record, dict):
            raise ValueError("top level must be an object")
    except (OSError, ValueError) as error:
        print(f"cannot read input: {error}", file=sys.stderr)
        return 2
    findings = check(record)
    for level, message in findings:
        print(f"{level.upper()}: {message}")
    keys = ("customers", "wtp_usd_month", "cost_usd_month")
    if all(type(record.get(k)) is int for k in keys):
        print("recomputed USD a year:", json.dumps(scenarios(*(record[k] for k in keys))))
    errors = sum(level == "error" for level, _ in findings)
    print(f"{errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

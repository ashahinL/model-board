#!/usr/bin/env python3
"""Fetch models from the Artificial Analysis free API and rebuild index.html."""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://artificialanalysis.ai/api/v2/language/models/free"
MAX_PAGES = 20
MIN_MODELS = 100


def load_key():
    key = os.environ.get("AA_API_KEY", "").strip()
    if key:
        return key
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("AA_API_KEY="):
                return line.split("=", 1)[1].strip().strip("\"'")
    sys.exit("Missing AA_API_KEY. Put it in .env as AA_API_KEY=... or export it.")


def fetch_page(key, page):
    req = urllib.request.Request(
        f"{API}?page={page}",
        headers={"x-api-key": key, "User-Agent": "model-board/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        hints = {401: "API key is invalid or missing", 429: "rate limit hit, try later"}
        sys.exit(f"API error {err.code}: {hints.get(err.code, err.reason)}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
        sys.exit(f"Could not fetch page {page}: {err}")


def fetch_all(key):
    models, seen = [], set()
    for page in range(1, MAX_PAGES + 1):
        body = fetch_page(key, page)
        for m in body.get("data", []):
            if m["id"] not in seen:
                seen.add(m["id"])
                models.append(m)
        if not body.get("pagination", {}).get("has_more"):
            return models
    sys.exit(f"More than {MAX_PAGES} pages, stopping.")


def num(value):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if ok else None


def split_name(name):
    match = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", name)
    if match:
        return match.group(1), match.group(2)
    return name, "Default"


def normalize(m):
    base, variant = split_name(m.get("name") or "")
    ev = m.get("evaluations") or {}
    cost = m.get("artificial_analysis_intelligence_index_cost") or {}
    price = m.get("pricing") or {}
    perf = m.get("performance_v3") or {}
    old = m.get("performance") or {}
    creator = m.get("model_creator") or {}
    return {
        "id": m["id"],
        "slug": m.get("slug"),
        "name": base,
        "variant": variant,
        "lab": creator.get("name") or "Unknown",
        "released": m.get("release_date"),
        "intelligence": num(ev.get("artificial_analysis_intelligence_index")),
        "coding": num(ev.get("artificial_analysis_coding_index")),
        "agentic": num(ev.get("artificial_analysis_agentic_index")),
        "cost": num(cost.get("total_cost")),
        "costPerTask": num((cost.get("cost_per_task") or {}).get("total_cost")),
        "priceIn": num(price.get("price_1m_input_tokens")),
        "priceOut": num(price.get("price_1m_output_tokens")),
        "speed": num(perf.get("mean_output_tokens_per_second"))
        or num(old.get("median_output_tokens_per_second")),
        "ttft": num(perf.get("mean_time_to_first_token_seconds"))
        or num(old.get("median_time_to_first_token_seconds")),
    }


def build_html(payload):
    template = (ROOT / "template.html").read_text()
    if template.count("__DATA__") != 1:
        sys.exit("template.html must contain __DATA__ exactly once.")
    data = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    return template.replace("__DATA__", data)


def write_atomic(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def main():
    raw = fetch_all(load_key())
    if len(raw) < MIN_MODELS:
        sys.exit(f"Only {len(raw)} models came back, expected {MIN_MODELS}+. Not overwriting.")
    payload = {
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "https://artificialanalysis.ai/",
        "models": sorted((normalize(m) for m in raw), key=lambda m: m["released"] or "", reverse=True),
    }
    html = build_html(payload)
    (ROOT / "data").mkdir(exist_ok=True)
    write_atomic(ROOT / "data" / "models.json", json.dumps(payload, indent=1))
    write_atomic(ROOT / "index.html", html)
    scored = sum(1 for m in payload["models"] if m["intelligence"] is not None)
    print(f"Wrote {len(payload['models'])} models ({scored} with an intelligence score) to index.html")


if __name__ == "__main__":
    main()

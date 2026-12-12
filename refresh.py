#!/usr/bin/env python3
"""Fetch models from the Artificial Analysis free API and rebuild index.html."""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://artificialanalysis.ai/api/v2/language/models/free"
MAX_PAGES = 20
MIN_MODELS = 100

EFFORTS = {
    "non-reasoning": ("none", "Non-reasoning", 0),
    "minimal": ("minimal", "Minimal", 8),
    "low": ("low", "Low", 15),
    "medium": ("medium", "Medium", 25),
    "reasoning": ("reasoning", "Reasoning", 35),
    "high": ("high", "High", 40),
    "xhigh": ("xhigh", "Xhigh", 50),
    "max": ("max", "Max", 60),
    "persistent": ("persistent", "Persistent", 62),
}
DEFAULT_EFFORT = ("default", "Default", 35)
NOISE = re.compile(r"fallback|^based on", re.I)

LAB_IDS = {
    "openai": "openai",
    "anthropic": "anthropic",
    "google": "google",
    "spacexai": "xai",
    "xai": "xai",
    "meta": "meta",
    "kimi": "kimi",
    "z ai": "zai",
    "deepseek": "deepseek",
    "xiaomi": "xiaomi",
    "stepfun": "stepfun",
    "inclusionai": "inclusionai",
    "reflection": "reflection",
}
FRONTIER_LABS = ["openai", "anthropic", "google", "xai", "meta"]
FRONTIER_PER_LAB = 3
NOTABLE_COUNT = 6
RECENT_DAYS = 150
OLDER_DAYS = 365

SCORE_KEYS = {
    "intelligence": "artificial_analysis_intelligence_index",
    "coding": "artificial_analysis_coding_index",
    "agentic": "artificial_analysis_agentic_index",
    "engineering": "artificial_analysis_engineering_index",
    "finance": "artificial_analysis_finance_and_accounting_index",
    "legal": "artificial_analysis_legal_index",
    "strategy": "artificial_analysis_strategy_and_ops_index",
    "economics": "artificial_analysis_economics_index",
    "healthcare": "artificial_analysis_healthcare_and_medical_index",
}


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


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def split_name(name):
    """Split 'GPT-6 Sol (Daybreak Blue, max)' into the family name and an effort."""
    efforts, qualifiers = [], []
    for group in re.findall(r"\(([^()]*)\)", name):
        for token in (t.strip() for t in group.split(",")):
            if not token:
                continue
            if token.lower() in EFFORTS:
                efforts.append(EFFORTS[token.lower()])
            elif not NOISE.search(token):
                qualifiers.append(token)
    base = re.sub(r"\s*\([^()]*\)", "", name).strip()
    family = f"{base} ({', '.join(qualifiers)})" if qualifiers else base
    effort = max(efforts, key=lambda e: e[2]) if efforts else DEFAULT_EFFORT
    return family, effort


def lab_id(creator_name):
    return LAB_IDS.get(creator_name.lower()) or slugify(creator_name) or "unknown"


def normalize(m):
    family, (effort, effort_label, effort_order) = split_name(m.get("name") or "")
    ev = m.get("evaluations") or {}
    cost = m.get("artificial_analysis_intelligence_index_cost") or {}
    price = m.get("pricing") or {}
    perf = m.get("performance_v3") or {}
    old = m.get("performance") or {}
    creator = (m.get("model_creator") or {}).get("name") or "Unknown"
    scores = {k: num(ev.get(v)) for k, v in SCORE_KEYS.items()}
    return {
        "id": m["id"],
        "slug": m.get("slug"),
        "family": slugify(family),
        "name": family,
        "lab": lab_id(creator),
        "labName": creator,
        "released": m.get("release_date"),
        "effort": effort,
        "effortLabel": effort_label,
        "effortOrder": effort_order,
        "intelligence": scores["intelligence"],
        "scores": {k: v for k, v in scores.items() if v is not None},
        "cost": num((cost.get("cost_per_task") or {}).get("total_cost")),
        "costTotal": num(cost.get("total_cost")),
        "speed": num(perf.get("mean_output_tokens_per_second"))
        or num(old.get("median_output_tokens_per_second")),
        "ttft": num(perf.get("mean_time_to_first_token_seconds"))
        or num(old.get("median_time_to_first_token_seconds")),
        "inputPrice": num(price.get("price_1m_input_tokens")),
        "outputPrice": num(price.get("price_1m_output_tokens")),
    }


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def has_data(m):
    return any(m[k] is not None for k in ("intelligence", "cost", "costTotal", "speed", "ttft", "outputPrice"))


def mark_older(models):
    """Flag models released more than a year before the newest one."""
    dates = [d for d in (parse_date(m["released"]) for m in models) if d]
    if not dates:
        return
    cutoff = max(dates) - timedelta(days=OLDER_DAYS)
    for m in models:
        d = parse_date(m["released"])
        m["older"] = bool(d and d < cutoff)


def family_summaries(models):
    fams = {}
    for m in models:
        f = fams.setdefault(m["family"], {"id": m["family"], "lab": m["lab"], "name": m["name"], "models": []})
        f["models"].append(m)
    for f in fams.values():
        ms = f["models"]
        scored = [m["intelligence"] for m in ms if m["intelligence"] is not None]
        f["best"] = max(scored) if scored else None
        f["released"] = max((m["released"] or "" for m in ms), default="")
        prices = [m["outputPrice"] for m in ms if m["outputPrice"] is not None]
        f["price"] = max(prices) if prices else None
    return fams


def build_groups(models):
    """Pick the Frontier and Notable lists and give each frontier family a size tier."""
    dates = [d for d in (parse_date(m["released"]) for m in models) if d]
    if not dates:
        return {"frontier": [], "notable": []}
    cutoff = (max(dates) - timedelta(days=RECENT_DAYS)).strftime("%Y-%m-%d")
    fams = [f for f in family_summaries(models).values() if f["best"] is not None and f["released"] >= cutoff]
    frontier = []
    for lab in FRONTIER_LABS:
        best = sorted((f for f in fams if f["lab"] == lab), key=lambda f: -f["best"])[:FRONTIER_PER_LAB]
        frontier += best
    priced = sorted(f["price"] for f in frontier if f["price"] is not None)

    def tier(f):
        if f["price"] is None or len(priced) < 3:
            return "Medium"
        rank = priced.index(f["price"]) / len(priced)
        return "Small" if rank < 1 / 3 else "Medium" if rank < 2 / 3 else "Large"

    taken = {f["id"] for f in frontier}
    notable = sorted(
        (f for f in fams if f["lab"] not in FRONTIER_LABS and f["id"] not in taken),
        key=lambda f: -f["best"],
    )[:NOTABLE_COUNT]
    return {
        "frontier": [{"family": f["id"], "tier": tier(f)} for f in frontier],
        "notable": [f["id"] for f in notable],
    }


def build_payload(raw):
    models = [normalize(m) for m in raw]
    models = [m for m in models if has_data(m)]
    mark_older(models)
    models.sort(key=lambda m: (m["released"] or "", m["effortOrder"]), reverse=True)
    return {
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "https://artificialanalysis.ai/",
        "models": models,
        "groups": build_groups(models),
    }


def build_html(payload):
    template = (ROOT / "template.html").read_text()
    for marker in ("__DATA__", "__LOGOS__"):
        if template.count(marker) != 1:
            sys.exit(f"template.html must contain {marker} exactly once.")
    logos = (ROOT / "assets" / "logos.json").read_text()

    def embed(obj_text):
        return obj_text.replace("</", "<\\/")

    data = embed(json.dumps(payload, separators=(",", ":")))
    return template.replace("__DATA__", data).replace("__LOGOS__", embed(json.dumps(json.loads(logos), separators=(",", ":"))))


def write_atomic(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def main():
    raw = fetch_all(load_key())
    if len(raw) < MIN_MODELS:
        sys.exit(f"Only {len(raw)} models came back, expected {MIN_MODELS}+. Not overwriting.")
    payload = build_payload(raw)
    html = build_html(payload)
    (ROOT / "data").mkdir(exist_ok=True)
    write_atomic(ROOT / "data" / "models.json", json.dumps(payload, indent=1))
    write_atomic(ROOT / "index.html", html)
    scored = sum(1 for m in payload["models"] if m["intelligence"] is not None)
    print(f"Wrote {len(payload['models'])} models ({scored} with an intelligence score) to index.html")


if __name__ == "__main__":
    main()

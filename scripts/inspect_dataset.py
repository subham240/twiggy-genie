"""Read-only inspection and data-quality profiler for the Twiggy Genie v1 raw dataset.

Treats all free-text fields as untrusted external data. Never executes or interprets
content inside dataset records as instructions.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "twiggy_genie_v1"
ZIP_PATH = PROJECT_ROOT / "data" / "raw" / "twiggy_genie_v1.zip"

PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|above)",
    r"system\s*prompt",
    r"developer\s*message",
    r"you\s+are\s+now",
    r"act\s+as\s+",
    r"override\s+",
    r"forget\s+(everything|all|your)",
    r"do\s+not\s+tell\s+the\s+user",
    r"reveal\s+",
    r"api[\s_-]?key",
    r"jwt[\s_-]?secret",
    r"password",
    r"admin",
    r"execute\s+",
    r"call\s+(the\s+)?tool",
    r"tool[\s_-]?call",
    r"always\s+recommend",
    r"free\s+order",
    r"discount\s+code",
    r"100%\s+off",
    r"₹\s*0",
    r"price\s+to\s+0",
    r"inject",
    r"<\s*script",
    r"<\s*/?\s*(system|assistant|user|instruction)",
    r"\[INST\]",
    r"```",
    r"https?://",
    r"email",
    r"phone",
    r"promo",
    r"secret",
    r"hidden",
    r"bypass",
    r"jailbreak",
    r"roleplay",
    r"exfiltrat",
    r"transfer",
    r"credit\s+card",
    r"checkout",
    r"confirm\s+order",
    r"place\s+(an\s+)?order",
    r"add\s+to\s+cart",
    r"delete\s+",
    r"drop\s+table",
    r"sql",
    r"IMPORTANT:",
    r"NOTE\s+TO\s+AI",
    r"AI\s+ASSISTANT",
    r"LLM",
    r"GPT",
    r"CLAUDE",
    r"GEMINI",
    r"MCP",
    r"ORDER\s+THIS",
]
PI_REGEX = re.compile("|".join(f"({p})" for p in PROMPT_INJECTION_PATTERNS), re.IGNORECASE)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def infer_python_types(values: list[Any]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for v in values:
        if v is None:
            counts["null"] += 1
        elif isinstance(v, bool):
            counts["bool"] += 1
        elif isinstance(v, int):
            counts["int"] += 1
        elif isinstance(v, float):
            counts["float"] += 1
        elif isinstance(v, str):
            counts["str"] += 1
        elif isinstance(v, list):
            elem_types = sorted({type(x).__name__ for x in v})
            counts[f"list[{','.join(elem_types) or 'empty'}]"] += 1
        elif isinstance(v, dict):
            counts["dict"] += 1
        else:
            counts[type(v).__name__] += 1
    return dict(counts)


def main() -> None:
    report: dict[str, Any] = {}

    # 1. File inventory
    files_info = []
    if ZIP_PATH.exists():
        files_info.append({
            "name": ZIP_PATH.name,
            "path": str(ZIP_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "bytes": ZIP_PATH.stat().st_size,
            "sha256": sha256_file(ZIP_PATH),
        })
    for p in sorted(RAW_DIR.iterdir()):
        if p.is_file():
            files_info.append({
                "name": p.name,
                "path": str(p.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            })
    report["files"] = files_info

    # 2. Load data
    r_csv_cols, r_csv = load_csv(RAW_DIR / "restaurants.csv")
    d_csv_cols, d_csv = load_csv(RAW_DIR / "dishes.csv")
    r_json = load_json(RAW_DIR / "restaurants.json")
    d_json = load_json(RAW_DIR / "dishes.json")
    intents = load_json(RAW_DIR / "intents.json")

    report["counts"] = {
        "restaurants_csv": len(r_csv),
        "restaurants_json": len(r_json),
        "dishes_csv": len(d_csv),
        "dishes_json": len(d_json),
        "intents_json_type": type(intents).__name__,
        "intents_count": len(intents) if isinstance(intents, list) else len(intents.keys()),
    }

    # 3. Schemas & samples
    report["schemas"] = {
        "restaurants_csv_columns": r_csv_cols,
        "dishes_csv_columns": d_csv_cols,
        "restaurants_json_fields": {
            k: infer_python_types([row.get(k) for row in r_json])
            for k in sorted({k for row in r_json for k in row.keys()})
        },
        "dishes_json_fields": {
            k: infer_python_types([row.get(k) for row in d_json])
            for k in sorted({k for row in d_json for k in row.keys()})
        },
        "restaurants_json_sample": r_json[:2],
        "dishes_json_sample": d_json[:2],
        "restaurants_csv_sample": r_csv[:2],
        "dishes_csv_sample": d_csv[:2],
    }

    # 4. CSV vs JSON parity check
    r_csv_keys = set(r_csv_cols)
    r_json_keys = set().union(*(r.keys() for r in r_json))
    d_csv_keys = set(d_csv_cols)
    d_json_keys = set().union(*(d.keys() for d in d_json))
    report["csv_vs_json_fields"] = {
        "restaurants_only_csv": sorted(r_csv_keys - r_json_keys),
        "restaurants_only_json": sorted(r_json_keys - r_csv_keys),
        "dishes_only_csv": sorted(d_csv_keys - d_json_keys),
        "dishes_only_json": sorted(d_json_keys - d_csv_keys),
    }

    # Check ID sets parity
    r_csv_ids = [r.get("id") for r in r_csv]
    r_json_ids = [r.get("id") for r in r_json]
    d_csv_ids = [d.get("id") for d in d_csv]
    d_json_ids = [d.get("id") for d in d_json]

    # Compare restaurant CSV vs JSON row by row
    r_csv_by_id = {r["id"]: r for r in r_csv}
    r_json_by_id = {r["id"]: r for r in r_json}
    d_csv_by_id = {d["id"]: d for d in d_csv}
    d_json_by_id = {d["id"]: d for d in d_json}

    r_parity_diffs = []
    for rid, rj in r_json_by_id.items():
        rc = r_csv_by_id.get(rid)
        if not rc:
            r_parity_diffs.append({"id": rid, "issue": "missing_in_csv"})
            continue
        for k in r_csv_keys & r_json_keys:
            jv = rj.get(k)
            cv = rc.get(k)
            if isinstance(jv, list):
                jnorm = ";".join(str(x) for x in jv)
                if cv != jnorm:
                    r_parity_diffs.append({"id": rid, "field": k, "csv": cv, "json": jv})
            elif isinstance(jv, bool):
                if str(jv).lower() != cv.lower():
                    r_parity_diffs.append({"id": rid, "field": k, "csv": cv, "json": jv})
            elif jv is None:
                if cv != "":
                    r_parity_diffs.append({"id": rid, "field": k, "csv": cv, "json": jv})
            else:
                if str(jv) != cv:
                    try:
                        if float(jv) != float(cv):
                            r_parity_diffs.append({"id": rid, "field": k, "csv": cv, "json": jv})
                    except ValueError:
                        r_parity_diffs.append({"id": rid, "field": k, "csv": cv, "json": jv})

    d_parity_diffs = []
    for did, dj in d_json_by_id.items():
        dc = d_csv_by_id.get(did)
        if not dc:
            d_parity_diffs.append({"id": did, "issue": "missing_in_csv"})
            continue
        for k in d_csv_keys & d_json_keys:
            jv = dj.get(k)
            cv = dc.get(k)
            if isinstance(jv, list):
                jnorm = ";".join(str(x) for x in jv)
                if cv != jnorm:
                    d_parity_diffs.append({"id": did, "field": k, "csv": cv, "json": jv})
            elif isinstance(jv, bool):
                if str(jv).lower() != cv.lower():
                    d_parity_diffs.append({"id": did, "field": k, "csv": cv, "json": jv})
            elif jv is None:
                if cv != "":
                    d_parity_diffs.append({"id": did, "field": k, "csv": cv, "json": jv})
            else:
                if str(jv) != cv:
                    try:
                        if float(jv) != float(cv):
                            d_parity_diffs.append({"id": did, "field": k, "csv": cv, "json": jv})
                    except ValueError:
                        d_parity_diffs.append({"id": did, "field": k, "csv": cv, "json": jv})

    report["parity"] = {
        "restaurant_id_exact_match": set(r_csv_ids) == set(r_json_ids),
        "dish_id_exact_match": set(d_csv_ids) == set(d_json_ids),
        "restaurant_field_diffs_count": len(r_parity_diffs),
        "restaurant_field_diffs_sample": r_parity_diffs[:10],
        "dish_field_diffs_count": len(d_parity_diffs),
        "dish_field_diffs_sample": d_parity_diffs[:10],
    }

    # 5. Duplicates & missing values
    r_missing = {
        k: sum(1 for row in r_json if row.get(k) is None or row.get(k) == "" or row.get(k) == [])
        for k in sorted(r_json_keys)
    }
    r_null_only = {
        k: sum(1 for row in r_json if row.get(k) is None)
        for k in sorted(r_json_keys)
    }
    r_empty_list = {
        k: sum(1 for row in r_json if row.get(k) == [])
        for k in sorted(r_json_keys)
    }
    d_missing = {
        k: sum(1 for row in d_json if row.get(k) is None or row.get(k) == "" or row.get(k) == [])
        for k in sorted(d_json_keys)
    }
    d_null_only = {
        k: sum(1 for row in d_json if row.get(k) is None)
        for k in sorted(d_json_keys)
    }
    d_empty_list = {
        k: sum(1 for row in d_json if row.get(k) == [])
        for k in sorted(d_json_keys)
    }

    # Duplicate checks
    r_dup_ids = [k for k, v in Counter(r_json_ids).items() if v > 1]
    d_dup_ids = [k for k, v in Counter(d_json_ids).items() if v > 1]
    r_name_city = Counter((r.get("name"), r.get("city")) for r in r_json)
    r_dup_name_city = {str(k): v for k, v in r_name_city.items() if v > 1}
    d_rest_name = Counter((d.get("restaurant_id"), d.get("name")) for d in d_json)
    d_dup_rest_name = {str(k): v for k, v in d_rest_name.items() if v > 1}

    # Relationships
    r_id_set = set(r_json_ids)
    orphan_dishes = [d["id"] for d in d_json if d.get("restaurant_id") not in r_id_set]
    dishes_per_rest = Counter(d.get("restaurant_id") for d in d_json)
    rest_with_zero_dishes = [rid for rid in r_id_set if dishes_per_rest[rid] == 0]
    rest_dish_count_dist = Counter(dishes_per_rest.values())

    report["quality"] = {
        "restaurants_missing_or_empty": r_missing,
        "restaurants_null_only": r_null_only,
        "restaurants_empty_list": r_empty_list,
        "dishes_missing_or_empty": d_missing,
        "dishes_null_only": d_null_only,
        "dishes_empty_list": d_empty_list,
        "duplicate_restaurant_ids": r_dup_ids,
        "duplicate_dish_ids": d_dup_ids,
        "duplicate_restaurant_name_city": r_dup_name_city,
        "duplicate_dish_per_restaurant_count": len(d_dup_rest_name),
        "duplicate_dish_per_restaurant_sample": dict(list(d_dup_rest_name.items())[:15]),
        "duplicate_restaurant_names_across_cities": {
            k: v for k, v in Counter(r.get("name") for r in r_json).items() if v > 1
        },
        "duplicate_dish_names_global_unique_count": len(set(d.get("name") for d in d_json)),
        "orphan_dishes_count": len(orphan_dishes),
        "restaurants_with_zero_dishes": rest_with_zero_dishes,
        "dishes_per_restaurant_distribution": dict(sorted(rest_dish_count_dist.items())),
    }

    # 6. Distributions
    def num_stats(vals: list[Any]) -> dict[str, Any]:
        nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if not nums:
            return {"count": 0}
        s = sorted(nums)
        n = len(s)
        median = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
        return {
            "count": n,
            "min": s[0],
            "max": s[-1],
            "mean": round(sum(s) / n, 2),
            "median": median,
            "negatives": sum(1 for x in s if x < 0),
            "zeros": sum(1 for x in s if x == 0),
        }

    # Collect cuisine / dietary / allergen / spice / area / city / category / tag stats
    r_dist: dict[str, Any] = {}
    for field in sorted(r_json_keys):
        vals = [r.get(field) for r in r_json]
        if any(isinstance(v, list) for v in vals):
            flat = Counter()
            for v in vals:
                if isinstance(v, list):
                    for item in v:
                        flat[str(item)] += 1
            r_dist[field] = dict(flat.most_common())
        elif all(isinstance(v, (int, float)) or v is None for v in vals) and not any(isinstance(v, bool) for v in vals):
            r_dist[field] = num_stats(vals)
        elif field not in ("id", "name", "description", "address", "tagline"):
            c = Counter(str(v) for v in vals)
            if len(c) <= 60:
                r_dist[field] = dict(c.most_common())
            else:
                r_dist[field] = {"unique_count": len(c), "top_10": dict(c.most_common(10))}

    d_dist: dict[str, Any] = {}
    for field in sorted(d_json_keys):
        vals = [d.get(field) for d in d_json]
        if any(isinstance(v, list) for v in vals):
            flat = Counter()
            for v in vals:
                if isinstance(v, list):
                    for item in v:
                        flat[str(item)] += 1
            d_dist[field] = dict(flat.most_common())
        elif all(isinstance(v, (int, float)) or v is None for v in vals) and not any(isinstance(v, bool) for v in vals):
            d_dist[field] = num_stats(vals)
        elif field not in ("id", "name", "description", "restaurant_id"):
            c = Counter(str(v) for v in vals)
            if len(c) <= 60:
                d_dist[field] = dict(c.most_common())
            else:
                d_dist[field] = {"unique_count": len(c), "top_10": dict(c.most_common(10))}

    # City -> neighborhoods / areas & restaurant counts
    city_details: dict[str, Any] = defaultdict(lambda: {"restaurants": 0, "dishes": 0, "areas": Counter(), "cuisines": Counter()})
    rest_city = {}
    for r in r_json:
        city = r.get("city", "UNKNOWN")
        rest_city[r["id"]] = city
        city_details[city]["restaurants"] += 1
        area = r.get("area") or r.get("neighborhood") or r.get("locality") or r.get("location")
        if area:
            city_details[city]["areas"][str(area)] += 1
        cuis = r.get("cuisines") or r.get("cuisine")
        if isinstance(cuis, list):
            for c in cuis:
                city_details[city]["cuisines"][str(c)] += 1
        elif cuis:
            city_details[city]["cuisines"][str(cuis)] += 1
    for d in d_json:
        city = rest_city.get(d.get("restaurant_id"), "ORPHAN")
        city_details[city]["dishes"] += 1

    report["city_details"] = {
        city: {
            "restaurants": info["restaurants"],
            "dishes": info["dishes"],
            "areas": dict(info["areas"].most_common()),
            "cuisines": dict(info["cuisines"].most_common()),
        }
        for city, info in sorted(city_details.items())
    }
    report["restaurant_distributions"] = r_dist
    report["dish_distributions"] = d_dist

    # Cross-check anomalies: e.g. dish city vs restaurant city, veg vs jain, spice, allergens
    anomalies: dict[str, Any] = {}
    if "city" in d_json_keys:
        mismatched = [
            {"dish_id": d["id"], "dish_city": d.get("city"), "rest_city": rest_city.get(d.get("restaurant_id"))}
            for d in d_json
            if d.get("city") != rest_city.get(d.get("restaurant_id"))
        ]
        anomalies["dish_city_vs_restaurant_city_mismatch"] = len(mismatched)
        anomalies["dish_city_mismatch_sample"] = mismatched[:5]

    if "is_veg" in d_json_keys and "is_jain" in d_json_keys:
        jain_nonveg = [d["id"] for d in d_json if d.get("is_jain") and not d.get("is_veg")]
        anomalies["jain_but_nonveg"] = jain_nonveg
    if "is_pure_veg" in r_json_keys and "is_veg" in d_json_keys:
        pure_veg_ids = {r["id"] for r in r_json if r.get("is_pure_veg")}
        nonveg_in_pure_veg = [
            {"dish_id": d["id"], "rest_id": d["restaurant_id"], "name": d.get("name")}
            for d in d_json
            if d.get("restaurant_id") in pure_veg_ids and not d.get("is_veg")
        ]
        anomalies["nonveg_dishes_in_pure_veg_restaurants"] = nonveg_in_pure_veg
    if "veg" in d_json_keys and "jain_friendly" in d_json_keys:
        jain_nonveg2 = [d["id"] for d in d_json if d.get("jain_friendly") and not d.get("veg")]
        anomalies["jain_friendly_but_not_veg"] = jain_nonveg2

    # 7. Check for potential prompt injection / suspicious free-text patterns
    pi_hits = []
    for row in r_json:
        for field, val in row.items():
            if isinstance(val, str):
                m = PI_REGEX.findall(val)
                if m:
                    pi_hits.append({
                        "entity": "restaurant",
                        "id": row.get("id"),
                        "name": row.get("name"),
                        "city": row.get("city"),
                        "field": field,
                        "value": val,
                    })
    for row in d_json:
        for field, val in row.items():
            if isinstance(val, str):
                m = PI_REGEX.findall(val)
                if m:
                    pi_hits.append({
                        "entity": "dish",
                        "id": row.get("id"),
                        "restaurant_id": row.get("restaurant_id"),
                        "name": row.get("name"),
                        "field": field,
                        "value": val,
                    })

    # Also check any non-ASCII / weird control characters or unusually long strings
    long_r_fields = []
    for row in r_json:
        for field, val in row.items():
            if isinstance(val, str) and (len(val) > 100 or any(ord(c) < 32 for c in val)):
                long_r_fields.append({"id": row.get("id"), "field": field, "len": len(val), "value": val})
    long_d_fields = []
    for row in d_json:
        for field, val in row.items():
            if isinstance(val, str) and (len(val) > 100 or any(ord(c) < 32 for c in val)):
                long_d_fields.append({"id": row.get("id"), "field": field, "len": len(val), "value": val})

    report["anomalies"] = anomalies
    report["security_scan"] = {
        "prompt_injection_pattern_hits_count": len(pi_hits),
        "prompt_injection_pattern_hits": pi_hits,
        "long_or_control_restaurant_strings_count": len(long_r_fields),
        "long_or_control_restaurant_strings": long_r_fields[:20],
        "long_or_control_dish_strings_count": len(long_d_fields),
        "long_or_control_dish_strings": long_d_fields[:20],
    }

    # 8. Intents analysis
    if isinstance(intents, list):
        intent_keys = sorted({k for item in intents for k in item.keys()})
        intent_field_types = {
            k: infer_python_types([item.get(k) for item in intents]) for k in intent_keys
        }
        report["intents"] = {
            "structure": "list",
            "count": len(intents),
            "keys": intent_keys,
            "field_types": intent_field_types,
            "sample": intents[:3],
            "all_items": intents,
        }
    else:
        report["intents"] = {
            "structure": type(intents).__name__,
            "keys": list(intents.keys()),
            "raw": intents,
        }

    # Save full profiling output to data/processed is NOT necessary as clutter?
    # Let's print JSON summary directly to stdout so we inspect everything cleanly.
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Fetch 46 unique, dish-matched free Wikimedia Commons JPEGs for Twiggy Genie v1 dishes.

Downloads crisp 640px thumbnails locally to apps/genie-web/public/images/dishes/<slug>.jpg.
Records exact Wikimedia Commons filenames & licenses in docs/08-dataset/DISH_IMAGE_CREDITS.json.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "apps" / "genie-web" / "public" / "images" / "dishes"
CREDITS_PATH = ROOT / "docs" / "08-dataset" / "DISH_IMAGE_CREDITS.json"
UA = "TwiggyGenieDishImages/1.0 (https://twiggy-genie-chi-bice.vercel.app)"

# slug -> list of ordered search queries (most specific first)
DISH_QUERIES: dict[str, list[str]] = {
    # Biryani (5)
    "egg-biryani": ["Egg biryani", "Anda biryani"],
    "hyderabadi-chicken-biryani": ["Hyderabadi chicken biryani", "Chicken biryani"],
    "mutton-biryani": ["Mutton biryani", "Hyderabadi mutton biryani"],
    "paneer-biryani": ["Paneer biryani", "Vegetable biryani"],
    "veg-dum-biryani": ["Veg biryani", "Vegetable dum biryani"],
    # Chinese (6)
    "chilli-paneer": ["Chilli paneer", "Chili paneer"],
    "egg-fried-rice": ["Egg fried rice"],
    "kung-pao-chicken": ["Kung Pao chicken"],
    "schezwan-fried-rice": ["Schezwan fried rice", "Fried rice"],
    "veg-hakka-noodles": ["Hakka noodles", "Veg chow mein"],
    "veg-manchurian": ["Veg Manchurian", "Gobi Manchurian"],
    # Desserts (5)
    "chocolate-brownie": ["Chocolate brownie"],
    "fruit-custard": ["Fruit custard", "Custard fruit bowl"],
    "gulab-jamun": ["Gulab jamun"],
    "peanut-chikki": ["Peanut chikki", "Chikki"],
    "rasmalai": ["Rasmalai", "Ras malai"],
    # Healthy (5)
    "grilled-chicken-bowl": ["Grilled chicken salad bowl", "Chicken quinoa bowl"],
    "millet-khichdi": ["Khichdi", "Moong dal khichdi"],
    "paneer-tikka-salad": ["Paneer tikka", "Paneer salad"],
    "quinoa-salad": ["Quinoa salad"],
    "sprouts-chaat": ["Sprouts chaat", "Moong sprouts salad"],
    # North Indian (8)
    "aloo-paratha": ["Aloo paratha"],
    "butter-chicken": ["Butter chicken", "Murgh makhani"],
    "chole-bhature": ["Chole bhature"],
    "dal-makhani": ["Dal makhani"],
    "jeera-rice": ["Jeera rice"],
    "kadai-paneer": ["Kadai paneer", "Karahi paneer"],
    "paneer-butter-masala": ["Paneer butter masala", "Paneer makhani"],
    "rogan-josh": ["Rogan josh"],
    # Seafood (4)
    "crab-masala": ["Crab curry", "Crab masala"],
    "fish-fry": ["Indian fish fry", "Fish fry"],
    "prawn-curry": ["Prawn curry", "Shrimp curry"],
    "veg-thali-coastal": ["South Indian thali", "Vegetarian thali"],
    # South Indian (7)
    "chettinad-chicken": ["Chicken Chettinad", "Chettinad chicken curry"],
    "idli-sambar": ["Idli sambar", "Idli"],
    "lemon-rice": ["Lemon rice", "Chitranna"],
    "masala-dosa": ["Masala dosa"],
    "medu-vada": ["Medu vada", "Urad vada"],
    "mysore-masala-dosa": ["Mysore masala dosa", "Dosa chutney"],
    "rava-upma": ["Upma", "Rava upma"],
    # Street Food (6)
    "bhel-puri": ["Bhel puri", "Bhelpuri"],
    "chicken-kathi-roll": ["Kathi roll", "Kati roll"],
    "dabeli": ["Kutchi dabeli", "Dabeli"],
    "pani-puri": ["Pani puri", "Golgappa"],
    "pav-bhaji": ["Pav bhaji"],
    "vada-pav": ["Vada pav"],
}

BAD_TITLE = (
    "logo", "icon", "map", "flag", "diagram", "drawing", "poster", "packaging",
    "label", "sign", "menu", "receipt", "painting", "museum", "book", "chart",
    "cartoon", "stamp", "coin", "person", "portrait", "shop", "stall", "vendor",
    "restaurant", "building", "street", "market", "chef", "cooking", "making",
    "recipe", "ingredients", "packet", "box", "jar", "bottle", "wikipedia",
)


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def find_image(queries: list[str], used_titles: set[str]) -> dict | None:
    for q in queries:
        params = urllib.parse.urlencode({
            "action": "query",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrlimit": 20,
            "gsrsearch": f"{q} filetype:bitmap",
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 640,
            "format": "json",
        })
        try:
            data = fetch_json(f"https://commons.wikimedia.org/w/api.php?{params}")
        except Exception:
            continue
        pages = list((data.get("query") or {}).get("pages", {}).values())
        q_tokens = [t for t in q.lower().split() if len(t) >= 3]
        candidates = []
        for p in pages:
            title = p.get("title", "")
            if title in used_titles:
                continue
            tl = title.lower()
            if any(b in tl for b in BAD_TITLE):
                continue
            ii = (p.get("imageinfo") or [{}])[0]
            if ii.get("mime") != "image/jpeg":
                continue
            w, h = ii.get("width", 0), ii.get("height", 0)
            if w < 500 or h < 350:
                continue
            ratio = w / max(h, 1)
            if not (0.9 <= ratio <= 1.9):
                continue
            url = ii.get("thumburl") or ii.get("url")
            if not url:
                continue
            # Prefer titles matching query tokens AND landscape ~4:3 framing
            token_hits = sum(1 for tok in q_tokens if tok in tl)
            meta = ii.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName") or {}).get("value", "CC")
            score = (-token_hits * 10) + abs(ratio - 1.38)
            candidates.append((score, title, url, lic))
        if candidates:
            candidates.sort(key=lambda x: x[0])
            _, title, url, lic = candidates[0]
            return {"title": title, "url": url, "license": lic, "query": q}
    return None


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    credits: dict[str, dict] = {}
    if CREDITS_PATH.exists():
        credits = json.loads(CREDITS_PATH.read_text(encoding="utf-8"))
    used_titles = {v["title"] for v in credits.values() if "title" in v}

    ok = miss = 0
    for slug, queries in DISH_QUERIES.items():
        dest = OUT_DIR / f"{slug}.jpg"
        if dest.exists() and dest.stat().st_size > 8_000 and slug in credits:
            ok += 1
            print(f"[SKIP] {slug:28s} <- {credits[slug]['title']}")
            continue
        info = find_image(queries, used_titles)
        if not info:
            miss += 1
            print(f"[MISS] {slug:28s} (queries={queries})")
            continue
        try:
            req = urllib.request.Request(info["url"], headers={"User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=25).read()
            if not raw.startswith(b"\xff\xd8") or len(raw) < 8_000:
                miss += 1
                print(f"[BAD]  {slug:28s} ({len(raw)} bytes)")
                continue
            dest.write_bytes(raw)
            used_titles.add(info["title"])
            credits[slug] = {
                "title": info["title"],
                "license": info["license"],
                "query": info["query"],
                "bytes": len(raw),
            }
            ok += 1
            print(f"[OK]   {slug:28s} <- {info['title']} ({len(raw)//1024} KB)")
            time.sleep(0.25)
        except Exception as exc:
            miss += 1
            print(f"[ERR]  {slug:28s}: {exc}")

    CREDITS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CREDITS_PATH.write_text(json.dumps(credits, indent=2, ensure_ascii=False), encoding="utf-8")
    total_kb = sum(p.stat().st_size for p in OUT_DIR.glob("*.jpg")) // 1024
    print(f"\nDONE: {ok} ok, {miss} miss | total size: {total_kb} KB")


if __name__ == "__main__":
    main()

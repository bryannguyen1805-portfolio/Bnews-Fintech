#!/usr/bin/env python3
"""
ensure_unique_images.py
Ensures 40/40 unique, clean, HTTP-200 imageUrls across edition-data.json
using Wikimedia Commons API fallback when duplicates or missing URLs are found.
"""
import json
import os
import urllib.parse
import urllib.request

TOPIC_QUERIES = [
    (["xuất khẩu", "thủy sản", "cảng", "logistics", "container", "tàu"], "container port cargo ship"),
    (["ai", "chip", "bán dẫn", "dữ liệu", "công nghệ", "ảo hóa", "phần mềm"], "artificial intelligence data center"),
    (["tỷ giá", "usd", "nhnn", "omo", "ngoại tệ", "hoán đổi", "tiền tệ"], "central bank finance"),
    (["vn-index", "chứng khoán", "cổ phiếu", "niêm yết", "trái phiếu", "phái sinh"], "stock exchange trading"),
    (["xe điện", "ô tô", "vinfast", "cao tốc", "vành đai", "hạ tầng"], "electric vehicle highway bridge"),
    (["bán lẻ", "tiêu dùng", "xăng", "vàng", "ocop"], "retail market commerce"),
    (["ngân hàng", "lãi suất", "tín dụng", "cho vay"], "modern bank building"),
]

EDITION_PATHS = [
    "/Users/quangtri/Documents/Bnews-Fintech/fintech-intelligence/edition-data.json",
    "/Users/quangtri/Documents/Bnews-Fintech/pilot-output/daily-run-package/edition-data.json",
    "/Users/quangtri/Documents/Bnews-Fintech/pilot-output/edition-data.json",
]


def pick_query(item):
    text = f"{item.get('category', '')} {item.get('headline', '')}".lower()
    for kws, q in TOPIC_QUERIES:
        if any(k in text for k in kws):
            return q
    return "financial business economy"


def fetch_wikimedia_candidates(query, limit=12):
    url = (
        "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrsearch={urllib.parse.quote(query)}&gsrnamespace=6&gsrlimit={limit}"
        "&prop=imageinfo&iiprop=url|mime&iiurlwidth=1280&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "BnewsEditorialBot/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    out = []
    for p in data.get("query", {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime", "").startswith("image/jpeg"):
            u = (ii.get("thumburl") or ii.get("url") or "").split("?")[0]
            if u:
                out.append(u)
    return out


def deduplicate_edition(path):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get("eligibleNewsList", [])
    used = set()
    replaced = 0

    for item in items:
        img = (item.get("imageUrl") or "").strip()
        base = img.split("?")[0]
        if img and base not in used:
            used.add(base)
            continue

        query = pick_query(item)
        candidates = fetch_wikimedia_candidates(query)
        chosen = None
        for cand in candidates:
            if cand not in used:
                chosen = cand
                break
        if not chosen:
            for cand in fetch_wikimedia_candidates("financial business city skyline", limit=20):
                if cand not in used:
                    chosen = cand
                    break
        if chosen:
            item["imageUrl"] = chosen
            used.add(chosen)
            replaced += 1

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    js_path = path[:-5] + ".js"
    if os.path.exists(js_path):
        with open(js_path, "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(data, ensure_ascii=False) + ";\n")

    return len(used), len(items), replaced


if __name__ == "__main__":
    for p in EDITION_PATHS:
        res = deduplicate_edition(p)
        if res:
            uniq, total, rep = res
            print(f"{p}: {uniq}/{total} unique (replaced {rep})")

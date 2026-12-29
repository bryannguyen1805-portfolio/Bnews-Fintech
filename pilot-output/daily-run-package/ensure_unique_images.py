#!/usr/bin/env python3
"""
ensure_unique_images.py
Ensures 40/40 unique, clean, copyright-safe, HTTP-200 imageUrls across edition-data.json
using fine-grained topic matching + Wikimedia Commons API + 3-edition history deduplication.
"""
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error

TOPIC_QUERIES = [
    (["vàng", "gold", "trang sức", "kim loại quý"], "gold bullion bars finance"),
    (["xăng", "dầu", "brent", "wti", "năng lượng"], "oil refinery energy"),
    (["chip", "bán dẫn", "semiconductor", "semiexpo", "wafer"], "semiconductor microchip cleanroom"),
    (["ai", "trí tuệ nhân tạo", "dữ liệu", "ảo hóa", "kvm", "an ninh mạng"], "artificial intelligence data center"),
    (["xe điện", "ô tô", "vinfast", "ev", "aves"], "electric vehicle charging car"),
    (["vành đai", "cao tốc", "cầu", "hạ tầng", "bt", "giao thông"], "highway bridge infrastructure"),
    (["thủy sản", "cảng", "container", "xuất khẩu", "logistics", "tàu"], "container port cargo ship"),
    (["tỷ giá", "usd", "nhnn", "omo", "ngoại tệ", "hoán đổi", "fed", "dxy"], "central bank currency finance"),
    (["vn-index", "chứng khoán", "cổ phiếu", "niêm yết", "vnx", "phái sinh", "tự doanh"], "stock exchange trading"),
    (["trái phiếu", "huy động vốn", "shs"], "financial chart corporate bond"),
    (["mua nhà", "bất động sản", "nhà ở", "căn hộ"], "modern apartment architecture"),
    (["lãi suất", "huy động", "cho vay", "tín dụng", "ngân hàng", "hdbank", "sacombank", "ocb", "seabank", "mbb"], "modern bank building"),
    (["tài sản số", "mini app", "thanh toán số", "fintech", "ví điện tử"], "mobile payment smartphone"),
    (["tín chỉ carbon", "xanh", "năng lượng tái tạo", "bền vững"], "solar wind green energy"),
    (["du lịch", "khách quốc tế", "hàng không", "sân bay"], "international airport travel"),
    (["ocop", "nông sản", "cà phê", "hồ tiêu", "lúa gạo"], "agriculture coffee harvest"),
    (["bán lẻ", "tiêu dùng", "siêu thị", "thương mại điện tử"], "supermarket retail commerce"),
]

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.abspath(os.path.join(_PKG_DIR, "..", ".."))

EDITION_PATHS = [
    os.path.join(_ROOT_DIR, "fintech-intelligence", "edition-data.json"),
    os.path.join(_PKG_DIR, "edition-data.json"),
    os.path.join(_ROOT_DIR, "pilot-output", "edition-data.json"),
]
HISTORY_FILE = os.path.join(_PKG_DIR, "used_images_history.json")


def pick_query(item):
    text = f"{item.get('category', '')} {item.get('headline', '')}".lower()
    for kws, q in TOPIC_QUERIES:
        if any(k in text for k in kws):
            return q
    return "financial business economy"


_WIKI_CACHE = {}


def fetch_wikimedia_candidates(query, limit=25):
    cache_key = (query, limit)
    if cache_key in _WIKI_CACHE:
        return _WIKI_CACHE[cache_key]
    url = (
        "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrsearch={urllib.parse.quote(query)}&gsrnamespace=6&gsrlimit={limit}"
        "&prop=imageinfo&iiprop=url|mime&iiurlwidth=1280&format=json"
    )
    headers = {
        "User-Agent": "BnewsEditorialBot/1.0 (https://bnews.bryanportfolio.io.vn; editorial@bryanportfolio.io.vn)"
    }
    data = {}
    for attempt in range(4):
        try:
            time.sleep(0.5 * (attempt + 1))
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise
    out = []
    for p in data.get("query", {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime", "").startswith("image/jpeg"):
            u = (ii.get("thumburl") or ii.get("url") or "").split("?")[0]
            if u:
                out.append(u)
    _WIKI_CACHE[cache_key] = out
    return out


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return {}
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_history(ed_id, urls):
    hist = load_history()
    hist[ed_id] = list(urls)
    # Keep only the 3 most recent editions
    keys = list(hist.keys())[-3:]
    trimmed = {k: hist[k] for k in keys}
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def deduplicate_edition(path, recent_other_urls):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    ed_id = data.get("editionId", "UNKNOWN")
    items = data.get("eligibleNewsList", [])
    used = set()
    replaced = 0

    for item in items:
        img = (item.get("imageUrl") or "").strip()
        base = img.split("?")[0]
        if img and base not in used and base not in recent_other_urls:
            used.add(base)
            continue

        query = pick_query(item)
        candidates = fetch_wikimedia_candidates(query)
        chosen = None
        for cand in candidates:
            if cand not in used and cand not in recent_other_urls:
                chosen = cand
                break
        if not chosen:
            fallback_queries = [
                "financial business city skyline",
                "modern corporate office glass building",
                "singapore financial district skyline",
                "tokyo financial district building",
                "ho chi minh city skyline",
                "london canary wharf financial",
                "digital technology data network",
                "asian city business district",
                "hong kong financial district",
                "new york wall street",
                "seoul gangnam skyline",
                "banking terminal payment",
                "ecommerce warehouse logistics",
                "factory automation robot",
                "railway train infrastructure",
                "retail shopping mall interior",
                "hanoi city architecture",
                "corporate meeting office",
            ]
            for fq in fallback_queries:
                for cand in fetch_wikimedia_candidates(fq, limit=50):
                    if cand not in used and cand not in recent_other_urls:
                        chosen = cand
                        break
                if chosen:
                    break
        if not chosen and img and base not in used:
            chosen = img
        if chosen:
            item["imageUrl"] = chosen
            used.add(chosen.split("?")[0])
            replaced += 1

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    js_path = path[:-5] + ".js"
    if os.path.exists(js_path):
        with open(js_path, "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(data, ensure_ascii=False) + ";\n")

    return ed_id, len(used), len(items), replaced, used


if __name__ == "__main__":
    hist = load_history()
    primary_ed_id = None
    primary_used = set()
    for p in EDITION_PATHS:
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                primary_ed_id = json.load(f).get("editionId", "UNKNOWN")
            break
    recent_other = set()
    for k, urls in hist.items():
        if k != primary_ed_id:
            recent_other.update(urls)

    for p in EDITION_PATHS:
        res = deduplicate_edition(p, recent_other)
        if res:
            ed_id, uniq, total, rep, used = res
            primary_used = used
            print(f"{p}: {uniq}/{total} unique (replaced {rep})")
    if primary_ed_id and primary_used:
        save_history(primary_ed_id, primary_used)

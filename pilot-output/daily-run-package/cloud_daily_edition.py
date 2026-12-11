#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cloud_daily_edition.py
Autonomous 24/7 Cloud Daily Edition Runner for Bnews-Fintech (GitHub Actions / Headless).
Runs DailyNewsCollector -> Gemini 2.5 Flash Editorial Synthesis -> 40/40 Unique Images -> HTML/Newsletter Sync.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7))
PKG_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(PKG_DIR, "..", ".."))
sys.path.insert(0, PKG_DIR)

from daily_news_collector_v3 import DailyNewsCollector
import ensure_unique_images

TARGET_DIRS = [
    os.path.join(ROOT_DIR, "fintech-intelligence"),
    os.path.join(ROOT_DIR, "pilot-output"),
    PKG_DIR,
]

VN_DAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def call_gemini(prompt: str, api_key: str, temperature: float = 0.25) -> dict:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    raw_text = res["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw_text)


def enrich_articles_batch(batch: list, api_key: str, ed_date_str: str) -> dict:
    compact = [
        {
            "eventId": a["eventId"],
            "category": a.get("category", ""),
            "publisher": a.get("publisher", ""),
            "headline": a.get("headline", ""),
            "summary": a.get("summary", ""),
            "bodyText": (a.get("bodyText") or "")[:2400],
        }
        for a in batch
    ]
    prompt = f"""Bạn là Ban Biên tập Bnews FinTech ({ed_date_str}).
Hãy biên tập JSON cho {len(compact)} bài báo dưới đây từ dữ liệu gốc `bodyText` (TUYỆT ĐỐI không bịa số liệu ngoài bài):
Trả về JSON object dạng {{"articles": [ ... ]}} với mỗi phần tử gồm:
- "eventId": giữ nguyên mã
- "paraphrasedHeadline": tiêu đề viết lại 100% súc tích, chuyên nghiệp báo chí tài chính
- "summary": 2 câu tóm tắt đắt giá
- "briefingContext": (Mục 01 · Bối cảnh) 3-4 câu (~60-90 chữ)
- "briefingFacts": (Mục 02 · Dữ kiện & Con số) 3-4 câu (~60-90 chữ, giữ nguyên số liệu gốc)
- "briefingPerspective": (Mục 03 · Tác động thị trường) 3-4 câu (~60-90 chữ)
- "briefingImplication": (Mục 04 · Hàm ý doanh nghiệp/B2B) 3-4 câu (~60-90 chữ)

Dữ liệu đầu vào:
{json.dumps(compact, ensure_ascii=False)}"""
    out = call_gemini(prompt, api_key)
    return {item["eventId"]: item for item in out.get("articles", []) if item.get("eventId")}


def generate_cover_and_pulse(articles: list, prev_pulse: list, api_key: str, now_vn: datetime) -> dict:
    brief_list = [
        {
            "eventId": a["eventId"],
            "category": a.get("category", ""),
            "headline": a.get("headline", ""),
            "summary": a.get("summary", ""),
            "publisher": a.get("publisher", ""),
        }
        for a in articles
    ]
    date_disp = f"{VN_DAYS[now_vn.weekday()]}, {now_vn.strftime('%d/%m/%Y')}"
    prompt = f"""Bạn là Tổng Biên tập Bnews FinTech ngày {date_disp}.
Từ 40 bài báo hôm nay và Market Pulse tham chiếu gần nhất, hãy trả về JSON gồm:
1. "leadEventId": chọn eventId của 1 bài đinh trang nhất quan trọng nhất về vĩ mô/ngân hàng/tài chính.
2. "editorialHeadline": tiêu đề trang nhất súc tích, sắc nét.
3. "editorialSubheadline": sapo 1-2 câu.
4. "dek": đoạn mở 1 câu đắt giá.
5. "executiveSummary": tóm tắt điều hành 4-5 câu từ bài đinh.
6. "editorialSynthesis": BẮT BUỘC đúng định dạng 4 mạch chuyển động của cả 40 tin, phân cách bằng dấu chấm phẩy `; ` và KHÔNG dùng dấu `;` bên trong từng mạch:
   "Bốn chuyển động trọng tâm phiên {now_vn.strftime('%d/%m/%Y')} từ 40 tin xác minh: (1) Tiêu đề mạch 1: Nội dung mạch 1; (2) Tiêu đề mạch 2: Nội dung mạch 2; (3) Tiêu đề mạch 3: Nội dung mạch 3; (4) Tiêu đề mạch 4: Nội dung mạch 4."
7. "marketPulseSnapshot": mảng 4 object đúng cấu trúc của prevPulse (`USD/VND`, `Lãi suất 12T`, `VN-Index`, `Khách QT`) cập nhật số liệu mới nhất xuất hiện trong 40 bài hôm nay (nếu chỉ số nào không có số mới trong bài hôm nay thì giữ số gần nhất nhưng ghi rõ nguồn/ngày tham chiếu).

prevPulse tham chiếu:
{json.dumps(prev_pulse, ensure_ascii=False)}

Danh sách 40 bài hôm nay:
{json.dumps(brief_list, ensure_ascii=False)}"""
    return call_gemini(prompt, api_key)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("❌ Missing GEMINI_API_KEY environment variable.")
        sys.exit(1)

    now_vn = datetime.now(VN_TZ)
    ed_id = f"ED-{now_vn.strftime('%Y%m%d')}-D01"
    ed_date_iso = now_vn.strftime("%Y-%m-%d")

    primary_json = os.path.join(ROOT_DIR, "fintech-intelligence", "edition-data.json")
    with open(primary_json, "r", encoding="utf-8") as f:
        prev_data = json.load(f)

    if prev_data.get("editionId") == ed_id and not args.force:
        print(f"ℹ️ Edition {ed_id} already exists. Skipping (use --force to regenerate).")
        return

    prev_num_m = re.search(r"(\d+)", str(prev_data.get("editionNumber", "54")))
    next_num = int(prev_num_m.group(1)) + 1 if prev_num_m else 55
    ed_num_str = f"Ấn bản số {next_num}"
    print(f"🚀 Generating {ed_num_str} ({ed_id}) for {ed_date_iso}...")

    collector = DailyNewsCollector(
        raw_evidence_dir=os.path.join(PKG_DIR, "raw_evidence_store"),
        run_timestamp=now_vn.isoformat(),
    )
    status_disc, raw_candidates = collector.discover_live_candidates(max_articles=260)
    print(f"📡 Discovery: {status_disc}, raw_candidates={len(raw_candidates)}")
    status_proc, pool_res = collector.process_candidate_pool(raw_candidates)
    selected = pool_res.get("selectedCandidates", [])
    print(f"✅ Pool status: {status_proc}, selected={len(selected)}")

    if len(selected) < 40:
        print(f"⚠️ Only {len(selected)}/40 articles collected; aborting.")
        sys.exit(1)

    # Normalize eventId sequentially for today
    for idx, art in enumerate(selected, start=1):
        art["eventId"] = f"EVT-{now_vn.strftime('%Y%m%d')}-{idx:02d}"

    # Enrich 40 articles in 4 batches of 10
    enriched_map = {}
    for start in range(0, len(selected), 10):
        batch = selected[start : start + 10]
        print(f"✍️ Enriching articles {start + 1}..{start + len(batch)} via Gemini...")
        enriched_map.update(enrich_articles_batch(batch, api_key, ed_date_iso))

    for art in selected:
        enr = enriched_map.get(art["eventId"], {})
        if enr.get("paraphrasedHeadline"):
            art["headline"] = enr["paraphrasedHeadline"]
            art["title"] = enr["paraphrasedHeadline"]
        else:
            art["title"] = art.get("headline", "")
        for fld in ("summary", "briefingContext", "briefingFacts", "briefingPerspective", "briefingImplication"):
            if enr.get(fld):
                art[fld] = enr[fld]

    # Generate Cover Story + 4-point Synthesis + Market Pulse
    print("📰 Generating Cover Story, 4-point synthesis & Market Pulse...")
    meta = generate_cover_and_pulse(selected, prev_data.get("marketPulseSnapshot", []), api_key, now_vn)

    lead_id = meta.get("leadEventId") or selected[0]["eventId"]
    lead_art = next((a for a in selected if a["eventId"] == lead_id), selected[0])

    synth = meta.get("editorialSynthesis", "")
    # Validate 4-point format
    cleaned = re.sub(r"^Toàn cảnh phiên[^:]*:\s*", "", synth, flags=re.I).strip()
    matches = re.findall(r"\(\d\)\s*[^;]+(?:;|$)", cleaned)
    if len(matches) < 4:
        print(f"⚠️ Synthesis returned {len(matches)} points, falling back to safe 4-point format.")
        synth = (
            f"Bốn chuyển động trọng tâm phiên {now_vn.strftime('%d/%m/%Y')} từ 40 tin xác minh: "
            f"(1) Điều hành tiền tệ & Tỷ giá: {selected[0].get('headline', '')}; "
            f"(2) Ngân hàng & Tín dụng: {selected[7].get('headline', '')}; "
            f"(3) Thị trường vốn & Doanh nghiệp: {selected[14].get('headline', '')}; "
            f"(4) Kinh tế thực & Tiêu dùng: {selected[28].get('headline', '')}."
        )

    new_data = dict(prev_data)
    new_data["editionId"] = ed_id
    new_data["editionDate"] = ed_date_iso
    new_data["dayOfWeek"] = VN_DAYS[now_vn.weekday()]
    new_data["editionNumber"] = ed_num_str
    new_data["generatedAt"] = now_vn.isoformat()
    new_data["editionCutoffAt"] = now_vn.isoformat()
    new_data["eligibleNewsList"] = selected
    if isinstance(meta.get("marketPulseSnapshot"), list) and len(meta["marketPulseSnapshot"]) == 4:
        new_data["marketPulseSnapshot"] = meta["marketPulseSnapshot"]

    es = dict(prev_data.get("editorialSections", {}))
    es["sec01_masthead"] = dict(es.get("sec01_masthead", {}))
    es["sec01_masthead"]["editionDateDisplay"] = f"{VN_DAYS[now_vn.weekday()]}, {now_vn.strftime('%d/%m/%Y')}"

    cs = dict(es.get("sec02_coverStory", {}))
    cs["editorialHeadline"] = meta.get("editorialHeadline") or lead_art["headline"]
    cs["editorialSubheadline"] = meta.get("editorialSubheadline") or lead_art.get("summary", "")
    cs["dek"] = meta.get("dek") or lead_art.get("summary", "")
    cs["executiveSummary"] = meta.get("executiveSummary") or lead_art.get("briefingContext", "")
    cs["editorialSynthesis"] = synth
    cs["leadArticle"] = {
        "eventId": lead_art["eventId"],
        "title": lead_art["headline"],
        "publisher": lead_art.get("publisher", ""),
        "canonicalUrl": lead_art.get("canonicalUrl", ""),
        "publishedAt": lead_art.get("publishedAt", ""),
    }
    es["sec02_coverStory"] = cs
    new_data["editorialSections"] = es

    # Write JSON & JS to all 3 target directories
    for d_dir in TARGET_DIRS:
        if not os.path.isdir(d_dir):
            continue
        jp = os.path.join(d_dir, "edition-data.json")
        jsp = os.path.join(d_dir, "edition-data.js")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(new_data, f, ensure_ascii=False, indent=2)
        with open(jsp, "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(new_data, ensure_ascii=False) + ";\n")

        # Update edition badges in index.html & magspread-preview.html
        for html_name in ("index.html", "magspread-preview.html"):
            hp = os.path.join(d_dir, html_name)
            if os.path.exists(hp):
                with open(hp, "r", encoding="utf-8") as f:
                    ht = f.read()
                ht = re.sub(r'data-edition-id="[^"]+"', f'data-edition-id="{ed_id}"', ht)
                ht = re.sub(r'(<span[^>]*id="v4EditionLabel"[^>]*>)[^<]+(</span>)', rf'\g<1>{ed_num_str}\g<2>', ht)
                ht = re.sub(r'(<span[^>]*id="v4DrawerEditionBadge"[^>]*>)[^<]+(</span>)', rf'\g<1>{ed_num_str}\g<2>', ht)
                with open(hp, "w", encoding="utf-8") as f:
                    f.write(ht)

    # Enforce 40/40 unique clean images
    hist = ensure_unique_images.load_history()
    recent_other = {u for k, urls in hist.items() if k != ed_id for u in urls}
    primary_used = set()
    for p in ensure_unique_images.EDITION_PATHS:
        res = ensure_unique_images.deduplicate_edition(p, recent_other)
        if res:
            primary_used = res[4]
            print(f"🖼 {p}: {res[1]}/{res[2]} unique (replaced {res[3]})")
    if primary_used:
        ensure_unique_images.save_history(ed_id, primary_used)

    # Sync Newsletter V4.0
    import subprocess
    nl_script = os.path.join(ROOT_DIR, "generate_daily_newsletter_email.py")
    if os.path.exists(nl_script):
        subprocess.run([sys.executable, nl_script], check=True)

    # Auto-sync EVIDENCE_INDEX.json & logs/content-quality-audit.json
    import sync_edition_audit
    sync_edition_audit.sync_all(ROOT_DIR)

    print(f"🎉 Completed Cloud Daily Edition {ed_num_str} ({ed_id})!")


if __name__ == "__main__":
    main()

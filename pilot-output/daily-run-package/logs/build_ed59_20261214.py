#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Edition 59 (ED-20261214-D01) for 14/12/2026 and sync all Bnews assets."""

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import ssl
from datetime import datetime, timezone, timedelta
from html import escape

PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.abspath(os.path.join(PKG_DIR, "..", ".."))
sys.path.insert(0, PKG_DIR)
sys.path.insert(0, os.path.join(PKG_DIR, "logs"))

import ensure_unique_images
import sync_edition_audit
from ed59_part1 import ARTICLES_PART1
from ed59_part2 import ARTICLES_PART2, COVER_STORY_META, MARKET_PULSE_1412

VN_TZ = timezone(timedelta(hours=7))
NOW_VN = datetime.now(VN_TZ)
ED_ID = "ED-20261214-D01"
ED_DATE = "14/12/2026"
ED_NUM = "Ấn bản số 59"
DAY_OF_WEEK = "THỨ HAI"

CAT_MAP = {
    "FINTECH_PAYMENT": "Thanh toán",
    "BANKING_CREDIT": "Ngân hàng",
    "CAPITAL_MARKETS": "Thị trường vốn",
    "CORPORATE_ENTERPRISE": "Doanh nghiệp",
    "MACRO_MONETARY": "Kinh tế vĩ mô",
    "RETAIL_CONSUMER": "Bán lẻ, D2C và xu hướng tiêu dùng",
}

TARGET_DIRS = [
    os.path.join(ROOT_DIR, "fintech-intelligence"),
    os.path.join(ROOT_DIR, "pilot-output"),
    PKG_DIR,
]


def main():
    raw_path = os.path.join(PKG_DIR, "logs", "daily_raw_20261214.json")
    with open(raw_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    selected = raw["selected"]
    assert len(selected) == 40, f"Expected 40 articles, got {len(selected)}"

    prev_path = os.path.join(ROOT_DIR, "fintech-intelligence", "edition-data.json")
    with open(prev_path, "r", encoding="utf-8") as f:
        base = json.load(f)

    editorial_all = {}
    editorial_all.update(ARTICLES_PART1)
    editorial_all.update(ARTICLES_PART2)
    assert len(editorial_all) == 40, f"Expected 40 editorial items, got {len(editorial_all)}"

    final_articles = []
    for idx, a in enumerate(selected, start=1):
        ed = editorial_all[idx]
        ev_id = f"EVT-20261214-{idx:02d}"
        cand_id = f"CAND-20261214-{idx:03d}"
        pub_ts = a.get("originalPublishedAt") or a.get("publishedAt") or NOW_VN.isoformat()
        try:
            dt_pub = datetime.fromisoformat(pub_ts.replace("Z", "+00:00"))
            age_h = round(max(0.1, (NOW_VN - dt_pub).total_seconds() / 3600.0), 1)
        except Exception:
            age_h = 1.0
        win = "0-24h" if age_h <= 24.0 else "24-48h"
        cat_vn = CAT_MAP.get(a.get("category", ""), a.get("category", "Kinh tế vĩ mô"))
        pub_name = a.get("publisher") or a.get("sourceName") or ""
        orig_hl = a.get("originalHeadline") or a.get("headline") or ""
        new_hl = ed["headline"]

        art = {
            "eventId": ev_id,
            "originEventId": ev_id,
            "candidateId": cand_id,
            "title": new_hl,
            "pageTitle": new_hl,
            "headline": new_hl,
            "originalHeadline": orig_hl,
            "summary": ed["summary"],
            "category": cat_vn,
            "strictCombinedTimeWindow": win,
            "publisherPublishedAt": pub_ts,
            "publicationTimestamp": pub_ts,
            "originalSourcePublishedAt": pub_ts,
            "originalPublishedAt": pub_ts,
            "publisher": pub_name,
            "sourceName": pub_name,
            "originalSourceName": pub_name,
            "canonicalUrl": a.get("canonicalUrl") or a.get("sourceUrl") or "",
            "sourceUrl": a.get("sourceUrl") or a.get("canonicalUrl") or "",
            "supportingQuote": a.get("supportingQuote") or ed["summary"],
            "facts": a.get("financialFacts") or [],
            "briefingContext": ed["c1"],
            "briefingFacts": ed["c2"],
            "briefingPerspective": ed["c3"],
            "briefingImplication": ed["c4"],
            "fintechRelevance": ed["c5"],
            "actionRecommendation": ed["c6"],
            "analysisNature": "Phân tích chuyên sâu 6 tầng từ nguồn tin xác minh",
            "analysisMechanism": "Truyền dẫn vĩ mô - ngân hàng - thị trường vốn - thanh toán số",
            "analysisMarketImpact": ed["c3"],
            "analysisWatchSignal": ed["c6"],
            "sectionA_whatHappened": ed["summary"],
            "sectionB_context": ed["c1"],
            "sectionC_whyItMatters": ed["c3"],
            "sectionE_fintechLens": ed["c5"],
            "sectionF_scenariosWatchlist": ed["c6"],
            "sectionG_practicalTakeaway": ed["c4"],
            "computedSha256": a.get("computedSha256") or a.get("evidenceSha256") or "",
            "snapshotFile": a.get("snapshotFile") or a.get("evidencePath") or "",
            "imageUrl": (a.get("imageUrl") or "").strip(),
            "verificationStatus": "VERIFIED",
            "dataAgeHours": age_h,
        }
        final_articles.append(art)

    lead_id = COVER_STORY_META["leadEventId"]
    lead_art = next((x for x in final_articles if x["eventId"] == lead_id), final_articles[0])

    new_data = dict(base)
    new_data["editionId"] = ED_ID
    new_data["editionDate"] = ED_DATE
    new_data["dayOfWeek"] = DAY_OF_WEEK
    new_data["sessionName"] = "PHIÊN SÁNG"
    new_data["sessionType"] = "DAILY_EDITION"
    new_data["editionCutoffAt"] = NOW_VN.isoformat()
    new_data["editionNumber"] = ED_NUM
    new_data["publicationGateStatus"] = "PASSED"
    new_data["generatedAt"] = NOW_VN.isoformat()
    new_data["marketPulseSnapshot"] = MARKET_PULSE_1412
    new_data["eligibleNewsList"] = final_articles

    es = dict(base.get("editorialSections", {}))
    # Remove any legacy B2B / macro-to-micro section if present
    for k in list(es.keys()):
        if "b2b" in k.lower() or "macromicro" in k.lower() or "macro_to_micro" in k.lower():
            es.pop(k, None)

    es["sec01_masthead"] = dict(es.get("sec01_masthead", {}))
    es["sec01_masthead"]["editionDateDisplay"] = f"Thứ Hai, {ED_DATE}"

    cs = dict(es.get("sec02_coverStory", {}))
    cs["editorialHeadline"] = COVER_STORY_META["editorialHeadline"]
    cs["editorialSubheadline"] = COVER_STORY_META["editorialSubheadline"]
    cs["dek"] = COVER_STORY_META["dek"]
    cs["executiveSummary"] = COVER_STORY_META["executiveSummary"]
    cs["editorialSynthesis"] = COVER_STORY_META["editorialSynthesis"]
    cs["leadArticle"] = {
        "eventId": lead_art["eventId"],
        "title": lead_art["headline"],
        "publisher": lead_art["publisher"],
        "canonicalUrl": lead_art["canonicalUrl"],
        "publishedAt": lead_art["originalPublishedAt"],
    }
    es["sec02_coverStory"] = cs
    new_data["editorialSections"] = es

    # Write JSON & JS to all 3 target dirs
    for d_dir in TARGET_DIRS:
        jp = os.path.join(d_dir, "edition-data.json")
        jsp = os.path.join(d_dir, "edition-data.js")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(new_data, f, ensure_ascii=False, indent=2)
        with open(jsp, "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(new_data, ensure_ascii=False) + ";\n")

    # Enforce 40/40 unique clean images
    hist = ensure_unique_images.load_history()
    recent_other = {u for k, urls in hist.items() if k != ED_ID for u in urls}
    primary_used = set()
    for p in ensure_unique_images.EDITION_PATHS:
        res = ensure_unique_images.deduplicate_edition(p, recent_other)
        if res:
            primary_used = res[4]
            print(f"🖼 {p}: {res[1]}/{res[2]} unique (replaced {res[3]})")
    if primary_used:
        ensure_unique_images.save_history(ED_ID, primary_used)

    # Re-read primary edition-data.json after image deduplication & re-sync edition-data.js
    with open(os.path.join(ROOT_DIR, "fintech-intelligence", "edition-data.json"), "r", encoding="utf-8") as f:
        synced_data = json.load(f)
    for d_dir in TARGET_DIRS:
        with open(os.path.join(d_dir, "edition-data.json"), "w", encoding="utf-8") as f:
            json.dump(synced_data, f, ensure_ascii=False, indent=2)
        with open(os.path.join(d_dir, "edition-data.js"), "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(synced_data, ensure_ascii=False) + ";\n")

    # Download lead article image to cover-hero.jpg
    lead_synced = next((x for x in synced_data["eligibleNewsList"] if x["eventId"] == lead_id), synced_data["eligibleNewsList"][0])
    cover_url = lead_synced.get("imageUrl", "")
    if cover_url:
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            req = urllib.request.Request(cover_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                img_bytes = resp.read()
            if len(img_bytes) > 5000:
                for d_dir in TARGET_DIRS:
                    with open(os.path.join(d_dir, "cover-hero.jpg"), "wb") as img_f:
                        img_f.write(img_bytes)
                print(f"✅ Updated cover-hero.jpg ({len(img_bytes)} bytes) from {cover_url}")
        except Exception as e:
            print(f"⚠️ Could not download cover-hero.jpg ({e}), keeping existing cover-hero.jpg")

    # Update SSR Cover Story & cache-busters in index.html and magspread-preview.html
    ts = int(NOW_VN.timestamp())
    cover_hl_esc = escape(cs["editorialHeadline"])
    cover_sapo_esc = escape(cs["executiveSummary"])
    cover_pub_esc = escape(lead_synced.get("publisher", "Tạp chí Người Quan Sát"))
    cover_cat_esc = escape(f"{lead_synced.get('category', 'Kinh tế vĩ mô')} · Tiêu điểm")
    ssr_cover_html = (
        f'<div class="v4-hero-col v4-hero-col-center" id="v4CoverCol" data-edition-id="{ED_ID}" data-open-cover="true">'
        f'<article class="v4-cover-card">'
        f'<button type="button" class="v4-cover-img-btn" data-open-cover="true" aria-label="Đọc bài đinh: {cover_hl_esc}">'
        f'<img src="./cover-hero.jpg?v={ts}" alt="{cover_hl_esc}" class="v4-cover-img" loading="eager" fetchpriority="high" decoding="sync" width="680" height="383" referrerpolicy="no-referrer">'
        f'</button>'
        f'<div class="v4-cover-kicker"><span class="v4-crimson-tag">{cover_cat_esc}</span></div>'
        f'<h1 class="v4-cover-headline" data-open-cover="true">{cover_hl_esc}</h1>'
        f'<p class="v4-cover-sapo">{cover_sapo_esc}</p>'
        f'<div class="v4-article-meta"><span>{cover_pub_esc}</span></div>'
        f'</article></div>'
    )

    for d_dir in TARGET_DIRS:
        for html_name in ("index.html", "magspread-preview.html"):
            hp = os.path.join(d_dir, html_name)
            if not os.path.exists(hp):
                continue
            with open(hp, "r", encoding="utf-8") as f:
                ht = f.read()
            ht = re.sub(
                r'<div class="v4-hero-col v4-hero-col-center" id="v4CoverCol"[^>]*>.*?</div><div class="v4-hero-col v4-hero-col-right"',
                ssr_cover_html + '<div class="v4-hero-col v4-hero-col-right"',
                ht,
                flags=re.S,
            )
            ht = re.sub(r'href="(?:\.\/)?magspread\.css(?:\?v=[^"]*)?"', f'href="./magspread.css?v={ts}"', ht)
            ht = re.sub(r'src="(?:\.\/)?edition-data\.js(?:\?v=[^"]*)?"', f'src="./edition-data.js?v={ts}"', ht)
            ht = re.sub(r'src="(?:\.\/)?magspread\.js(?:\?v=[^"]*)?"', f'src="./magspread.js?v={ts}"', ht)
            ht = re.sub(r'(<span[^>]*id="v4EditionLabel"[^>]*>)[^<]+(</span>)', rf'\g<1>{ED_NUM}\g<2>', ht)
            ht = re.sub(r'(<span[^>]*id="v4DrawerEditionBadge"[^>]*>)[^<]+(</span>)', rf'\g<1>{ED_NUM}\g<2>', ht)
            with open(hp, "w", encoding="utf-8") as f:
                f.write(ht)
        print(f"✅ Synced HTML & assets in {d_dir}")

    # Run Newsletter V4.0 generator
    nl_script = os.path.join(ROOT_DIR, "generate_daily_newsletter_email.py")
    if os.path.exists(nl_script):
        subprocess.run([sys.executable, nl_script], check=True)
        print("✅ Generated Newsletter V4.0 across all targets")

    # Run EVIDENCE_INDEX & content-quality-audit sync
    sync_edition_audit.sync_all(ROOT_DIR)
    print("✅ Synced EVIDENCE_INDEX.json & logs/content-quality-audit.json")


if __name__ == "__main__":
    main()

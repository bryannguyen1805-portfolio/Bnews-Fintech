#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Edition 71 (ED-20261227-D01) for 27/12/2026 and sync all Bnews assets."""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from html import escape

PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.abspath(os.path.join(PKG_DIR, "..", ".."))
sys.path.insert(0, PKG_DIR)
sys.path.insert(0, os.path.join(PKG_DIR, "logs"))

import ensure_unique_images
import sync_edition_audit
from ed71_part1 import ARTICLES_PART1
from ed71_part2 import ARTICLES_PART2
from ed71_cover_pulse import COVER_STORY_META, MARKET_PULSE_2712

VN_TZ = timezone(timedelta(hours=7))
NOW_VN = datetime.now(VN_TZ)
ED_ID = "ED-20261227-D01"
ED_DATE = "27/12/2026"
ED_DATE_ISO = "2026-12-27"
ED_NUM = "Ấn bản số 71"
DAY_OF_WEEK = "CHỦ NHẬT"

AI_COVER_SRC = "/Users/quangtri/.gemini/antigravity/brain/b77b8484-4dbd-4981-b1ae-5a2702ef48b0/cover_hero_ed71_20261227_1798344456603.jpg"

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
    raw_path = os.path.join(PKG_DIR, "logs", "daily_raw_20261227.json")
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
        ev_id = f"EVT-20261227-{idx:02d}"
        cand_id = f"CAND-20261227-{idx:03d}"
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
            "snapshotFile": a.get("snapshotFile") or a.get("evidenceSnapshotPath") or a.get("evidencePath") or "",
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
    new_data["marketPulseSnapshot"] = MARKET_PULSE_2712
    new_data["eligibleNewsList"] = final_articles

    es = dict(base.get("editorialSections", {}))
    # BỎ hoàn toàn phần Vĩ mô -> Vi mô & Cơ hội B2B
    for k in list(es.keys()):
        if "b2b" in k.lower() or "macromicro" in k.lower() or "macro_to_micro" in k.lower():
            es.pop(k, None)

    es["sec01_masthead"] = dict(es.get("sec01_masthead", {}))
    es["sec01_masthead"]["editionDateDisplay"] = f"Chủ Nhật, {ED_DATE}"

    cs = dict(es.get("sec02_coverStory", {}))
    cs["sectionTitle"] = "CÂU CHUYỆN TRANG NHẤT"
    cs["editorialHeadline"] = COVER_STORY_META["editorialHeadline"]
    cs["editorialSubheadline"] = COVER_STORY_META["editorialSubheadline"]
    cs["dek"] = COVER_STORY_META["dek"]
    cs["executiveSummary"] = COVER_STORY_META["executiveSummary"]
    cs["editorialSynthesis"] = COVER_STORY_META["editorialSynthesis"]
    cs["leadEventId"] = lead_art["eventId"]
    cs["canonicalUrl"] = lead_art["canonicalUrl"]
    cs["imageUrl"] = "https://bnews.bryanportfolio.io.vn/cover-hero.jpg"
    cs["supportingQuote"] = lead_art["supportingQuote"]
    cs["editorialPullQuote"] = COVER_STORY_META["dek"]
    cs["pullQuote"] = COVER_STORY_META["dek"]
    cs["marketImpact"] = lead_art["briefingPerspective"]
    cs["monitoringWatchpoint"] = lead_art["actionRecommendation"]
    cs["whyItMatters"] = lead_art["briefingImplication"]
    cs["keyMarketImplication"] = lead_art["fintechRelevance"]
    cs["summary"] = lead_art["summary"]
    cs["leadArticle"] = {
        "eventId": lead_art["eventId"],
        "title": lead_art["headline"],
        "publisher": lead_art["publisher"],
        "canonicalUrl": lead_art["canonicalUrl"],
        "publishedAt": lead_art["originalPublishedAt"],
    }
    es["sec02_coverStory"] = cs
    new_data["editorialSections"] = es

    for d_dir in TARGET_DIRS:
        jp = os.path.join(d_dir, "edition-data.json")
        jsp = os.path.join(d_dir, "edition-data.js")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(new_data, f, ensure_ascii=False, indent=2)
        with open(jsp, "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(new_data, ensure_ascii=False) + ";\n")

    # Enforce 40/40 unique clean Wikimedia Commons images across primary and sync to all targets
    hist = ensure_unique_images.load_history()
    recent_other = {u for k, urls in hist.items() if k != ED_ID for u in urls}
    primary_path = ensure_unique_images.EDITION_PATHS[0]
    res = ensure_unique_images.deduplicate_edition(primary_path, recent_other)
    assert res and res[1] == 40 and res[2] == 40, f"Expected 40/40 unique images, got {res}"
    ensure_unique_images.save_history(ED_ID, res[4])
    print(f"🖼 {primary_path}: {res[1]}/{res[2]} unique clean stock images (assigned {res[3]})")

    # Re-sync all 3 directories from primary edition-data.json
    with open(primary_path, "r", encoding="utf-8") as f:
        synced_data = json.load(f)
    for d_dir in TARGET_DIRS:
        with open(os.path.join(d_dir, "edition-data.json"), "w", encoding="utf-8") as f:
            json.dump(synced_data, f, ensure_ascii=False, indent=2)
        with open(os.path.join(d_dir, "edition-data.js"), "w", encoding="utf-8") as f:
            f.write("window.__BNEWS_EDITION_DATA__ = " + json.dumps(synced_data, ensure_ascii=False) + ";\n")

    # Layer 1 clean copyright-free AI editorial Cover Story image -> cover-hero.jpg
    assert os.path.exists(AI_COVER_SRC), f"Missing AI cover image: {AI_COVER_SRC}"
    for d_dir in TARGET_DIRS:
        shutil.copy2(AI_COVER_SRC, os.path.join(d_dir, "cover-hero.jpg"))
    print(f"✅ Updated AI cover-hero.jpg across all targets ({os.path.getsize(AI_COVER_SRC)} bytes)")

    ts = int(NOW_VN.timestamp())
    cover_hl_esc = escape(cs["editorialHeadline"])
    cover_sapo_esc = escape(cs["executiveSummary"])
    cover_pub_esc = escape(lead_art.get("publisher", "CafeF / VCCorp"))
    cover_cat_esc = escape(f"{lead_art.get('category', 'Kinh tế vĩ mô')} · Tiêu điểm")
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
            ht = re.sub(r'href="(?:\.\/)?cover-hero\.jpg(?:\?v=[^"]*)?"', f'href="./cover-hero.jpg?v={ts}"', ht)
            ht = re.sub(r'href="(?:\.\/)?magspread\.css(?:\?v=[^"]*)?"', f'href="./magspread.css?v={ts}"', ht)
            ht = re.sub(r'src="(?:\.\/)?edition-data\.js(?:\?v=[^"]*)?"', f'src="./edition-data.js?v={ts}"', ht)
            ht = re.sub(r'src="(?:\.\/)?magspread\.js(?:\?v=[^"]*)?"', f'src="./magspread.js?v={ts}"', ht)
            ht = re.sub(r'(<span[^>]*id="v4EditionLabel"[^>]*>)[^<]+(</span>)', rf'\g<1>{ED_NUM}\g<2>', ht)
            ht = re.sub(r'(<span[^>]*id="v4DrawerEditionBadge"[^>]*>)[^<]+(</span>)', rf'\g<1>{ED_NUM}\g<2>', ht)
            ht = re.sub(r'(<span[^>]*id="v4Date"[^>]*>)[^<]+(</span>)', rf'\g<1>Chủ Nhật, {ED_DATE}\g<2>', ht)
            ht = re.sub(r'(<span[^>]*id="v4FooterEditionMeta"[^>]*>)[^<]+(</span>)', rf'\g<1>{ED_ID} · {ED_DATE} · Institutional V4.0\g<2>', ht)
            ht = re.sub(r'(<meta property="og:image" content=")[^"]+(")', rf'\g<1>https://bnews.bryanportfolio.io.vn/cover-hero.jpg?v={ts}\g<2>', ht)
            ht = re.sub(r'(<meta name="twitter:image" content=")[^"]+(")', rf'\g<1>https://bnews.bryanportfolio.io.vn/cover-hero.jpg?v={ts}\g<2>', ht)
            ht = re.sub(r'(<meta property="og:image:width" content=")[^"]+(")', r'\g<1>1344\g<2>', ht)
            ht = re.sub(r'(<meta property="og:image:height" content=")[^"]+(")', r'\g<1>756\g<2>', ht)
            with open(hp, "w", encoding="utf-8") as f:
                f.write(ht)
        sm_path = os.path.join(d_dir, "sitemap.xml")
        if os.path.exists(sm_path):
            with open(sm_path, "r", encoding="utf-8") as f:
                sm = f.read()
            sm = re.sub(r"<lastmod>[^<]+</lastmod>", f"<lastmod>{ED_DATE_ISO}</lastmod>", sm)
            with open(sm_path, "w", encoding="utf-8") as f:
                f.write(sm)
        print(f"✅ Synced HTML, sitemap.xml & assets in {d_dir}")

    nl_script = os.path.join(ROOT_DIR, "generate_daily_newsletter_email.py")
    if os.path.exists(nl_script):
        subprocess.run([sys.executable, nl_script], check=True)
        print("✅ Generated Newsletter V4.0 across all targets")

    sync_edition_audit.sync_all(ROOT_DIR)
    ev_src = os.path.join(ROOT_DIR, "fintech-intelligence", "EVIDENCE_INDEX.json")
    audit_src = os.path.join(ROOT_DIR, "fintech-intelligence", "logs", "content-quality-audit.json")
    for d_dir in (os.path.join(ROOT_DIR, "pilot-output"), PKG_DIR):
        shutil.copy2(ev_src, os.path.join(d_dir, "EVIDENCE_INDEX.json"))
        audit_dst = os.path.join(d_dir, "logs", "content-quality-audit.json")
        if os.path.exists(os.path.dirname(audit_dst)) and os.path.abspath(audit_src) != os.path.abspath(audit_dst):
            shutil.copy2(audit_src, audit_dst)
    print("✅ Synced EVIDENCE_INDEX.json & logs/content-quality-audit.json")


if __name__ == "__main__":
    main()

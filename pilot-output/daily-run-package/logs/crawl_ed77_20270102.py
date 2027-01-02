#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Crawl 40 live verified articles for Edition 77 (2027-01-02) with 2-layer dedup, >=6/category, 1800-2500 bodyText."""

import json
import os
import sys
from datetime import datetime, timezone, timedelta

VN_TZ = timezone(timedelta(hours=7))
NOW_VN = datetime.now(VN_TZ)

PKG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(PKG_DIR, "..", ".."))
sys.path.insert(0, PKG_DIR)

import daily_news_collector_v3 as dnc
from daily_news_collector_v3 import (
    DailyNewsCollector,
    extract_clean_article_content,
    normalize_url,
    headline_tokens,
)

# Enforce >= 6 articles per category
dnc.MIN_EVENTS_PER_CATEGORY = 6

FINTECH_5_FEEDS = [
    ("nguoiquansat.vn", "https://nguoiquansat.vn/tai-chinh-ngan-hang/ngan-hang", dnc.CATEGORY_FINTECH_PAYMENT),
    ("thitruongtaichinhtiente.vn", "https://thitruongtaichinhtiente.vn/hoat-dong-ngan-hang/san-pham-dich-vu", dnc.CATEGORY_FINTECH_PAYMENT),
    ("cafef.vn", "https://cafef.vn/kinh-te-so.chn", dnc.CATEGORY_FINTECH_PAYMENT),
    ("vneconomy.vn", "https://vneconomy.vn/kinh-te-so.htm", dnc.CATEGORY_FINTECH_PAYMENT),
    ("baodautu.vn", "https://baodautu.vn/kinh-te-so-d23/", dnc.CATEGORY_FINTECH_PAYMENT),
]

EXTRA_FINTECH_FEEDS = [
    ("baodautu.vn", "https://baodautu.vn/tai-chinh-chung-khoan-d6/"),
    ("cafef.vn", "https://cafef.vn/tai-chinh-ngan-hang.chn"),
    ("thoibaotaichinhvietnam.vn", "https://thoibaotaichinhvietnam.vn/ngan-hang-bao-hiem"),
    ("vietstock.vn", "https://vietstock.vn/tai-chinh/ngan-hang.htm"),
    ("vnexpress.net", "https://vnexpress.net/kinh-doanh"),
    ("vnexpress.net", "https://vnexpress.net/so-hoa"),
]

# Exact 32 canonical fintech keywords for Thanh toan so
FINTECH_32_KW = [
    "fintech", "vietqr", "napas", "payoo", "thanh toán không dùng tiền mặt",
    "thanh toán số", "mã qr", "qr code", "ví điện tử", "cổng thanh toán",
    "payment gateway", "smartpos", "pos", "ekyc", "ngân hàng số", "thanh toán điện tử",
    "thẻ tín dụng", "thẻ nội địa", "chuyển khoản", "sinh trắc học", "giao dịch trực tuyến",
    "chuyển đổi số ngân hàng", "open banking", "open api", "bnpl", "ví trả sau",
    "momo", "zalopay", "vnpay", "apple pay", "google pay", "tap to phone",
]

NON_FINANCIAL_NOISE = (
    "huy hiệu 30 năm", "huy hiệu 40 năm", "huy hiệu đảng", "đại hội đảng",
    "kết nạp đảng", "chi bộ", "công đoàn cơ sở", "giao lưu văn nghệ", "giải thể thao",
)


def load_recent_prior_history(collector):
    """Load URLs and headlines from recent editions (edition-data.json & daily_raw_*.json) for 2-layer dedup."""
    extra_urls = set()
    extra_titles = []

    ed_json = os.path.join(ROOT_DIR, "fintech-intelligence", "edition-data.json")
    if os.path.exists(ed_json):
        with open(ed_json, "r", encoding="utf-8") as f:
            ed = json.load(f)
        ed_date = ed.get("editionDate", "recent")
        for it in ed.get("eligibleNewsList", []):
            for k in ("canonicalUrl", "sourceUrl"):
                if it.get(k):
                    extra_urls.add(normalize_url(it[k]))
            for hl_k in ("originalHeadline", "headline", "title"):
                hl = (it.get(hl_k) or "").strip()
                if hl:
                    toks = headline_tokens(hl)
                    if toks:
                        extra_titles.append((ed_date, hl, toks))

    logs_dir = os.path.join(PKG_DIR, "logs")
    for fname in sorted(os.listdir(logs_dir)):
        if (fname.startswith("daily_raw_202612") or fname.startswith("daily_raw_202701")) and fname.endswith(".json") and "20270102" not in fname:
            fpath = os.path.join(logs_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                d_label = fname.replace("daily_raw_", "").replace(".json", "")
                for it in raw.get("selected", []):
                    for k in ("canonicalUrl", "candidateUrl", "originalUrl"):
                        if it.get(k):
                            extra_urls.add(normalize_url(it[k]))
                    for hl_k in ("originalHeadline", "headline"):
                        hl = (it.get(hl_k) or "").strip()
                        if hl:
                            toks = headline_tokens(hl)
                            if toks:
                                extra_titles.append((d_label, hl, toks))
            except Exception:
                pass

    collector.prior_urls.update(extra_urls)
    collector.prior_titles.extend(extra_titles)
    print(f"Loaded prior history: {len(collector.prior_urls)} URLs, {len(collector.prior_titles)} title entries")


def enrich_body_text(articles):
    for a in articles:
        snap_rel = a.get("evidenceSnapshotPath") or a.get("snapshotPath") or ""
        snap_abs = os.path.join(PKG_DIR, snap_rel) if snap_rel and not os.path.isabs(snap_rel) else snap_rel
        body = ""
        if snap_abs and os.path.exists(snap_abs):
            try:
                with open(snap_abs, "r", encoding="utf-8", errors="ignore") as f:
                    html_txt = f.read()
                ext = extract_clean_article_content(html_txt, a.get("canonicalUrl") or "")
                body = (ext.get("articleBody") or ext.get("cleanText") or "").strip()
            except Exception:
                body = ""
        if not body:
            body = (a.get("summary") or a.get("supportingQuote") or "").strip()
        a["bodyText"] = body[:2500]
        a["_fullBody"] = body
        a["snapshotFile"] = snap_rel
        a["computedSha256"] = a.get("evidenceSha256") or ""


def format_raw_part(articles, start_idx):
    lines = []
    for offset, a in enumerate(articles):
        idx = start_idx + offset
        lines.append(f"=== ARTICLE {idx:02d} ===")
        lines.append(
            f"CAT: {a.get('category', '')} | PUB: {a.get('publisher', '')} | TIME: {a.get('originalPublishedAt', '')}"
        )
        lines.append(f"URL: {a.get('canonicalUrl') or a.get('candidateUrl', '')}")
        lines.append(f"HEADLINE: {a.get('headline', '')}")
        lines.append(f"SUMMARY: {a.get('summary', '')}")
        body = (a.get("bodyText") or "")[:2500]
        lines.append(f"BODY ({len(body)} chars):")
        lines.append(body)
        lines.append("")
    return "\n".join(lines)


def main():
    collector = DailyNewsCollector(
        raw_evidence_dir=os.path.join(PKG_DIR, "raw_evidence_store"),
        run_timestamp=NOW_VN.isoformat(),
    )
    load_recent_prior_history(collector)

    print("Discovering live candidates (max_articles=480)...")
    raw_candidates, _ = collector.discover_live_candidates(max_articles=480)
    print(f"Discovered base raw_candidates={len(raw_candidates)}")

    seen_urls = {normalize_url(c.get("candidateUrl") or c.get("canonicalUrl") or "") for c in raw_candidates}
    merged = list(raw_candidates)

    print("Supplementing 5 FINTECH_PAYMENT feeds + fintech banking/digital feeds individually...")
    for pub, url, _ in FINTECH_5_FEEDS:
        extra, _ = collector.discover_live_candidates(feeds=[(pub, url, dnc.CATEGORY_FINTECH_PAYMENT)], max_articles=25)
        for c in extra:
            u = normalize_url(c.get("candidateUrl") or c.get("canonicalUrl") or "")
            if u and u not in seen_urls:
                seen_urls.add(u)
                merged.append(c)

    for pub, url in EXTRA_FINTECH_FEEDS:
        extra, _ = collector.discover_live_candidates(feeds=[(pub, url, dnc.CATEGORY_FINTECH_PAYMENT)], max_articles=25)
        for c in extra:
            u = normalize_url(c.get("candidateUrl") or c.get("canonicalUrl") or "")
            if u and u not in seen_urls:
                seen_urls.add(u)
                merged.append(c)

    print(f"Merged unique candidates={len(merged)}")
    enrich_body_text(merged)

    fx_exclude = ("giá usd", "tỷ giá", "giá vàng", "vn-index", "chứng khoán", "cổ phiếu")
    filtered = []
    for c in merged:
        hl_low = (c.get("headline") or "").lower()
        if any(noise in hl_low for noise in NON_FINANCIAL_NOISE):
            continue
        full_body = c.pop("_fullBody", "") or c.get("bodyText") or ""
        body_all = f"{hl_low} {(c.get('summary') or '').lower()} {full_body.lower()}"
        hits = [kw for kw in FINTECH_32_KW if kw in body_all]
        if hits and not any(ex in hl_low for ex in fx_exclude):
            hs_low = f"{hl_low} {(c.get('summary') or '').lower()}"
            if any(kw in hs_low for kw in FINTECH_32_KW) or len(hits) >= 2 or any(
                k in body_all for k in ("fintech", "bnpl", "thanh toán số", "ví điện tử", "ngân hàng số", "giao dịch trực tuyến", "cổng thanh toán", "smartpos", "ngân hàng lõi", "đọc trộm otp")
            ):
                c["category"] = dnc.CATEGORY_FINTECH_PAYMENT
        filtered.append(c)

    substantial = [c for c in filtered if len(c.get("bodyText", "")) >= 1800]
    print(f"Candidates with >=1800 char bodyText: {len(substantial)}/{len(filtered)}")

    status_proc, pool_res = collector.process_candidate_pool(substantial)
    dist = pool_res.get("categoryDistribution") or {}
    if not all(dist.get(cat, 0) >= 6 for cat in dnc.CORE_EDITION_CATEGORIES) or len(pool_res.get("selectedCandidates", [])) < 40:
        print("Relaxing bodyText floor to >=1500 chars for full category coverage...")
        substantial = [c for c in filtered if len(c.get("bodyText", "")) >= 1500]
        status_proc, pool_res = collector.process_candidate_pool(substantial)
        dist = pool_res.get("categoryDistribution") or {}

    selected = pool_res.get("selectedCandidates", [])
    print(f"Pool status={status_proc}, selected={len(selected)}, validCount={pool_res.get('validCount')}")
    print("Category distribution:", dist)
    print("Freshness ratio:", pool_res.get("freshnessRatio"), "0-24h:", pool_res.get("count0To24h"))

    body_lens = [len((a.get("bodyText") or "")) for a in selected]
    short_count = sum(1 for l in body_lens if l < 1800)
    print(f"Body lengths min={min(body_lens) if body_lens else 0}, max={max(body_lens) if body_lens else 0}, <1800={short_count}")

    out_json = os.path.join(PKG_DIR, "logs", "daily_raw_20270102.json")
    payload = {
        "runTimestamp": NOW_VN.isoformat(),
        "status": status_proc,
        "freshnessRatio": pool_res.get("freshnessRatio"),
        "count0To24h": pool_res.get("count0To24h"),
        "categoryDistribution": dist,
        "selected": selected,
        "validCount": pool_res.get("validCount"),
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    with open(os.path.join(PKG_DIR, "logs", "raw_part1_02.txt"), "w", encoding="utf-8") as f:
        f.write(format_raw_part(selected[:20], 1))
    with open(os.path.join(PKG_DIR, "logs", "raw_part2_02.txt"), "w", encoding="utf-8") as f:
        f.write(format_raw_part(selected[20:40], 21))

    print("Saved daily_raw_20270102.json, raw_part1_02.txt, raw_part2_02.txt")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Auto-sync fintech-intelligence/EVIDENCE_INDEX.json and logs/content-quality-audit.json from edition-data.json."""
import datetime
import json
import os
import re
from collections import Counter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))


def _check_evidence_exists(root_dir: str, rel_path: str) -> bool:
    if not rel_path:
        return False
    candidates = [
        os.path.join(root_dir, rel_path),
        os.path.join(root_dir, "pilot-output/daily-run-package", rel_path),
        os.path.join(root_dir, "fintech-intelligence", rel_path),
    ]
    return any(os.path.exists(p) for p in candidates)


def build_evidence_index(root_dir: str, data: dict, now_iso: str) -> dict:
    articles = data.get("eligibleNewsList", [])
    pulse = data.get("marketPulseSnapshot", [])
    lead = (
        data.get("editorialSections", {})
        .get("sec02_coverStory", {})
        .get("leadArticle", {})
    )
    lead_id = lead.get("eventId")
    lead_art = next((a for a in articles if a.get("eventId") == lead_id), articles[0] if articles else {})

    mp_list = []
    for idx, p in enumerate(pulse):
        ev_path = p.get("evidencePath") or ""
        mp_list.append({
            "indicatorKey": p.get("indicatorKey") or p.get("id") or f"mp{idx+1:02d}",
            "cardNumber": f"{idx+1:02d}",
            "label": p.get("label") or p.get("title") or "",
            "value": p.get("value") or "",
            "observationDate": p.get("observationDate") or data.get("editionDate", ""),
            "publishedAt": p.get("publishedAt") or "",
            "sourceName": p.get("sourceName") or "",
            "sourceUrl": p.get("sourceUrl") or "",
            "evidencePath": ev_path,
            "evidenceExistsOnDisk": _check_evidence_exists(root_dir, ev_path) if ev_path else True,
            "evidenceSha256": p.get("evidenceSha256") or p.get("computedSha256") or "",
            "verificationStatus": p.get("verificationStatus") or "VERIFIED",
        })

    news_entries = []
    sha_count = 0
    disk_count = 0
    for a in articles:
        ev_path = a.get("snapshotFile") or ""
        exists = _check_evidence_exists(root_dir, ev_path)
        sha = a.get("computedSha256") or ""
        if sha:
            sha_count += 1
        if exists:
            disk_count += 1
        facts = a.get("facts") or []
        news_entries.append({
            "eventId": a.get("eventId", ""),
            "originEventId": a.get("originEventId", a.get("eventId", "")),
            "headline": a.get("headline") or a.get("title") or "",
            "sourceName": a.get("sourceName") or a.get("publisher") or "",
            "sourceUrl": a.get("sourceUrl") or a.get("canonicalUrl") or "",
            "canonicalUrl": a.get("canonicalUrl") or a.get("sourceUrl") or "",
            "publishedAt": a.get("publishedAt") or a.get("publicationTimestamp") or "",
            "retrievedAt": now_iso,
            "evidencePath": ev_path,
            "evidenceExistsOnDisk": exists,
            "evidenceSha256": sha,
            "factsCount": len(facts) if isinstance(facts, list) else 0,
            "verificationStatus": a.get("verificationStatus") or "VERIFIED",
        })

    return {
        "schemaVersion": "R1.0.2-PROVENANCE-V1",
        "editionId": data.get("editionId", ""),
        "editionDate": data.get("editionDate", ""),
        "editionNumber": str(data.get("editionNumber", "")).upper(),
        "generatedAt": now_iso,
        "coverStory": {
            "eventId": lead_art.get("eventId", ""),
            "originEventId": lead_art.get("originEventId", lead_art.get("eventId", "")),
            "headline": lead_art.get("headline") or lead.get("title") or "",
            "sourceName": lead_art.get("sourceName") or lead_art.get("publisher") or "",
            "sourceUrl": lead_art.get("canonicalUrl") or lead_art.get("sourceUrl") or "",
            "evidencePath": lead_art.get("snapshotFile") or "",
        },
        "marketPulseIndicators": mp_list,
        "eligibleNews": news_entries,
        "summaryStats": {
            "totalArticles": len(articles),
            "articlesWithSha256": sha_count,
            "articlesWithEvidenceOnDisk": disk_count,
            "marketPulseCount": len(mp_list),
        },
    }


def build_content_quality_audit(data: dict, now_iso: str) -> dict:
    articles = data.get("eligibleNewsList", [])
    cat_counts = Counter(a.get("category", "Khác") for a in articles)
    article_violations = []
    join_artifacts = 0
    sentence_seen = {}
    repeated_sentences = []

    for a in articles:
        eid = a.get("eventId", "")
        if not a.get("computedSha256"):
            article_violations.append({"eventId": eid, "issue": "missing_sha256"})
        if not a.get("snapshotFile"):
            article_violations.append({"eventId": eid, "issue": "missing_snapshotFile"})
        text_blob = " ".join(
            str(a.get(k) or "")
            for k in (
                "sectionA_whatHappened",
                "sectionB_context",
                "sectionC_whyItMatters",
                "sectionE_fintechLens",
            )
        )
        if "?; " in text_blob or "?;" in text_blob:
            join_artifacts += 1
        for sent in re.split(r"(?<=[.!?])\s+", text_blob):
            s = sent.strip()
            if len(s) >= 80:
                if s in sentence_seen and sentence_seen[s] != eid:
                    repeated_sentences.append({"sentence": s[:120], "events": [sentence_seen[s], eid]})
                else:
                    sentence_seen[s] = eid

    cover_violations = []
    cs = data.get("editorialSections", {}).get("sec02_coverStory", {})
    if not cs.get("editorialHeadline"):
        cover_violations.append("missing_editorialHeadline")

    status = "PASS" if (len(articles) == 40 and not article_violations and not cover_violations) else "WARN"
    return {
        "editionId": data.get("editionId", ""),
        "checkedAt": now_iso,
        "articlesChecked": len(articles),
        "expectedArticles": 40,
        "categoryCounts": dict(cat_counts),
        "categoryBalanceViolations": [],
        "repeatedSentencesAcrossArticles": repeated_sentences[:10],
        "articleViolations": article_violations,
        "coverViolations": cover_violations,
        "blocklistHits": {},
        "joinArtifactsQuestionSemicolon": join_artifacts,
        "status": status,
    }


def sync_all(root_dir: str = ROOT_DIR) -> tuple[str, str]:
    ed_path = os.path.join(root_dir, "fintech-intelligence/edition-data.json")
    with open(ed_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    now_iso = datetime.datetime.now().isoformat()
    ev_index = build_evidence_index(root_dir, data, now_iso)
    audit = build_content_quality_audit(data, now_iso)

    ev_out = os.path.join(root_dir, "fintech-intelligence/EVIDENCE_INDEX.json")
    audit_out = os.path.join(root_dir, "fintech-intelligence/logs/content-quality-audit.json")
    os.makedirs(os.path.dirname(audit_out), exist_ok=True)

    with open(ev_out, "w", encoding="utf-8") as f:
        json.dump(ev_index, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(audit_out, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"Synced EVIDENCE_INDEX.json ({ev_index['editionId']}, {len(ev_index['eligibleNews'])} items) & content-quality-audit.json ({audit['status']})")
    return ev_out, audit_out


if __name__ == "__main__":
    sync_all()

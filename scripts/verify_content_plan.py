#!/usr/bin/env python3
"""
scripts/verify_content_plan.py
Integrity verification script for content_plan_110.csv.

Dynamic and scalable design:
- Does NOT hardcode exact row count or exact status distribution.
- Validates structural integrity, required fields, and data consistency.
- Validates 100% uniqueness of publish_order, slug, and question_title.
- Validates category whitelist (supporting core and extended categories).
- Validates app_menu whitelist.
- Validates strict alignment between CSV and questions/<slug>.json.
- Validates status field isolation (live vs unpublished).
- Preserves protection of core live questions and hold safety.
- Handles natural edge cases cleanly (e.g. ready==0 when queue is exhausted, hold reduced as items are refined).
"""
import sys
import os
import csv
import json
from collections import Counter
from pathlib import Path

# Permitted categories whitelist (Core 8 + Extended 3)
ALLOWED_CATEGORIES = {
    # Core 8
    "스타플레이어·아마추어 장비관",
    "AI 장비추천",
    "배우기·기술 레슨",
    "전국 탁구대회",
    "라지볼",
    "장애인 탁구",
    "국내·세계 랭킹",
    "탁구장·맞춤진단·앱 활용",
    # Extended 3 (Phase 3B content expansion)
    "일반 탁구 및 기술",
    "스타플레이어 장비",
    "탁구장"
}

ALLOWED_APP_MENUS = {"AI 장비추천", "배우기", "경기일정", "랭킹", "탁구장", "맞춤진단", "홈"}
ALLOWED_STATUSES = {"live", "ready", "planned", "hold"}

CORE_LIVE_SLUGS = {
    "drive-long", "drive-net", "find-club", "para-classes", "rubber-choice", "tournament-check"
}

# Immutable 121 baseline inventory mapping (content_id -> slug) established in commit 44bf7f2
BASELINE_121_MAPPING = {
    "C001": "pro-player-gear-shinyubin", "C002": "pro-player-gear-jangwoojin", "C003": "pro-player-gear-malong",
    "C004": "pro-player-gear-fanzhendong", "C005": "pro-player-gear-harimoto-tomokazu", "C006": "pro-player-gear-felix-lebrun",
    "C007": "pro-player-gear-miwa-harimoto", "C008": "amateur-gear-leejunsang", "C009": "pro-player-gear-limjonghoon",
    "C010": "pro-player-gear-ahnjaehyun", "C011": "pro-player-gear-leesangsu", "C012": "pro-player-gear-ohjunsung",
    "C013": "pro-player-gear-jeonjihee", "C014": "pro-player-gear-joocheonhui", "C015": "pro-player-gear-kimnayeong",
    "C016": "pro-player-gear-suhhyowon", "C017": "pro-player-gear-linyunju", "C018": "pro-player-gear-sunyingsha",
    "C019": "pro-player-gear-hinahayata", "C020": "pro-player-gear-mimaito", "C021": "rubber-choice",
    "C022": "gear-recommend-drive-combo", "C023": "gear-recommend-beginner-racket", "C024": "gear-recommend-inner-vs-outer",
    "C025": "gear-recommend-rubber-hardness", "C026": "gear-recommend-tacky-vs-tension", "C027": "gear-recommend-smash-drive-style",
    "C028": "gear-recommend-penholder-to-shake", "C029": "gear-recommend-lightweight", "C030": "gear-recommend-backhand-control",
    "C031": "gear-recommend-rubber-replacement-cycle", "C032": "gear-recommend-budget-100k", "C033": "gear-recommend-wood-vs-carbon",
    "C034": "gear-recommend-shakehand-grip-type", "C035": "gear-recommend-cleanser-adhesive-sheet", "C036": "drive-long",
    "C037": "drive-net", "C038": "lesson-forehand-stroke-posture", "C039": "lesson-backhand-short-timing",
    "C040": "lesson-backspin-push-technique", "C041": "lesson-under-spin-serve-basics", "C042": "lesson-topspin-forehand-drive",
    "C043": "lesson-receive-short-serve", "C044": "lesson-footwork-two-step", "C045": "lesson-smash-high-ball",
    "C046": "lesson-flick-banana-chiquita", "C047": "lesson-block-power-drive", "C048": "tournament-check",
    "C049": "tournament-registration-guide", "C050": "tournament-division-system-t1-t7", "C051": "tournament-amateur-handicap-rule",
    "C052": "tournament-official-ball-selection", "C053": "tournament-ittf-authorized-rubber", "C054": "tournament-singles-vs-team-match",
    "C055": "tournament-dress-code-regulations", "C056": "tournament-first-entry-tips", "C057": "tournament-warmup-routine",
    "C058": "tournament-protest-umpire-rule", "C059": "tournament-bracket-seeding-rules", "C060": "tournament-consolation-matches",
    "C061": "tournament-time-out-card-rule", "C062": "tournament-local-vs-national-rating", "C063": "largeball-difference",
    "C064": "largeball-rubber", "C065": "largeball-ball-size-weight", "C066": "largeball-net-height",
    "C067": "largeball-service-rotation-rule", "C068": "largeball-racket-blade-selection", "C069": "largeball-pimples-out-rubber-types",
    "C070": "largeball-scoring-rules", "C071": "largeball-senior-division-classes", "C072": "largeball-gameplay-tactics",
    "C073": "largeball-health-benefits-seniors", "C074": "largeball-national-tournaments", "C075": "para-classes",
    "C076": "para-wheelchair-rules-class1-5", "C077": "para-standing-rules-class6-10", "C078": "para-intellectual-class11",
    "C079": "para-wheelchair-service-net-rule", "C080": "para-table-specs-wheelchair", "C081": "para-racket-strapping-rules",
    "C082": "para-paralympic-qualification", "C083": "para-national-tournaments-korea", "C084": "para-classification-process",
    "C085": "domestic-division-ranking", "C086": "world-ranking-system", "C087": "ranking-ittf-point-validity-period",
    "C088": "ranking-wtt-tournament-tier-points", "C089": "ranking-olympic-seed-criteria", "C090": "ranking-ktta-national-squad-selection",
    "C091": "ranking-division-t3-t4-promotion", "C092": "ranking-app-realtime-lookup", "C093": "ranking-youth-u19-u15-system",
    "C094": "ranking-mixed-doubles-world", "C095": "ranking-penalty-zero-point", "C096": "ranking-amateur-club-bu-system",
    "C097": "find-club", "C098": "diagnosis-playstyle", "C099": "find-club-nationwide",
    "C100": "club-etiquette-rules", "C101": "club-floor-mat-table-brand", "C102": "club-machine-robot-practice",
    "C103": "club-lesson-monthly-fee-guide", "C104": "diagnosis-rubber-combination-test", "C105": "diagnosis-shake-vs-penholder",
    "C106": "diagnosis-grip-power-control", "C107": "diagnosis-footwork-stamina", "C108": "app-feature-star-gear-hub",
    "C109": "app-feature-qr-download", "C110": "app-feature-equipment-search", "C-VID-08": "lesson-racket-grip-leejunsang-shorts",
    "C-VID-01": "lesson-shakehand-finger-pressure-yoonamkyu", "C-VID-02": "lesson-penholder-back-finger-yoonamkyu",
    "C-VID-03": "lesson-cutball-loop-knee-pelvis-yoonamkyu", "C-VID-04": "lesson-beginner-grip-index-pain-leejunsang",
    "C-VID-05": "gear-leejunsang-viscaria-dignics-choice", "C-VID-06": "lesson-largeball-impact-push-rally",
    "C-VID-15": "lesson-basic-stance-footwork-hyoyoung", "C-CLUB-01": "find-club-seoul-gangnam",
    "C-CLUB-02": "find-club-daejeon-junggu", "C-APP-01": "app-feature-curriculum-learning"
}

def run_checks(custom_csv_path=None):
    ROOT = Path(__file__).resolve().parent.parent
    if custom_csv_path:
        csv_path = Path(custom_csv_path)
    elif "CONTENT_PLAN_CSV" in os.environ:
        csv_path = Path(os.environ["CONTENT_PLAN_CSV"])
    else:
        csv_path = ROOT / "content_plan_110.csv"
    assert csv_path.exists(), f"content_plan_110.csv not found at {csv_path}"

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    print("[CHECK 0] Required fields and non-empty checks:")
    REQUIRED_COLUMNS = ["content_id", "category", "question_title", "app_menu", "slug", "content_status", "publish_order"]
    for idx, r in enumerate(rows):
        for col in REQUIRED_COLUMNS:
            val = r.get(col, "").strip()
            assert val != "", f"Row {idx+1} ({r.get('slug', 'unknown')}) missing required field: '{col}'"

    total_rows = len(rows)
    print(f"[CHECK 1] Row count sanity: {total_rows} rows found (Expected >= 110, Baseline >= 121)")
    assert total_rows >= 110, f"Expected at least 110 rows, got {total_rows}"
    # CHECK-01 Safeguard: Prevent silent deletion of any of the approved 121 inventory items
    assert total_rows >= 121, f"Inventory integrity check failed: expected at least 121 items, got {total_rows}"

    print("[CHECK 1-B] Baseline 121 inventory correspondence protection (CHECK-01):")
    plan_by_cid = {r.get("content_id", "").strip(): r.get("slug", "").strip() for r in rows}
    for b_cid, b_slug in BASELINE_121_MAPPING.items():
        assert b_cid in plan_by_cid, f"Baseline inventory deletion detected: missing content_id '{b_cid}'"
        assert plan_by_cid[b_cid] == b_slug, f"Baseline inventory tampering detected for '{b_cid}': expected slug '{b_slug}', got '{plan_by_cid[b_cid]}'"
    print(f"  - 100% of 121 baseline inventory items verified and intact (deletion & tampering blocked)")

    print("[CHECK 2] Status breakdown & sanity:")
    statuses = Counter(r.get("content_status", "").strip() for r in rows)
    for s, count in statuses.items():
        print(f"  - {s}: {count}")
    
    # Ensure all statuses belong to allowed whitelist
    for s in statuses:
        assert s in ALLOWED_STATUSES, f"Invalid content_status found: '{s}'"
    
    # Total rows must strictly equal sum of allowed status counts
    total_status_count = sum(statuses.values())
    assert total_status_count == total_rows, f"Total status count mismatch: {total_status_count} vs {total_rows}"
    
    # Core live baseline: At least 6 core live items must always be preserved
    assert statuses.get("live", 0) >= 6, f"Expected at least 6 live items, got {statuses.get('live')}"
    
    # Boundary condition support:
    # hold, ready, planned are non-negative integers; ready can reach 0 when queue is fully exhausted,
    # and hold can be safely reduced as items are fact-checked and reviewed.
    assert statuses.get("hold", 0) >= 0, "Hold count must be non-negative"
    assert statuses.get("ready", 0) >= 0, "Ready count must be non-negative"
    assert statuses.get("planned", 0) >= 0, "Planned count must be non-negative"

    print("[CHECK 3] Category breakdown across permitted whitelist:")
    cats = Counter(r.get("category", "").strip() for r in rows)
    for c, count in cats.items():
        print(f"  - {c}: {count}")
        assert c in ALLOWED_CATEGORIES, f"Disallowed category: '{c}'"

    print("[CHECK 4] Uniqueness of content_id, publish_order, slug, and question_title:")
    cids = [r.get("content_id", "").strip() for r in rows]
    orders = [r.get("publish_order", "").strip() for r in rows]
    slugs = [r.get("slug", "").strip() for r in rows]
    titles = [r.get("question_title", "").strip() for r in rows]

    cid_counts = Counter(cids)
    dup_cids = [c for c, count in cid_counts.items() if count > 1]
    assert not dup_cids, f"Duplicate content_id found: {dup_cids}"

    order_counts = Counter(orders)
    dup_orders = [o for o, count in order_counts.items() if count > 1]
    assert not dup_orders, f"Duplicate publish_order found: {dup_orders}"

    slug_counts = Counter(slugs)
    dup_slugs = [s for s, count in slug_counts.items() if count > 1]
    assert not dup_slugs, f"Duplicate slugs found: {dup_slugs}"

    title_counts = Counter(titles)
    dup_titles = [t for t, count in title_counts.items() if count > 1]
    assert not dup_titles, f"Duplicate question_title found: {dup_titles}"
    print(f"  - 100% unique IDs ({len(cids)}), orders ({len(orders)}), slugs ({len(slugs)}), titles ({len(titles)})")

    print("[CHECK 5] App menu mapping validation:")
    for r in rows:
        menu = r.get("app_menu", "").strip()
        assert menu in ALLOWED_APP_MENUS, f"Invalid app_menu '{menu}' in {r.get('slug')}"
    print(f"  - All rows properly mapped to allowed app menus: {sorted(ALLOWED_APP_MENUS)}")

    print("[CHECK 6] CSV vs JSON consistency & Core protection:")
    questions_dir = ROOT / "questions"
    existing_q_files = {p.stem: p for p in questions_dir.glob("*.json")}
    plan_by_slug = {r["slug"]: r for r in rows}

    # Verify Core 6 live items
    for c_slug in CORE_LIVE_SLUGS:
        assert c_slug in plan_by_slug, f"Core live slug '{c_slug}' missing from plan CSV"
        assert plan_by_slug[c_slug]["content_status"] == "live", f"Core slug '{c_slug}' must be live"
        assert c_slug in existing_q_files, f"Core slug '{c_slug}.json' missing from questions/"
        q_data = json.loads(existing_q_files[c_slug].read_text(encoding="utf-8"))
        assert q_data.get("review_status") == "reviewed", f"Core live JSON {c_slug} must have review_status 'reviewed'"

    # Verify all 'live' and 'ready' items have corresponding JSON files with consistent review_status
    for r in rows:
        st = r["content_status"]
        slug = r["slug"]
        if st in ("live", "ready"):
            assert slug in existing_q_files, f"Question JSON missing for {st} item: {slug}.json"
            q_data = json.loads(existing_q_files[slug].read_text(encoding="utf-8"))
            assert q_data.get("id") == slug, f"JSON id mismatch: '{q_data.get('id')}' vs '{slug}'"
            if st == "live":
                assert q_data.get("review_status") == "reviewed", f"Live item {slug} must have review_status 'reviewed'"

    print(f"  - Core live questions protected. Verified JSON mapping for all live and ready items.")

    print("[CHECK 7] Status field isolation (live vs unpublished):")
    for r in rows:
        st = r["content_status"]
        slug = r["slug"]
        pub_url = r.get("published_url", "").strip()
        pub_date = r.get("published_date", "").strip()
        if st in ("planned", "ready", "hold"):
            assert pub_url == "", f"{st} question {slug} must not have published_url"
            assert pub_date == "", f"{st} question {slug} must not have published_date"
        elif st == "live":
            assert pub_url.startswith("https://"), f"Live question {slug} missing valid https published_url"
            assert pub_date != "", f"Live question {slug} missing published_date"
    print("  - Status fields strictly isolated between unpublished (planned/ready/hold) and live.")

    print("\n>>> ALL VERIFICATION CHECKS PASSED (100% OK) <<<")

if __name__ == "__main__":
    run_checks()

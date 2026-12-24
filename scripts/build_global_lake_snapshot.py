#!/usr/bin/env python3
"""🗺️⑤ Global Lake 정제 현황 스냅샷 생성기 — admin/global-lake-stats.json

관리자 전체 상황판(cloud.aidodo.kr/admin/)의 '⑤ Global Lake 정제 현황' 카드가 읽는
정적 스냅샷을 work/global-lake/state 의 정본 파일에서 직접 읽어 만든다.

읽는 파일 (읽기 전용):
  - <lake-root>/state/lake.duckdb
      · ops.lake_manifest        원시(bronze) 적재 행/파일/용량
      · ops.silver_stats         silver 엔티티·활성·이메일·SNS 등
      · ops.silver_dedupe        교차소스 중복 제거(활성 제거 수)
      · ops.mining_queue_summary 마이닝 큐(web_no_email) 국가별 행 수
  - <lake-root>/state/lake_carry_cursor.json   운영 DB 알짜 적재(캐리 Global Lake 레인) 누적
  - <lake-root>/state/supabase_load_cursor.json 초기 카나리 적재(별도 표기)

쓰는 파일:
  - admin/global-lake-stats.json (기본값, --out 로 변경 가능)

원칙: 수치를 지어내지 않는다 — 전부 파일에서 집계한 실측값만 기록하고,
      스냅샷 생성 시각(generated_at)을 함께 남긴다.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_LAKE = Path("/workspace/work/global-lake")
KST = dt.timezone(dt.timedelta(hours=9))  # 한국 시간(KST)으로 기준 시각 표기


def _connect(db_path: Path):
    import duckdb  # noqa: WPS433 (스크립트 실행 시점에만 필요)
    return duckdb.connect(str(db_path), read_only=True)


def build(lake_root: Path) -> dict:
    state = lake_root / "state"
    con = _connect(state / "lake.duckdb")
    try:
        bronze_rows, bronze_files, bronze_bytes = con.execute(
            "SELECT COALESCE(SUM(rows),0), COUNT(*), COALESCE(SUM(bytes),0) FROM ops.lake_manifest"
        ).fetchone()
        uk_rows = con.execute(
            "SELECT COALESCE(SUM(rows),0) FROM ops.lake_manifest WHERE source = 'uk_ch'"
        ).fetchone()[0]
        bronze_sources = con.execute(
            "SELECT COUNT(DISTINCT source) FROM ops.lake_manifest"
        ).fetchone()[0]
        latest_loaded = con.execute("SELECT MAX(loaded_at) FROM ops.lake_manifest").fetchone()[0]

        s_rows, s_active, s_closed, s_unknown, s_email, s_email_usable, s_phone, s_website, s_sns, s_geo = con.execute(
            "SELECT COALESCE(SUM(rows),0), COALESCE(SUM(active),0), COALESCE(SUM(closed),0), "
            "COALESCE(SUM(unknown_status),0), COALESCE(SUM(has_email),0), COALESCE(SUM(email_active),0), "
            "COALESCE(SUM(has_phone),0), COALESCE(SUM(has_website),0), COALESCE(SUM(has_sns),0), "
            "COALESCE(SUM(has_geo),0) FROM ops.silver_stats"
        ).fetchone()
        silver_countries = con.execute("SELECT COUNT(DISTINCT cc) FROM ops.silver_stats").fetchone()[0]
        active_dup_removed = con.execute(
            "SELECT COALESCE(SUM(active_dup_removed),0) FROM ops.silver_dedupe"
        ).fetchone()[0]

        q_rows, q_bytes, q_parts = con.execute(
            "SELECT COALESCE(SUM(queue_web_no_email),0), COALESCE(SUM(queue_bytes),0), "
            "COALESCE(SUM(queue_parts),0) FROM ops.mining_queue_summary"
        ).fetchone()
        q_countries = con.execute(
            "SELECT COUNT(*) FROM ops.mining_queue_summary WHERE queue_web_no_email > 0"
        ).fetchone()[0]
        q_top = con.execute(
            "SELECT cc, queue_web_no_email FROM ops.mining_queue_summary "
            "WHERE queue_web_no_email > 0 ORDER BY queue_web_no_email DESC LIMIT 3"
        ).fetchall()
    finally:
        con.close()

    with open(state / "lake_carry_cursor.json", encoding="utf-8") as f:
        carry = json.load(f)
    with open(state / "supabase_load_cursor.json", encoding="utf-8") as f:
        canary = json.load(f)

    ct = carry.get("totals") or {}
    ctry = carry.get("by_country") or {}

    now = dt.datetime.now().astimezone()
    now_kst = now.astimezone(KST)

    def _iso(v):
        if not v:
            return None
        if isinstance(v, dt.datetime):
            return v.replace(tzinfo=dt.timezone.utc).isoformat().replace("+00:00", "Z")
        return str(v)

    silver_active_unique = int(s_active) - int(active_dup_removed)

    snap = {
        "schema": "admin-global-lake-stats/v1",
        "generated_at": now_kst.isoformat(timespec="seconds"),
        "generated_at_utc": now.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "source": "work/global-lake/state (lake.duckdb · lake_carry_cursor.json · supabase_load_cursor.json)",
        "bronze": {
            "rows": int(bronze_rows),
            "files": int(bronze_files),
            "bytes": int(bronze_bytes),
            "sources": int(bronze_sources),
            "rows_p1_p3": int(bronze_rows) - int(uk_rows),
            "rows_p4_uk_ch": int(uk_rows),
            "latest_loaded_at": _iso(latest_loaded),
            "note": "P1~P3 + P4(UK Companies House 5,701,004행)",
        },
        "silver": {
            "entities": int(s_rows),
            "active": int(s_active),
            "closed": int(s_closed),
            "unknown": int(s_unknown),
            "active_dup_removed": int(active_dup_removed),
            "active_unique": silver_active_unique,
            "email": int(s_email),
            "email_usable": int(s_email_usable),
            "phone": int(s_phone),
            "website": int(s_website),
            "sns": int(s_sns),
            "geo": int(s_geo),
            "countries": int(silver_countries),
            "scope_note": "P1~P3(492,190,666행) 기준 · P4 UK CH 5,701,004행은 silver 미반영",
        },
        "queue": {
            "rows": int(q_rows),
            "countries": int(q_countries),
            "bytes": int(q_bytes),
            "parts": int(q_parts),
            "top": [{"cc": r[0], "rows": int(r[1])} for r in q_top],
            "path": "gold/mining_queue_v1/queue_web_no_email",
        },
        "operating": {
            "lake_carry": {
                "updated_at": carry.get("updated_at"),
                "attempted": int(ct.get("attempted", 0)),
                "crawl_ok": int(ct.get("crawl_ok", 0)),
                "crawl_failed": int(ct.get("crawl_failed", 0)),
                "email_found": int(ct.get("email_found", 0)),
                "sns_found": int(ct.get("sns_found", 0)),
                "contact_found": int(ct.get("contact_found", 0)),
                "phone_only": int(ct.get("phone_only", 0)),
                "no_contact": int(ct.get("no_contact", 0)),
                "inserted": int(ct.get("inserted", 0)),
                "insert_bytes": int(ct.get("insert_bytes", 0)),
                "dup409": int(ct.get("dup409", 0)),
                "insert_failed": int(ct.get("insert_failed", 0)),
                "countries": sorted(ctry.keys()),
                "path": "work/email-sns-enricher/lake_carry.py → mined_leads",
            },
            "canary_load": {
                "inserted": int((canary.get("totals") or {}).get("inserted", 0)),
                "updated_at": canary.get("updated_at"),
                "note": "load_lake_to_supabase.py 초기 카나리(별도 · 위 lake_carry 누적에 미포함)",
            },
        },
    }
    return snap


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lake-root", default=os.environ.get("GLOBAL_LAKE_ROOT", str(DEFAULT_LAKE)))
    ap.add_argument("--out", default=str(REPO / "admin" / "global-lake-stats.json"))
    args = ap.parse_args()
    snap = build(Path(args.lake_root))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", out)
    print(json.dumps({
        "generated_at": snap["generated_at"],
        "bronze_rows": snap["bronze"]["rows"],
        "silver_active_unique": snap["silver"]["active_unique"],
        "queue_rows": snap["queue"]["rows"],
        "lake_carry_inserted": snap["operating"]["lake_carry"]["inserted"],
        "lake_carry_bytes": snap["operating"]["lake_carry"]["insert_bytes"],
        "lake_carry_attempted": snap["operating"]["lake_carry"]["attempted"],
        "lake_carry_updated_at": snap["operating"]["lake_carry"]["updated_at"],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

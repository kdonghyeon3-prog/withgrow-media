"""주간 인스타 리포트 (Instagram API insights).

  python3 -I scripts/ig_report.py [--days 7]
팔로워 수, 최근 게시물별 도달·좋아요·댓글·저장·공유(보내기)와 '도달 대비 보내기'를 표로 출력하고
reports/YYYY-MM-DD.md 로 저장합니다. 지난 리포트가 있으면 팔로워 증감도 계산합니다.
"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ig_comments import call, account_id  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
METRICS = "reach,likes,comments,saved,shares,total_interactions"


def insights(mid, mtype):
    ms = METRICS + (",views" if mtype in ("VIDEO", "REELS") else "")
    try:
        d = call("GET", f"{mid}/insights", {"metric": ms})
    except SystemExit:
        d = call("GET", f"{mid}/insights", {"metric": METRICS})
    return {x["name"]: (x.get("values") or [{}])[0].get("value", 0) for x in d.get("data", [])}


def main():
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 7
    uid = account_id()
    acct = call("GET", uid, {"fields": "followers_count,media_count,username"})
    since = datetime.now(timezone.utc) - timedelta(days=days)
    media = call("GET", f"{uid}/media",
                 {"fields": "id,timestamp,permalink,caption,media_type,media_product_type", "limit": 30})["data"]
    rows = []
    for m in media:
        if datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") < since:
            continue
        kind = "릴스" if m.get("media_product_type") == "REELS" else ("캐러셀" if m["media_type"] == "CAROUSEL_ALBUM" else "사진")
        i = insights(m["id"], m.get("media_product_type"))
        reach = i.get("reach", 0) or 0
        rows.append({"date": m["timestamp"][:10], "kind": kind,
                     "title": (m.get("caption") or "").split("\n")[0][:30], "link": m["permalink"],
                     "reach": reach, "likes": i.get("likes", 0), "comments": i.get("comments", 0),
                     "saved": i.get("saved", 0), "shares": i.get("shares", 0),
                     "share_rate": round(100 * (i.get("shares", 0) or 0) / reach, 2) if reach else 0})
    prev = sorted((ROOT / "reports").glob("*.md"))
    prev_f = None
    if prev:
        mm = re.search(r"팔로워: (\d+)", prev[-1].read_text())
        prev_f = int(mm.group(1)) if mm else None
    today = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
    f = acct.get("followers_count", 0)
    diff = f" ({f - prev_f:+d})" if prev_f is not None else ""
    out = [f"# 주간 리포트 {today} (최근 {days}일)", "", f"팔로워: {f}{diff} · 전체 게시물 {acct.get('media_count')}", "",
           "| 날짜 | 종류 | 첫 줄 | 도달 | 좋아요 | 댓글 | 저장 | 보내기 | 도달 대비 보내기 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: r["share_rate"], reverse=True):
        out.append(f"| {r['date']} | {r['kind']} | [{r['title']}]({r['link']}) | {r['reach']} | {r['likes']} | "
                   f"{r['comments']} | {r['saved']} | {r['shares']} | {r['share_rate']}% |")
    if not rows:
        out.append("| - | - | 이번 기간 게시물 없음 | | | | | | |")
    text = "\n".join(out) + "\n"
    if "--dry-run" not in sys.argv:
        (ROOT / "reports" / f"{today}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()

"""댓글 키워드 → DM 자동 발송 (Instagram private reply).

  python3 -I scripts/ig_dm.py --keyword 가이드 [--days 7] [--send]
최근 게시물 댓글 중 키워드가 들어간 댓글을 찾아, 그 사람에게 DM(비공개 답장)으로 메시지를 보냅니다.
기본은 미리보기(dry-run). --send 를 붙여야 실제로 보냅니다.

- 메시지: products/dm_message.txt ({url} 자리에 링크)
- 이미 보낸 댓글은 posts/dm_log.jsonl 에 기록 → 중복 발송 안 함
- 인스타 규칙: 댓글 1개당 비공개 답장 1번, 댓글 후 7일 안에만 가능
- 링크 포함 DM은 이 스크립트만 (댓글 공개 답글에는 링크 금지 규칙 유지)
"""
import json, sys, urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ig_comments import call, account_id, comments, ME  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "posts" / "dm_log.jsonl"
PDF_URL = ("https://raw.githubusercontent.com/kdonghyeon3-prog/withgrow-media/claude/cool-albattani-nm9n67/"
           + urllib.parse.quote("products/7day-guide/WithGrow_7일_행동가이드.pdf"))


def sent_ids():
    if not LOG.exists():
        return set()
    return {json.loads(l)["comment_id"] for l in LOG.read_text().splitlines() if l.strip()}


def main():
    a = sys.argv
    kw = a[a.index("--keyword") + 1] if "--keyword" in a else "가이드"
    days = int(a[a.index("--days") + 1]) if "--days" in a else 7
    send = "--send" in a
    msg = (ROOT / "products" / "dm_message.txt").read_text().strip().replace("{url}", PDF_URL)
    uid = account_id()
    since = datetime.now(timezone.utc) - timedelta(days=min(days, 7))
    done = sent_ids()
    media = call("GET", f"{uid}/media", {"fields": "id,timestamp,permalink", "limit": 25})["data"]
    todo = []
    for m in media:
        for c in comments(m["id"]):
            ts = datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if ts < since or c.get("username") == ME or c["id"] in done:
                continue
            if kw.replace(" ", "") in (c.get("text") or "").replace(" ", ""):
                todo.append({"comment_id": c["id"], "user": c.get("username"), "text": c.get("text"),
                             "post": m["permalink"]})
    print(json.dumps({"keyword": kw, "to_send": todo, "message": msg}, ensure_ascii=False, indent=1))
    if not send:
        print("dry run: --send 를 붙여야 실제로 보냅니다")
        return
    for t in todo:
        r = call("POST", f"{uid}/messages", {"recipient": json.dumps({"comment_id": t["comment_id"]}),
                                            "message": json.dumps({"text": msg}, ensure_ascii=False)})
        t["at"] = datetime.now(timezone.utc).isoformat()
        t["result"] = r
        with LOG.open("a") as f:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
        print("sent:", t["user"], r)


if __name__ == "__main__":
    main()

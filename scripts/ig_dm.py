"""댓글 키워드 → DM 자동 발송 (Instagram private reply). 보통은 scripts/flow.py 가 부릅니다.

  IG_ACCOUNT=<계정> python3 -I scripts/ig_dm.py --keyword 하나 --message <글.txt> --since 2027-01-01 [--post <게시물 주소>] [--send]
댓글이 키워드 '그 말만'일 때(띄어쓰기·문장부호·이모지는 무시) 그 사람에게 DM을 한 번 보냅니다.
기본은 미리보기. --send 를 붙여야 실제로 보냅니다.

- 인스타 규칙: 댓글 1개당 DM 1번, 댓글 뒤 7일 안. 그다음 글은 상대가 답한 뒤에만.
- 같은 사람에게는 같은 글을 한 번만 보냄(댓글을 여러 개 달아도).
- 보낸 기록은 저장소가 아니라 프로젝트 파일에만 (저장소는 공개). 사람은 알아볼 수 없는 값으로 바꿔 적음.
"""
import argparse, hashlib, json, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ig_comments import call, account_id, ME  # noqa: E402

STATE = Path(os.environ.get("FLOW_STATE", "/mnt/project-files/flows"))
MAX_LEN = 1000
PER_RUN = 20


def norm(t):
    return re.sub(r"[\W_]+", "", t or "").lower()


def who(name, msg):
    return hashlib.sha256(f"{ME}|{name}|{msg}".encode()).hexdigest()[:20]


def all_comments(media_id):
    """댓글 전부 (50개씩 넘겨 가며)."""
    out, params = [], {"fields": "id,text,username,timestamp", "limit": 50}
    while True:
        d = call("GET", f"{media_id}/comments", params)
        out += d.get("data", [])
        after = d.get("paging", {}).get("cursors", {}).get("after")
        if not (after and d.get("paging", {}).get("next")):
            return out
        params["after"] = after


def pick(comments, keyword, since, sent, msg):
    """보낼 댓글만 고름: 내 댓글 X, 기간 밖 X, 키워드만 적은 것, 한 사람에 한 번."""
    seen, todo = set(sent), []
    for c in sorted(comments, key=lambda c: c["timestamp"]):
        name = c.get("username")
        if not name or name == ME or norm(c.get("text")) != norm(keyword):
            continue
        if datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z") < since:
            continue
        w = who(name, msg)
        if c["id"] in seen or w in seen:
            continue
        seen |= {c["id"], w}
        todo.append({"comment_id": c["id"], "who": w})
    return todo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keyword", required=True); ap.add_argument("--message", required=True)
    ap.add_argument("--since", required=True, help="YYYY-MM-DD, 이날(한국 시간) 뒤에 달린 댓글만")
    ap.add_argument("--post", help="이 게시물의 댓글만")
    ap.add_argument("--send", action="store_true")
    a = ap.parse_args()
    if not norm(a.keyword):
        sys.exit("키워드가 비어 있습니다")
    msg = Path(a.message).read_text(encoding="utf-8").strip()
    if not 0 < len(msg) <= MAX_LEN:
        sys.exit(f"DM 글이 {len(msg)}자입니다: 1~{MAX_LEN}자로 맞춰 주세요")
    if not STATE.is_dir():
        sys.exit(f"보낸 기록 폴더가 없습니다: {STATE} (두 번 보낼 수 있어 멈춤)")
    log = STATE / "dm_sent.jsonl"
    sent = set()
    if log.exists():
        for line in log.read_text().splitlines():
            if line.strip():
                r = json.loads(line); sent |= {r["comment_id"], r["who"]}
    start = datetime.strptime(a.since + "+0900", "%Y-%m-%d%z")
    since = max(start, datetime.now(timezone.utc) - timedelta(days=7))
    uid = account_id()
    media = call("GET", f"{uid}/media", {"fields": "id,permalink", "limit": 50})["data"]
    if a.post:
        media = [m for m in media if m["permalink"].rstrip("/") == a.post.rstrip("/")]
        if not media:
            sys.exit("그 게시물을 최근 50개에서 찾지 못했습니다")
    todo = pick([c for m in media for c in all_comments(m["id"])], a.keyword, since, sent, msg)
    print(f"@{ME} | 키워드 '{a.keyword}' | 보낼 사람 {len(todo)}명")
    if not a.send:
        print("미리보기: 보내지 않음")
        return
    fails = 0
    for t in todo[:PER_RUN]:
        # 먼저 적고 보냄: 중간에 끊겨도 두 번 가지 않게
        before = log.read_text() if log.exists() else ""
        with log.open("a") as f:
            f.write(json.dumps({**t, "at": datetime.now(timezone.utc).isoformat()}) + "\n")
        try:
            call("POST", f"{uid}/messages", {"recipient": json.dumps({"comment_id": t["comment_id"]}),
                                             "message": json.dumps({"text": msg}, ensure_ascii=False)})
        except SystemExit as e:
            if "API error 4" not in str(e):
                raise  # 보내졌는지 알 수 없음 → 기록을 남기고 멈춤
            log.write_text(before)  # 인스타가 거절함 = 안 보내짐
            fails += 1
            print("못 보냄", t["comment_id"], e)
            if fails == 2:
                sys.exit("두 번 거절당해 멈춥니다. 연결과 권한을 확인하세요")
            continue
        print("보냄", t["comment_id"])
    if len(todo) > PER_RUN:
        print(f"{len(todo) - PER_RUN}명 남음: 다음 실행 때 보냄")


if __name__ == "__main__":
    main()

"""인스타 댓글 자동 답글 도구 (Instagram API, 시스템 사용자 토큰).

명령:
  python3 -I scripts/ig_comments.py pending [--days 7]          아직 답글 안 단 댓글 목록 (JSON)
  python3 -I scripts/ig_comments.py reply <댓글ID> <파일> [--dry-run]   댓글에 답글 (파일 내용 = 답글)

안전장치:
- 내(withgrow__) 댓글, 이미 내가 답글 단 댓글은 pending 에 안 나오고 reply 도 거절 (API에서 직접 확인).
- 빈 답글, 300자 초과, 링크(http) 포함 답글은 거절.
- 네트워크 오류·5xx 는 최대 4번 재시도.
인증: 환경의 네트워크 시크릿이 graph.facebook.com 요청에 토큰을 넣어 줍니다. 토큰을 파일에 적지 마세요.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

API = "https://graph.facebook.com/v23.0"
ME = os.environ.get("IG_ACCOUNT", "withgrow__")
MAX_LEN = 300


def call(method, path, params=None):
    params = dict(params or {})
    tok = os.environ.get("IG_TOKEN")
    if tok:
        params["access_token"] = tok
    url, data = f"{API}/{path}", None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, method=method)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:500]
            if e.code >= 500 and attempt < 3:
                time.sleep(2 ** attempt); continue
            sys.exit(f"API error {e.code} on {path}: {body}")
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(2 ** attempt); continue
            sys.exit(f"network error on {path}: {e}")


def account_id():
    accts = call("GET", "me/assigned_instagram_accounts", {"fields": "id,username"}).get("data", [])
    uid = next((a["id"] for a in accts if a.get("username") == ME), None)
    return uid or sys.exit(f"@{ME} 인스타가 연결돼 있지 않습니다")


def comments(media_id):
    out, params = [], {"fields": "id,text,username,timestamp,replies{username,text}", "limit": 50}
    d = call("GET", f"{media_id}/comments", params)
    out += d.get("data", [])
    return out


def answered(c):
    return any(r.get("username") == ME for r in (c.get("replies") or {}).get("data", []))


def cmd_pending(days):
    uid = account_id()
    since = datetime.now(timezone.utc) - timedelta(days=days)
    media = call("GET", f"{uid}/media", {"fields": "id,timestamp,permalink,caption", "limit": 25})["data"]
    pending = []
    for m in media:
        if datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") < since:
            continue
        for c in comments(m["id"]):
            if c.get("username") == ME or answered(c):
                continue
            pending.append({"comment_id": c["id"], "user": c.get("username"), "text": c.get("text"),
                            "at": c.get("timestamp"), "post": m.get("permalink"),
                            "post_caption_start": (m.get("caption") or "")[:60]})
    print(json.dumps(pending, ensure_ascii=False, indent=1))


def cmd_reply(cid, path, dry):
    msg = open(path, encoding="utf-8").read().strip()
    if not msg:
        sys.exit("빈 답글")
    if len(msg) > MAX_LEN:
        sys.exit(f"{len(msg)}자: {MAX_LEN}자 초과")
    if "http" in msg.lower():
        sys.exit("링크 포함 답글 거절")
    c = call("GET", cid, {"fields": "id,username,text,replies{username,text}"})
    if c.get("username") == ME:
        sys.exit("내 댓글에는 답글 안 함")
    if answered(c):
        sys.exit("이미 답글 단 댓글")
    print(f"@{c.get('username')}: {c.get('text')}\n→ {msg}")
    if dry:
        print("dry run: 게시 안 함"); return
    r = call("POST", f"{cid}/replies", {"message": msg})
    print("REPLIED", r.get("id"))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "pending":
        cmd_pending(int(a[a.index("--days") + 1]) if "--days" in a else 7)
    elif a[0] == "reply" and len(a) >= 3:
        cmd_reply(a[1], a[2], "--dry-run" in a)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()

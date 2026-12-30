"""Threads 자동 운영 도구 (공식 Threads API).

명령:
  python3 -I scripts/threads.py check                 계정·토큰 확인
  python3 -I scripts/threads.py post  <파일> [--dry-run]   글 게시 (파일 내용 = 글, 500자 이내)
  python3 -I scripts/threads.py pending [--days 3]    아직 답글 안 단 댓글 목록 (JSON)
  python3 -I scripts/threads.py reply <댓글ID> <파일> [--dry-run]  댓글에 답글
  python3 -I scripts/threads.py source <내글ID> <파일> [--dry-run]  내 글에 출처 답글 1개

안전장치:
- 500자 초과, 빈 글은 거절.
- 최근 내 글과 같은 내용이면 게시하지 않음 (중복 게시 방지).
- 이미 내가 답글 단 댓글은 pending 에 나오지 않고, reply 도 거절 (상태를 API에서 직접 확인).
- 네트워크 오류·5xx 는 최대 4번 재시도.
인증: 환경의 네트워크 시크릿이 graph.threads.net(새 계정은 graph.threads.com) 요청에 토큰을 넣어 줍니다.
      THREADS_TOKEN 환경변수가 있으면 그것을 대신 씁니다. 토큰을 파일에 적지 마세요.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

# 계정마다 주소를 나눠 토큰이 섞이지 않게 함 (두 주소 다 메타 공식 주소, 네트워크 시크릿은 주소별로 하나).
# withgrow__ = graph.threads.net, 새 계정 = graph.threads.com. 새 계정은 THREADS_ACCOUNT=makewhatuwant__ 를 붙임.
ACCOUNT = os.environ.get("THREADS_ACCOUNT", "withgrow__")
API = f"https://graph.threads.{'net' if ACCOUNT == 'withgrow__' else 'com'}/v1.0"
MAX_LEN = 500


def call(method, path, params=None):
    params = dict(params or {})
    tok = os.environ.get("THREADS_TOKEN")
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
            # 4279009 = 방금 만든 글이 아직 서버에 안 퍼짐(게시 안 된 상태) → 기다렸다 다시
            if "4279009" in body and attempt < 3:
                time.sleep(20)
                continue
            if e.code >= 500 and attempt < 3:
                time.sleep(2 ** attempt * 3)
                continue
            sys.exit(f"API 오류 {e.code} ({path}): {body}")
        except urllib.error.URLError as e:
            if attempt < 3 and "403" not in str(e):  # 403 = 환경이 막은 주소, 다시 해도 같음
                time.sleep(2 ** attempt * 3)
                continue
            sys.exit(f"네트워크 오류 ({path}): {e}")


def me():
    return call("GET", "me", {"fields": "id,username"})


def read_text(path):
    text = open(path, encoding="utf-8").read().strip()
    if not text:
        sys.exit("빈 글입니다")
    if len(text) > MAX_LEN:
        sys.exit(f"{len(text)}자: {MAX_LEN}자 이내로 줄여 주세요")
    return text


def my_recent_posts(limit=25):
    return call("GET", "me/threads", {"fields": "id,text,timestamp,permalink", "limit": limit}).get("data", [])


def publish(params):
    c = call("POST", "me/threads", {"media_type": "TEXT", **params})
    cid = c["id"]
    for _ in range(12):
        st = call("GET", cid, {"fields": "status,error_message"})
        if st.get("status") == "FINISHED":
            break
        if st.get("status") in ("ERROR", "EXPIRED"):
            sys.exit(f"컨테이너 실패: {st}")
        time.sleep(5)
    pub = call("POST", "me/threads_publish", {"creation_id": cid})
    info = call("GET", pub["id"], {"fields": "permalink"})
    return pub["id"], info.get("permalink")


def cmd_check():
    m = me()
    print(f"OK 계정 @{m.get('username')} (id {m.get('id')})")


def cmd_post(path, dry):
    text = read_text(path)
    norm = " ".join(text.split())
    for p in my_recent_posts():
        if " ".join((p.get("text") or "").split()) == norm:
            sys.exit(f"이미 게시된 글입니다: {p.get('permalink')}")
    if dry:
        print(f"dry run: {len(text)}자, 중복 없음. 게시하지 않음")
        return
    pid, link = publish({"text": text})
    print("게시 완료", pid, link)


def conversation(post_id):
    out, params = [], {"fields": "id,text,username,timestamp,replied_to,root_post", "limit": 100}
    res = call("GET", f"{post_id}/conversation", params)
    out += res.get("data", [])
    return out


def cmd_pending(days):
    my = me()
    mine = my.get("username")
    since = datetime.now(timezone.utc) - timedelta(days=days)
    pending = []
    for p in my_recent_posts():
        ts = datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        if ts < since:
            continue
        conv = conversation(p["id"])
        answered = {(c.get("replied_to") or {}).get("id") for c in conv if c.get("username") == mine}
        for c in conv:
            if c.get("username") == mine or c["id"] in answered:
                continue
            pending.append({"comment_id": c["id"], "user": c.get("username"), "text": c.get("text"),
                            "post": (p.get("text") or "")[:80]})
    print(json.dumps(pending, ensure_ascii=False, indent=1))


def cmd_reply(cid, path, dry):
    text = read_text(path)
    my = me()
    target = call("GET", cid, {"fields": "id,root_post,username"})
    if target.get("username") == my.get("username"):
        sys.exit("내 글에는 답글을 달지 않습니다")
    root = (target.get("root_post") or {}).get("id")
    if root:
        for c in conversation(root):
            if c.get("username") == my.get("username") and (c.get("replied_to") or {}).get("id") == cid:
                sys.exit("이미 답글을 단 댓글입니다")
    if dry:
        print(f"dry run: {len(text)}자 답글, 중복 없음")
        return
    rid, link = publish({"text": text, "reply_to_id": cid})
    print("답글 완료", rid, link)


def cmd_source(pid, path, dry):
    """내 글에 출처 답글 1개 (이미 내 답글이 있으면 거절)."""
    text = read_text(path)
    my = me()
    target = call("GET", pid, {"fields": "id,username"})
    if target.get("username") != my.get("username"):
        sys.exit("내 글에만 출처 답글을 답니다")
    for c in conversation(pid):
        if c.get("username") == my.get("username") and (c.get("replied_to") or {}).get("id") == pid:
            sys.exit("이미 내 답글이 있습니다")
    if dry:
        print(f"dry run: {len(text)}자 출처 답글, 중복 없음")
        return
    rid, link = publish({"text": text, "reply_to_id": pid})
    print("출처 답글 완료", rid, link)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    dry = "--dry-run" in a
    a = [x for x in a if x != "--dry-run"]
    if a[0] == "check":
        cmd_check()
    elif a[0] == "post" and len(a) == 2:
        cmd_post(a[1], dry)
    elif a[0] == "pending":
        cmd_pending(int(a[a.index("--days") + 1]) if "--days" in a else 3)
    elif a[0] == "reply" and len(a) == 3:
        cmd_reply(a[1], a[2], dry)
    elif a[0] == "source" and len(a) == 3:
        cmd_source(a[1], a[2], dry)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()

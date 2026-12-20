"""스레드 답 안 한 댓글을 나이(분)와 함께 보여 줌. 사용: python3 -I scripts/threads_due.py [--days 3] [--min 15]"""
import sys, os, argparse
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import threads as t

ap = argparse.ArgumentParser(); ap.add_argument("--days", type=int, default=3); ap.add_argument("--min", type=int, default=15)
a = ap.parse_args()
mine = t.me()["username"]; now = datetime.now(timezone.utc)
for p in t.my_recent_posts():
    if datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z") < now - timedelta(days=a.days):
        continue
    conv = t.conversation(p["id"])
    ans = {(c.get("replied_to") or {}).get("id") for c in conv if c.get("username") == mine}
    for c in conv:
        if c.get("username") == mine or c["id"] in ans:
            continue
        age = int((now - datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z")).total_seconds() // 60)
        par = (c.get("replied_to") or {}).get("id")
        ctx = "" if par == p["id"] else " [내 답글/다른 댓글에 단 답]"
        flag = "OK " if age >= a.min else "WAIT"
        print(f"{flag} {c['id']} {age}분{ctx} | {(c.get('text') or '').replace(chr(10), ' ')[:200]} | 글: {(p.get('text') or '')[:30].replace(chr(10), ' ')}")

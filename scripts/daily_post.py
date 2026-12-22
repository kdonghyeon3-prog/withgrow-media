"""매일 예약 게시: posts/queue.json 에서 오늘(한국 시간) 올릴, H님이 승인한 항목만 게시.

Usage: python3 -I scripts/daily_post.py [--dry-run] [--date YYYY-MM-DD]

posts/queue.json:
[{"date": "2026-12-18", "folder": "plan-v7", "type": "carousel", "approved": true},
 {"date": "2026-12-18", "folder": "reels/r001-tomorrow", "type": "reel", "approved": false}]
- approved 가 true 인 것만 올림 (처음 2주는 H님 "올려" 후에 Claude가 true로 바꿈).
- "time": "HH:MM"(한국 시간, 없으면 18:47)이 지난 것 중 이른 순서로 2개까지 올림(여러 장 1 + 한 장짜리 1) → 하루 여러 번 실행해 나눠 올림. --all 이면 모두.
- 올린 항목은 "posted": "<permalink>" 로 표시. 같은 항목을 두 번 올리지 않음.
"""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

Q = "posts/queue.json"


def main():
    dry = "--dry-run" in sys.argv
    now = datetime.now(timezone.utc) + timedelta(hours=9)
    today, clock = now.strftime("%Y-%m-%d"), (now + timedelta(minutes=10)).strftime("%H:%M")
    if "--date" in sys.argv:
        today, clock = sys.argv[sys.argv.index("--date") + 1], "99"
    q = json.load(open(Q, encoding="utf-8")) if os.path.exists(Q) else []
    todo = [x for x in q if x["date"] == today and not x.get("posted")]
    if "--all" not in sys.argv:
        todo = sorted((x for x in todo if x.get("approved") and x.get("time", "18:47") <= clock), key=lambda x: x.get("time", "18:47"))[:2]
    if not todo:
        print(f"{today}: 올릴 항목 없음"); return
    for x in todo:
        if not x.get("approved"):
            print(f"승인 안 됨, 건너뜀: {x['folder']} ({x['type']})"); continue
        cmd = ["python3", "-I", "scripts/publish.py", x["folder"]]
        if x["type"] == "reel":
            cmd.append("--reel")
        if dry:
            cmd.append("--dry-run")
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(r.stdout.strip(), r.stderr.strip()[-500:])
        if not dry and r.returncode == 0:
            link = next((l.split()[-1] for l in r.stdout.splitlines() if l.startswith("PUBLISHED")), "ok")
            x["posted"] = link
    if not dry:
        json.dump(q, open(Q, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

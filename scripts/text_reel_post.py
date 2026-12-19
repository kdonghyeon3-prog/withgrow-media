"""글 릴스 자동 게시: posts/text_reel_queue.json 에서 아직 안 올린 첫 항목을 릴스로 올림.

Usage: python3 -I scripts/text_reel_post.py [--dry-run]
남은 항목 수를 마지막 줄에 출력(3개 이하이면 새로 만들 때).
"""
import json, subprocess, sys

Q = "posts/text_reel_queue.json"


def main():
    dry = "--dry-run" in sys.argv
    q = json.load(open(Q, encoding="utf-8"))
    todo = [x for x in q if not x.get("posted")]
    if not todo:
        print("남은 글 릴스 없음: 새로 만들어야 함\nremaining 0"); return
    x = todo[0]
    cmd = ["python3", "-I", "scripts/publish.py", x["folder"], "--reel"] + (["--dry-run"] if dry else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip())
    if r.returncode == 0 and not dry:
        link = [l.split()[-1] for l in r.stdout.splitlines() if "instagram.com" in l]
        x["posted"] = link[-1] if link else "posted"
        json.dump(q, open(Q, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"remaining {len(todo) - (0 if dry or r.returncode else 1)}")
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()

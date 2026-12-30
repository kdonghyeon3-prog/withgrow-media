"""Publish a carousel folder to Instagram via the Instagram API (Unified login, system user token).

Usage: python3 -I scripts/publish.py <folder> [--dry-run] [--reel]
  <folder> holds NN_NN.jpg images (2-20, sorted) and caption.txt.
Images must already be pushed to the PUBLIC repo kdonghyeon3-prog/withgrow-media
on the branch in IG_REF (default: the current git branch).
If first_comment.txt exists it is posted as the first comment.
Auth: the system user token is injected by the environment's network secret for
graph.facebook.com (Authorization: Bearer ...). If IG_TOKEN is set it is sent instead.
"""
import json, os, sys, time, glob, urllib.request, urllib.parse, urllib.error

import subprocess
API = "https://graph.facebook.com/v23.0"
REF = os.environ.get("IG_REF") or subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() or "main"
ACCOUNT = os.environ.get("IG_ACCOUNT", "withgrow__")  # 새 계정은 scripts/flow.py 가 정해 줌
RAW = f"https://raw.githubusercontent.com/kdonghyeon3-prog/withgrow-media/{REF}/"

def call(method, path, params=None):
    params = dict(params or {})
    tok = os.environ.get("IG_TOKEN")
    if tok:
        params["access_token"] = tok
    url = f"{API}/{path}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"API error {e.code} on {path}: {e.read().decode()[:500]}")

def account_id():
    accts = call("GET", "me/assigned_instagram_accounts", {"fields": "id,username"}).get("data", [])
    uid = next((a["id"] for a in accts if a.get("username") == ACCOUNT), None)
    return uid or sys.exit(f"@{ACCOUNT} 인스타가 연결돼 있지 않습니다")

def wait_ready(cid):
    for _ in range(30):
        s = call("GET", cid, {"fields": "status_code,status"})
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"container {cid} failed: {s}")
        time.sleep(5)
    sys.exit(f"container {cid} not ready in time")

def main():
    folder = sys.argv[1].rstrip("/")
    dry = "--dry-run" in sys.argv
    if "--reel" in sys.argv:
        return reel(folder, dry)
    imgs = sorted(glob.glob(os.path.join(folder, "[0-9][0-9]_[0-9][0-9].jpg")))
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    rel = os.path.relpath(folder).replace(os.sep, "/")
    urls = [RAW + rel + "/" + os.path.basename(p) for p in imgs]
    if not 1 <= len(urls) <= 20:
        sys.exit(f"need 1-20 images, got {len(urls)}")
    uid = account_id()
    print("account:", ACCOUNT, uid, "| ref:", REF)
    for u in urls:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30) as r:
            assert r.status == 200, u
    print(f"{len(urls)} public image URLs OK")
    if dry:
        print("dry run: stop before creating containers")
        return
    if len(urls) == 1:  # 한 장짜리 게시물
        car = call("POST", f"{uid}/media", {"image_url": urls[0], "caption": caption})
    else:
        kids = []
        for u in urls:
            c = call("POST", f"{uid}/media", {"image_url": u, "is_carousel_item": "true"})
            kids.append(c["id"])
        for k in kids:
            wait_ready(k)
        car = call("POST", f"{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption})
    wait_ready(car["id"])
    pub = call("POST", f"{uid}/media_publish", {"creation_id": car["id"]})
    link = call("GET", pub["id"], {"fields": "permalink"}).get("permalink")
    print("PUBLISHED", pub["id"], link)
    fc = os.path.join(folder, "first_comment.txt")
    if os.path.exists(fc):
        msg = open(fc, encoding="utf-8").read().strip()
        if msg:
            c = call("POST", f"{pub['id']}/comments", {"message": msg})
            print("first comment:", c.get("id"))
    os.makedirs("posts", exist_ok=True)
    with open("posts/log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"folder": rel, "media_id": pub["id"], "permalink": link, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False) + "\n")

def reel(folder, dry):
    """--reel: <folder>/reel.mp4 + reel_caption.txt 를 릴스로 게시 (음악 없음)."""
    rel = os.path.relpath(folder).replace(os.sep, "/")
    url = RAW + rel + "/reel.mp4"
    cap = open(os.path.join(folder, "reel_caption.txt"), encoding="utf-8").read().strip()
    uid = account_id()
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
        assert r.status == 200, url
    print("account:", uid, "| video URL OK:", url)
    if dry:
        print("dry run: stop before creating container"); return
    c = call("POST", f"{uid}/media", {"media_type": "REELS", "video_url": url, "caption": cap,
                                       # H 2026-12-19: reels stay off the profile grid (Reels tab only); --grid to show
                                       "share_to_feed": "true" if "--grid" in sys.argv else "false"})
    for _ in range(60):
        s = call("GET", c["id"], {"fields": "status_code,status"})
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"reel container failed: {s}")
        time.sleep(5)
    pub = call("POST", f"{uid}/media_publish", {"creation_id": c["id"]})
    link = call("GET", pub["id"], {"fields": "permalink"}).get("permalink")
    print("PUBLISHED REEL", pub["id"], link)
    fc = os.path.join(folder, "first_comment.txt")
    if os.path.exists(fc) and open(fc, encoding="utf-8").read().strip():
        c = call("POST", f"{pub['id']}/comments", {"message": open(fc, encoding="utf-8").read().strip()})
        print("first comment:", c.get("id"))
    with open("posts/log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"folder": rel, "type": "reel", "media_id": pub["id"], "permalink": link, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

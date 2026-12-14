"""Publish a carousel folder to Instagram via the official Instagram API (Instagram Login).

Usage: python3 -I scripts/publish.py <folder> [--dry-run]
  <folder> holds NN_NN.jpg images (2-20, sorted) and caption.txt.
Images must already be pushed to the PUBLIC repo kdonghyeon3-prog/withgrow-media (main).
Auth: the access token is injected by the environment's network secret for
graph.instagram.com (Authorization: Bearer ...). If IG_TOKEN is set it is sent instead.
"""
import json, os, sys, time, glob, urllib.request, urllib.parse, urllib.error

API = "https://graph.instagram.com/v23.0"
RAW = "https://raw.githubusercontent.com/kdonghyeon3-prog/withgrow-media/main/"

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
    imgs = sorted(glob.glob(os.path.join(folder, "*.jpg")))
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    rel = os.path.basename(folder)
    urls = [RAW + rel + "/" + os.path.basename(p) for p in imgs]
    if not 2 <= len(urls) <= 20:
        sys.exit(f"need 2-20 images, got {len(urls)}")
    me = call("GET", "me", {"fields": "user_id,username"})
    uid = me["user_id"]
    print("account:", me.get("username"), uid)
    for u in urls:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30) as r:
            assert r.status == 200, u
    print(f"{len(urls)} public image URLs OK")
    if dry:
        print("dry run: stop before creating containers")
        return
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
    os.makedirs("posts", exist_ok=True)
    with open("posts/log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"folder": rel, "media_id": pub["id"], "permalink": link, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    main()

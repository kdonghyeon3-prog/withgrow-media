"""한 회분 돌리기: 스레드 글 → 인스타 캐러셀 → 스레드에 캐러셀 링크 → 자료 DM.

  python3 -I scripts/flow.py check flows/<이름>            글·이미지·연결 점검 (아무것도 올리지 않음)
  python3 -I scripts/flow.py link  flows/<이름>            연결 없이 쓰는 스레드 글쓰기 주소 (H님이 눌러서 직접 올림)
  python3 -I scripts/flow.py run   flows/<이름> [--send]   아직 안 한 것을 순서대로. --send 가 없으면 미리보기

폴더: flow.json · thread.txt · thread_link.txt({carousel} 자리에 주소) · carousel/(이미지, caption.txt, first_comment.txt) · dm.txt
flow.json: {"account": "인스타", "threads_account": "스레드", "keyword": "하나", "since": "YYYY-MM-DD",
            "approved": {"thread": false, "carousel": false, "comment_dm": false}}
- approved 는 H님이 "올려"라고 하신 것만 true. true 가 아니면 --send 를 붙여도 안 올림.
- 연결된 계정이 flow.json 의 계정과 다르면 멈춤 (옛 계정에 잘못 올리지 않게).
- 한 것은 프로젝트 파일(/mnt/project-files/flows/<이름>.json)에 적어 두 번 올리지 않음.
- comment_dm 은 '댓글'에 키워드를 남긴 사람용. 'DM'으로 키워드를 보낸 사람은 메타 비즈니스 스위트가 답함 (business/content-flow.md).
"""
import json, os, re, subprocess, sys, tempfile, urllib.parse
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from PIL import Image  # noqa: E402

STATE = Path(os.environ.get("FLOW_STATE", "/mnt/project-files/flows"))


def text(p):
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def problems(d, cfg):
    """올리기 전에 고칠 것 목록."""
    out = []
    th, dm, cap = text(d / "thread.txt"), text(d / "dm.txt"), text(d / "carousel/caption.txt")
    for name, t, limit in (("스레드 글", th, 500), ("DM 글", dm, 1000), ("캐러셀 본문", cap, 2200)):
        if not 0 < len(t) <= limit:
            out.append(f"{name} {len(t)}자 (1~{limit}자)")
    if "{carousel}" not in text(d / "thread_link.txt"):
        out.append("thread_link.txt 에 {carousel} 자리가 없음")
    imgs = sorted((d / "carousel").glob("[0-9][0-9]_[0-9][0-9].jpg"))
    if not 2 <= len(imgs) <= 10:
        out.append(f"캐러셀 {len(imgs)}장 (2~10장)")
    for p in imgs:
        with Image.open(p) as im:
            if im.format != "JPEG" or im.size != (1080, 1350):
                out.append(f"{p.name}: {im.format} {im.size} (JPEG 1080x1350)")
    if len(re.findall(r"#\S+", cap)) > 5:
        out.append("해시태그가 다섯 개를 넘음")
    if cfg["keyword"] not in cap:
        out.append(f"본문에 키워드 '{cfg['keyword']}' 안내가 없음")
    if "withgrow__" in (cfg["account"], cfg["threads_account"]):
        out.append("withgrow 에는 새 글을 올리지 않기로 함 (H님, 12/28)")
    return out


def child(cfg, *args):
    """다른 도구를 부름. 계정은 flow.json 의 것으로 못 박음."""
    ref = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    env = {**os.environ, "IG_ACCOUNT": cfg["account"], "THREADS_ACCOUNT": cfg["threads_account"], "IG_REF": ref}
    r = subprocess.run([sys.executable, "-I", *map(str, args)], capture_output=True, text=True, env=env, cwd=HERE.parent)
    return r.returncode, (r.stdout + r.stderr).strip()


def threads_ready(cfg):
    code, out = child(cfg, HERE / "threads.py", "check")
    name = re.search(r"@(\S+)", out)
    if code or not name:
        return f"스레드 연결 안 됨: {out[-120:]}"
    if name[1] != cfg["threads_account"]:
        return f"스레드가 @{name[1]}에 연결돼 있음 (필요한 계정 @{cfg['threads_account']})"
    return ""


def insta_ready(cfg):
    code, out = child(cfg, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import publish; publish.account_id()", HERE)
    return out[-160:] if code else ""


def link(d):
    return "https://www.threads.com/intent/post?text=" + urllib.parse.quote(text(d / "thread.txt"), safe="")


def run(d, cfg, send):
    bad = problems(d, cfg)
    if bad:
        sys.exit("먼저 고칠 것:\n- " + "\n- ".join(bad))
    if send and not STATE.is_dir():
        sys.exit(f"기록 폴더가 없습니다: {STATE} (두 번 올릴 수 있어 멈춤)")
    f = STATE / f"{d.name}.json"
    done = json.loads(f.read_text()) if f.exists() else {}
    ok = cfg["approved"]
    blocked = {"thread": threads_ready(cfg), "insta": insta_ready(cfg)}

    def step(key, label, approved, block, args, find):
        """한 단계. 하면 True."""
        if key in done:
            print(f"✓ {label}: 이미 함 {done[key].get('link', '')}"); return True
        why = "H님 확인 전" if not approved else block
        if why or not send:
            print(f"○ {label}: {why or '할 수 있음 (미리보기)'}"); return False
        # 먼저 '하는 중'이라고 적음: 끊긴 뒤 다시 돌려도 두 번 올리지 않게
        done[key] = {"at": datetime.now(timezone.utc).isoformat(), "link": "확인 필요"}
        f.write_text(json.dumps(done, ensure_ascii=False, indent=1))
        code, out = child(cfg, *args)
        hit = re.search(find, out)
        if not hit:
            sys.exit(f"{label} 멈춤. 앱에서 올라갔는지 보고, 안 올라갔으면 {f} 에서 '{key}'를 지우세요.\n{out[-500:]}")
        done[key].update(id=hit[1], link=hit[2])
        f.write_text(json.dumps(done, ensure_ascii=False, indent=1))
        print(f"✓ {label}: {hit[2]}" + (f"  (뒤에 문제: {out[-200:]})" if code else "")); return True

    th = step("thread", "스레드 글", ok["thread"], blocked["thread"],
              [HERE / "threads.py", "post", d / "thread.txt"], r"게시 완료 (\S+) (\S+)")
    ca = step("carousel", "캐러셀", ok["carousel"], blocked["insta"],
              [HERE / "publish.py", d / "carousel"], r"PUBLISHED (\S+) (\S+)")
    if th and ca:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as t:
            t.write(text(d / "thread_link.txt").replace("{carousel}", done["carousel"]["link"])); t.flush()
            step("thread_link", "스레드에 캐러셀 링크", ok["thread"], blocked["thread"],
                 [HERE / "threads.py", "source", done["thread"]["id"], t.name], r"출처 답글 완료 (\S+) (\S+)")
    else:
        print("○ 스레드에 캐러셀 링크: 앞의 둘이 끝난 뒤")
    why = "H님 확인 전" if not ok["comment_dm"] else blocked["insta"] or ("" if ca else "캐러셀이 올라간 뒤")
    if why:
        print(f"○ 댓글 '{cfg['keyword']}' DM: {why}"); return
    code, out = child(cfg, HERE / "ig_dm.py", "--keyword", cfg["keyword"], "--message", d / "dm.txt",
                      "--since", cfg["since"], "--post", done["carousel"]["link"], *(["--send"] if send else []))
    print(f"{'✗' if code else '✓'} 댓글 DM: {out}")
    if code:
        sys.exit(1)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("check", "link", "run"):
        sys.exit(__doc__)
    d = Path(sys.argv[2]).resolve()
    cfg = json.loads((d / "flow.json").read_text(encoding="utf-8"))
    if sys.argv[1] == "link":
        print(link(d)); return
    if sys.argv[1] == "run":
        run(d, cfg, "--send" in sys.argv); return
    bad = problems(d, cfg)
    print("내용:", "이상 없음" if not bad else "고칠 것\n- " + "\n- ".join(bad))
    print("스레드:", threads_ready(cfg) or "연결됨")
    print("인스타:", insta_ready(cfg) or "연결됨")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

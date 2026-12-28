"""컴퓨터에 있는 릴스 영상을 저장소에 올리지 않고 인스타로 바로 게시 (얼굴 나오는 영상용).

python3 -I scripts/post_reel.py <영상.mp4> <캡션.txt> [--account makewhatuwant__] [--comment 첫댓글.txt] [--cover-ms 9000] [--dry-run]
H님이 "올려" 하신 뒤에만 실행. 토큰은 환경 네트워크 시크릿(graph.facebook.com, rupload.facebook.com)이 넣어 줌.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish

p = argparse.ArgumentParser()
p.add_argument('video'); p.add_argument('caption')
p.add_argument('--account', default='makewhatuwant__')
p.add_argument('--comment'); p.add_argument('--cover-ms', type=int)
p.add_argument('--dry-run', action='store_true')
a = p.parse_args()

caption = open(a.caption, encoding='utf-8').read().strip()
comment = open(a.comment, encoding='utf-8').read().strip() if a.comment else None
size = os.path.getsize(a.video)
accts = publish.call('GET', 'me/assigned_instagram_accounts', {'fields': 'id,username'})['data']
uid = next((x['id'] for x in accts if x.get('username') == a.account), None)
if not uid:
    sys.exit(f"@{a.account} 아직 연결 안 됨. 지금 연결된 계정: {[x.get('username') for x in accts]}")
print('계정', a.account, '| 영상', a.video, round(size / 1e6, 1), 'MB | 캡션', repr(caption), '| 첫 댓글', repr(comment))
if a.dry_run:
    sys.exit('dry run: 게시하지 않음')

q = {'media_type': 'REELS', 'upload_type': 'resumable', 'caption': caption, 'share_to_feed': 'true'}
if a.cover_ms is not None:
    q['thumb_offset'] = a.cover_ms
c = publish.call('POST', f'{uid}/media', q)
uri = c.get('uri') or f"https://rupload.facebook.com/ig-api-upload/v23.0/{c['id']}"
assert uri.startswith('https://rupload.facebook.com/'), uri
req = urllib.request.Request(uri, data=open(a.video, 'rb').read(), method='POST',
                             headers={'offset': '0', 'file_size': str(size), 'Content-Type': 'application/octet-stream'})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        print('보냄', json.load(r))
except urllib.error.HTTPError as e:
    sys.exit(f'영상 보내기 실패 {e.code}: {e.read().decode()[:400]}')
publish.wait_ready(c['id'])
m = publish.call('POST', f'{uid}/media_publish', {'creation_id': c['id']})
link = publish.call('GET', m['id'], {'fields': 'permalink'}).get('permalink')
print('게시됨', link)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../posts/log.jsonl'), 'a', encoding='utf-8') as f:
    f.write(json.dumps({'account': a.account, 'type': 'reel', 'media_id': m['id'], 'permalink': link, 'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, ensure_ascii=False) + '\n')
if comment:
    print('첫 댓글', publish.call('POST', f"{m['id']}/comments", {'message': comment}))

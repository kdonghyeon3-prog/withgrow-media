# withgrow-media

WithGrow(@withgrow__) 콘텐츠·자동화 저장소. 작업 기준은 `CLAUDE.md`, 브랜드 기준은 `WITHGROW.md`.
(공개 저장소: 인스타 API가 raw URL로 이미지를 가져감. 토큰·개인정보는 절대 넣지 않음.)

## 폴더

| 폴더 | 무엇 |
|---|---|
| `carousels/` | 캐러셀 게시물 하나 = 폴더 하나 (`NN_NN.jpg`, `caption.txt`, `first_comment.txt`, spec). `_archive/` = 안 쓰는 옛 버전 |
| `reels/` | 글 릴스 `t0NN-<주제>/` (`text_reel.json` → `reel.mp4`, `reel_caption.txt`), `captions_for_H.md`(H님 게시용 캡션). `_drafts/` = 촬영 릴스 대본·초안, `_archive/` = 안 쓰는 것 |
| `threads/` | 스레드 게시 기록 `posted.txt`, H님 대화에서 나온 재료 `from-chat.md` |
| `posts/` | 캐러셀 예약 `queue.json`, 글 릴스 목록 `text_reel_queue.json`, 게시 기록 `log.jsonl` |
| `business/` | 사업 기획: 상의할 것(`discussion-agenda.md`), 고민 수집(`voice-of-customer.md`), 챌린지·클럽 기획, 프로필 |
| `products/` | 무료 리드 마그넷(7일 가이드 PDF), DM 문구 |
| `site/` | 대기자 페이지 |
| `references/` | 로드맵·매일 할 일·릴스 플레이북·크리에이터 분석 등 참고 문서 |
| `reports/` | 정리 리포트 |
| `assets/` | 글꼴 (Paperlogy·Pretendard·고운바탕·나눔펜, 모두 OFL) |
| `scripts/` | 도구 (아래) |

## 도구 (`scripts/`, 실행은 항상 `python3 -I scripts/<이름> <폴더>`)

**캐러셀 만들기**
- `post_card.py` — 스레드 글 화면형 (지금 기본, `post_spec.json`)
- `calm.py` — 절제된 사진형 (`calm_spec.json`)
- `carousel.py` — 어두운 사진 + 굵은 글씨 classic (`carousel_spec.json`)

**릴스 만들기**
- `text_reel.py` — 글 릴스 "매일 1% 성장" (`text_reel.json`)
- `edit_reel.py` — H님 촬영본 편집 (`edit_spec.json`)
- `motion_gfx.py` — 릴스용 모션 그래픽
- `make_reel.py` — 캐러셀 이미지로 슬라이드 영상 (거의 안 씀)

**게시**
- `publish.py` — 캐러셀·릴스 게시 (`--dry-run`, `--reel`)
- `daily_post.py` — `posts/queue.json`의 오늘 캐러셀 게시
- `text_reel_post.py` — 글 릴스 무음 자동 게시 (지금은 안 씀: H님이 음악 넣어 직접 게시)
- `threads.py` — 스레드 check / post / pending / reply

**반응 관리·숫자**
- `ig_comments.py` — 인스타 댓글 pending / reply
- `ig_dm.py` — 댓글 키워드 → DM
- `ig_report.py` — 주간 리포트 숫자

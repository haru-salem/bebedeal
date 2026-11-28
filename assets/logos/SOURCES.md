# 출처·판매처 로고 파일

`index.html` 의 목록·필터 칩·인기 카드·푸터에서 쓰는 작은 아이콘입니다.
모두 64×64 PNG 로 정규화했고(알파 유지), 화면에서는 12~15px 로 표시합니다.

각 로고는 해당 서비스의 상표이며, **어느 사이트의 글·상품인지 가리키는 용도**로만 씁니다.
로고를 내려 달라는 요청이 오면 해당 파일을 지우고 이름 첫 글자 배지로 바꾸면 됩니다
(`index.html` 의 `BADGE` 객체에 한 줄 추가).

| 파일 | 대상 | 가져온 곳 | 비고 |
|---|---|---|---|
| `ppomppu.png` | 뽐뿌 | `https://www.ppomppu.co.kr/apple-touch-icon.png` (114×114) | 사이트 공식 터치 아이콘 |
| `eomisae.png` | 어미새 | `https://eomisae.co.kr/favicon.ico` (Google 파비콘 캐시, 48×48) | 원 사이트가 봇 차단(403) |
| `gmarket.png` | G마켓 | `https://www.gmarket.co.kr/favicon.ico` (Google 파비콘 캐시) | 원 사이트 403 |
| `naver.png` | 네이버쇼핑 | `https://www.naver.com/favicon.ico` (32×32) | 네이버 N 마크. 쇼핑 전용 파비콘 대신 사용 |
| `coupang.png` | 쿠팡 | `https://image7.coupangcdn.com/image/coupang/favicon/favicon.ico` (32×32) | 공식 CDN |
| `kakao.png` | 카카오쇼핑 | `https://www.kakao.com/favicon.ico` (64×64) | 카카오 k 마크. 쇼핑 전용 파비콘 대신 사용 |
| `auction.png` | 옥션 | `https://www.auction.co.kr/favicon.ico` (Google 파비콘 캐시) | 원 사이트 403 |
| `musinsa.png` | 무신사 | `https://www.musinsa.com/favicon.ico` (48×48) | 사이트 공식 파비콘 |
| `lotteon.png` | 롯데온 | `https://www.lotteon.com/favicon.ico` (Google 파비콘 캐시) | 원 사이트가 302 로 리다이렉트 |
| `gsshop.png` | GS샵 | `https://www.gsshop.com/favicon.ico` (Google 파비콘 캐시) | 원 사이트 403, GS 심볼 |
| `wconcept.png` | W컨셉 | `https://www.wconcept.co.kr/apple-touch-icon.png` (48×48) | 사이트 공식 터치 아이콘 (흰 배경 포함) |

## 배지로 대신한 곳

두 곳은 쓸 만한 로고 파일을 얻지 못해 **이름 첫 글자 SVG 배지**로 표시합니다.
(둘 다 네이버 카페라 카페 파비콘을 쓰면 서로 구분되지 않습니다.)

| 대상 | 배지 | 이유 |
|---|---|---|
| 맘스홀릭 | 주황 `맘` | 카페 아이콘이 흰 카드에 글자를 얹은 이미지라 15px 에서 읽히지 않음 |
| 맘이베베 | 보라 `베` | 카페에 등록된 아이콘이 없음(네이버 기본 이미지) |

## 다시 만들 때

```bash
# 원본 내려받기 → 64×64 PNG 로 정규화 (Pillow)
python3 - <<'PY'
from PIL import Image
im = Image.open("원본파일").convert("RGBA")
im.resize((64, 64), Image.LANCZOS).save("assets/logos/이름.png", optimize=True)
PY
```

## 미리보기 캡처

```bash
export LD_LIBRARY_PATH=/workspace/.tools/root/usr/lib/x86_64-linux-gnu:/workspace/.tools/root/lib/x86_64-linux-gnu
# playwright 의 chromium 실행 파일을 .tools 의 headless shell 로 지정해 캡처
python3 script.py   # 브라우저 실행: p.chromium.launch(executable_path="/workspace/.tools/chrome-headless-shell-linux64/chrome-headless-shell")
```

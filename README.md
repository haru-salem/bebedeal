# 베베딜 · 육아 핫딜 모음

뽐뿌·맘스홀릭·맘이베베·어미새 같은 커뮤니티 핫딜 게시판에 올라온 **0~36개월 육아용품 딜**만 모아
한 화면에서 훑어볼 수 있게 만든 정적 웹페이지입니다. 빌드 도구 없이 `index.html` 하나로 열립니다.

- 미리보기: `downloads/kids-hotdeal-preview/preview-desktop.png`, `preview-mobile.png`
  (로고 적용 후: `preview-desktop-v2.png`, `preview-mobile-v2.png`)
- 데이터 기준: 2026-11-28 14:32 (KST) 수집, 38건 (11/25 ~ 11/28 게시분)

## 파일 구성

```
kids-hotdeal/
├─ index.html                 화면 (HTML + CSS + JS 한 파일, 외부 CDN 없음)
├─ deals.json                 딜 데이터 (사이트가 fetch 로도 읽을 수 있는 원본)
├─ deals.js                   같은 데이터를 window.DEAL_DATA 로 심은 파일
│                             (file:// 로 열 때 fetch 가 막히는 브라우저를 위한 사본)
├─ fetch_deals.py             수집 스크립트 (표준 라이브러리만 사용)
├─ assets/
│  ├─ PretendardVariable.woff2  본문 글꼴 (Pretendard, SIL OFL 1.1)
│  └─ logos/                    출처·판매처 아이콘 64×64 PNG + 출처 표기(SOURCES.md)
└─ .github/workflows/update-deals.yml   주기 수집 워크플로 예시
```

`index.html` 은 `deals.js` 를 먼저 읽고, 없으면 `deals.json` 을 `fetch` 합니다.
둘 다 없으면 빈 상태로 뜨므로, 데이터를 고칠 때는 **둘을 같이** 갱신하세요
(`fetch_deals.py` 가 두 파일을 함께 씁니다).

## 화면 구성

| 영역 | 내용 |
|---|---|
| 헤더 | 사이트 이름, 최종 업데이트 시각, 검색(단축키 `/`), 다크/라이트 토글 |
| 요약 | 전체 건수와 카테고리별 건수, 출처 수 |
| 인기 카드 | `hot: true` 인 딜 6개 (최근 등록·가격 인하 폭 기준으로 골라 표시). 왼쪽에 상품 썸네일 |
| 필터 | 카테고리 탭(건수 표시) + 출처 칩 + 정렬(최신순·가격 낮은순) |
| 목록 | 번호 · 카테고리 뱃지 · 상품 썸네일 · 제목 · 판매처/단가 · 출처/등록시각 · 가격 |
| 푸터 | 수집 구간, 데이터 주의사항, 출처 표기 |

### 출처·판매처 로고

딜마다 **판매처 로고**를 제목 아래 판매처 이름 앞에, **출처 커뮤니티 로고**를 오른쪽 출처 이름 앞에 붙입니다.
상단 출처 필터 칩·인기 카드·푸터 출처 표기에도 같은 아이콘이 들어갑니다.

- 파일: `assets/logos/*.png` (64×64, 알파 유지) — 화면에서는 12~15px
- 매칭: `index.html` 의 `LOGO` 객체(이름 → 파일). 없는 이름은 아이콘 없이 글자만 나옵니다.
- 맘스홀릭·맘이베베는 로고 파일 대신 이름 첫 글자 SVG 배지(`BADGE` 객체, 주황 `맘`/보라 `베`).
- 라이트 테마에서는 아이콘 뒤에 흰 바탕 + 1px 테두리를 깔고, 다크 테마에서도 같은 바탕을 유지해
  검은 로고(무신사·롯데온·W컨셉)가 묻히지 않게 했습니다.
- 어느 로고가 어디서 왔는지는 `assets/logos/SOURCES.md` 에 정리했습니다.

- 행 전체가 클릭 영역이고, 클릭하면 **로그인 없이 열리는 판매처 상품 페이지**가 새 탭으로 열립니다.
  본문이 삭제됐거나 링크가 이미지에만 있어 상품 직링크를 못 찾은 딜은 `원문` 배지가 붙고
  공개 딜 정보 페이지(hotdealmoeum 상세)로 연결됩니다. 네이버 카페 글 주소는 클릭 링크로 쓰지 않습니다.
- 제목의 `NEW` 는 기준일(오늘) 게시분, 회색 칩은 원문에 적힌 조건(적립금 소진·선착순 등)입니다.
- 다크 모드는 `localStorage` 에 기억되고, 저장값이 없으면 기기 설정을 따릅니다.
- 900px 이하에서 목록이 카드형 3단 레이아웃으로, 640px 이하에서 인기 카드가 가로 스크롤로 바뀝니다.

## 데이터 형식

```json
{
  "site": { "updated_at": "2026-11-28T11:35:00+09:00", "window": "2026-11-25 ~ 2026-11-28" },
  "categories": [{ "key": "diaper", "label": "기저귀·물티슈" }],
  "deals": [{
    "id": "55681",                       // 수집원 딜 번호 (중복 제거 키)
    "title": "아이러브베베 시그니앙75 오션 물티슈 70매 20팩 캡형 75g",  // 화면에 보이는 제목
    "raw": null,                         // 원문 제목 (정리 전)
    "brand": "아이러브베베",                // 상품 페이지에서 확인해 보완한 브랜드 (있을 때만)
    "brand_src": "https://item.gmarket.co.kr/Item?goodscode=3094789285",  // 브랜드 확인 근거 (있을 때만)
    "price": 16900,                      // 숫자 가격을 확인한 딜만 넣는다(없는 딜은 수집 제외). 언제나 총가격
    "price_label": null,                 // 가격 옆에 붙는 메모(예: "가격 확인 필요")
    "list_price": null,                  // 정가(확인된 경우만)
    "unit": "팩당 845원",                 // 단가 메모(총가격과 함께 보여 준다)
    "seller": "G마켓",
    "source": "어미새",                   // 원문 커뮤니티
    "cat": "diaper",
    "posted_at": "2026-11-28T10:54:00+09:00",
    "hot": true,
    "url": "https://click.linkprice.com/click.php?m=gmarket&a=A100710710&l=9999&l_cd1=3&l_cd2=0&tu=https%3A%2F%2Flink.gmarket.co.kr%2FtxS3mB42t",
    "url_kind": "mall",                            // mall = 쇼핑몰 상품 직링크, info = 공개 딜 정보 페이지
    "url_direct": "https://link.gmarket.co.kr/txS3mB42t",  // 제휴 링크를 걸기 전의 상품 직링크
    "affiliate": "linkprice",                     // 링크프라이스 제휴 링크를 건 경우, 아니면 null
    "merchant": "gmarket",                        // 링크프라이스 머천트 ID (제휴 링크일 때만)
    "origin": "https://eomisae.co.kr/rt/213427361",  // 원문 커뮤니티 게시물(참고용, 클릭 링크 아님)
    "thumb": "https://asset.m-gs.kr/prod/1127523846/1/550",  // 상품 대표 이미지(확인 못 하면 null)
    "via": "https://hotdealmoeum.com/deal/55681"     // 수집 경로(추적용)
  }]
}
```

## 상품 썸네일(thumb)

딜마다 상품 사진을 작게(목록 52×52, 인기 카드 44×44) 보여 줍니다.

- 출처: 각 딜의 **상품 페이지**(`url_direct`, 없으면 `origin`)의 `og:image` / `twitter:image` /
  `image_src` / 구조화 데이터(JSON-LD) 이미지.
- 검증: 이미지 주소를 실제로 받아 **`Content-Type: image/*`, 한 변 90px 이상, 가로 배너가 아닌 비율**
  을 통과한 것만 씁니다. 1×1 트래킹 픽셀·사이트 공통 로고·기본 이미지는 버립니다.
- **확인하지 못하면 `null`** 입니다. G마켓·옥션·네이버 스마트스토어·무신사·에이블리 등
  봇 차단(403/429)이 걸리는 판매처, 11번가처럼 응답이 오지 않는 곳은 그대로 `null` 로 두고
  다른 상품 이미지를 추측해 붙이지 않습니다.
- 화면은 `thumb` 가 `null` 이거나 이미지 로드에 실패(`onerror`)하면 **카테고리 아이콘**
  (기저귀·물티슈 🧻 / 분유·이유식 🍼 / 의류·신발 👕 / 장난감·용품 🧸)으로 대신해 엑박이 보이지 않습니다.
- 이미지는 판매처 CDN 에서 직접 불러오므로 `referrerpolicy="no-referrer"`, `loading="lazy"` 를 씁니다.
- 한 번 확인한 값은 다음 실행에서 재사용하고, `--refresh-thumbs` 로 다시 확인합니다.

## 제휴 링크(링크프라이스)

쇼핑몰 상품 직링크는 실적코드 **`A100710710`** 이 붙은 링크프라이스 딥링크로 감싸서 내보냅니다.

```
https://click.linkprice.com/click.php?m={머천트}&a=A100710710&l=9999&l_cd1=3&l_cd2=0&tu={인코딩한 상품 직링크}
```

- `l=9999&l_cd1=3&l_cd2=0` 이어야 `tu`(목적지)가 살아 있습니다. 기본 링크 값(`l=0000`)으로 만들면
  상품 페이지가 아니라 쇼핑몰 메인으로 갑니다(2026-11-28 확인).
- **A 코드로 승인된 머천트만** 감쌉니다. 승인 전(`REQ`) 머천트 링크를 감싸면 링크프라이스가
  `승인되지 않은 링크입니다!! [REQ]` 오류 페이지로 보내 클릭이 깨집니다(2026-11-28 확인).
  그래서 스크립트가 매 실행마다 어필리에이트 API
  (`api.linkprice.com/ci/service/all_merchant/A100710710/apr/cps/detail`)에서 승인(APR)·딥링크 허용
  머천트 표를 읽고, API가 막히면 스크립트 안의 `LINKPRICE_FALLBACK_MERCHANTS` 표만 씁니다.
- 승인되면 자동으로 반영됩니다(스크립트 수정 불필요). 2026-11-28 기준 승인된 곳:
  G마켓(`gmarket`)·옥션(`auction`)·롯데온(`lotteon`)·W컨셉(`wconcept`)·Hmall(`hmall`)·
  이마트(`emart`)·하이마트(`himart`)·NS홈쇼핑(`nsseshop`)·공영홈쇼핑(`gongyoung`)·롯데홈쇼핑(`woori`)·
  보리보리(`boribori`)·베이비비욘(`babybjorn`)·교보문고(`kbbook`)·예스24(`yes24`)·아이허브(`iherb`) 등.
- 승인 신청만 해 두고 아직 승인되지 않은 곳: 11번가(`11st`)·GS샵(`gseshop`)·더현대(`thehyundai`).
  링크프라이스에 해당 머천트가 없어 제휴 링크를 걸 수 없는 곳: 무신사·카카오쇼핑·에이블리·쿠팡·네이버쇼핑.
- `--no-affiliate` 로 제휴 링크 없이 직링크만 만들 수 있고,
  `--relink` 는 수집원을 다시 읽지 않고 기존 `deals.json` 의 클릭 링크만 다시 계산합니다.

**가격이 없는 딜은 넣지 않습니다.** 원문이 "가격 확인 필요"·"할인 행사"처럼 숫자 가격을 주지 않은
딜은 수집 결과에서 빼고 화면에도 내보내지 않습니다(2026-11-28 사용자 요청). 제목에 "29,900원→15,650원"
같은 표기가 있으면 그 값을 판매가로 씁니다.

**`price` 는 언제나 총가격입니다.** 수집원 목록의 가격은 제목에서 뽑은 값이라 "기저귀 장당 200원대부터"
같은 **단가**가 총가격으로 잡힐 수 있습니다(2026-11-28, 딜 45607 이 `200원`으로 내보내짐).
`fetch_deals.py` 는 ① 가격 숫자에 바로 붙은 단가 표기(`장당`·`개당`·`팩당`·`매당`·`병당`·`봉당`,
`200원/장`, `200원대부터`) ② 1,000원 미만 가격을 단가 오인식으로 보고, 제목에서 총가격을 확인할 수 없으면
그 딜을 뺍니다. 단가는 `unit`(예: `"팩당 575원"`)에 넣어 화면에 총가격과 함께 보여 줍니다.
`python3 fetch_deals.py --audit` 로 기존 `deals.json` 전체를 다시 검사할 수 있습니다.

**제목은 잘리지 않고 그대로 보여 줍니다.** 목록·인기 카드 모두 `text-overflow`/`-webkit-line-clamp` 없이
여러 줄로 늘어나며, 브랜드가 빠진 짧은 제목(`75g 물티슈 20팩`, 상품코드로 시작하는 제목)은
상품 페이지의 `<title>`/`og:title` 을 읽어 **같은 상품임이 확인될 때만** 그 제목으로 바꾸고,
막히는 페이지는 `fetch_deals.py` 의 `VERIFIED_TITLES` 에 확인한 값과 근거 주소를 적어 둡니다.
확인되지 않은 브랜드는 지어내지 않습니다.

## 수집 스크립트

```bash
python3 fetch_deals.py                    # 최근 3일치 수집 → deals.json + deals.js 갱신
python3 fetch_deals.py --days 2 --max 20  # 기간·건수 제한
python3 fetch_deals.py --dry-run           # 파일 안 쓰고 결과만 확인
python3 fetch_deals.py --relink            # 기존 deals.json 의 클릭 링크만 다시 계산(수집 없음)
python3 fetch_deals.py --audit             # 기존 deals.json 가격 전수 검사(단가 오인식·1,000원 미만)
python3 fetch_deals.py --thumbs            # 수집 없이 기존 deals.json 의 상품 썸네일만 채우기
python3 fetch_deals.py --thumbs --refresh-thumbs   # 확인된 썸네일도 다시 확인
python3 fetch_deals.py --no-affiliate      # 제휴 링크 없이 상품 직링크만
python3 fetch_deals.py --brand-budget 12   # 한 번에 브랜드를 확인할 제목 수 상한
```

동작: `hotdealmoeum.com` 의 육아 카테고리와 키워드 페이지(`/k/기저귀`, `/k/물티슈` …)를 읽어
목록에서 제목·가격·판매처·출처·등록시각을 뽑고, 각 딜 상세 페이지에서 **원문 커뮤니티 링크**를 확인한 뒤
그 원문 본문에서 **판매처 상품 직링크**를 꺼냅니다.

- 네이버 카페 글: 카페 글 본문 API(`apis.naver.com/cafe-web/cafe-articleapi`)로 본문을 읽어 링크 추출
- 어미새·루리웹·뽐뿌: 직접 요청이 막히면 공개 리더(`r.jina.ai`)로 본문 읽기. 클리앙·딜바다는 직접 요청
- 링크프라이스 같은 제휴 래퍼는 실제 상품 주소로 풀고, `utm_*` 추적값은 지움
- 판매처가 맞는 링크를 우선하고, 상품 직링크가 없으면 `url_kind: "info"` 로 공개 딜 정보 페이지를 넣음
- 승인된 쇼핑몰의 상품 직링크는 링크프라이스 제휴 딥링크로 감쌈(위 「제휴 링크」 참고)

이미 `deals.json` 에 있는 딜은 손본 제목·카테고리·`hot` 플래그를 유지하고,
한 번 확인한 링크는 다시 확인하지 않습니다(갱신 때 매번 원문을 긁지 않도록).
`--link-budget N` 으로 한 번에 새로 확인할 원문 수를 제한할 수 있습니다.

사이트 구조가 바뀌면 `LIST_PATHS`, `META_RE`, `CAT_RULES` 를 손보면 됩니다.

## 배포

**서비스 주소: https://haru-salem.github.io/bebedeal/** — GitHub Pages(`main` 브랜치, `/ (root)`), 저장소 https://github.com/haru-salem/bebedeal

정적 파일이라 어디에나 그대로 올릴 수 있습니다.

```bash
# GitHub Pages: kids-hotdeal 폴더를 저장소 루트(또는 /docs)로 두고 Pages 활성화
# Cloudflare Pages: 빌드 명령 없이 출력 디렉터리를 kids-hotdeal 로 지정
```

`deals.json` 을 `fetch` 로 읽는 구조라, 나중에 `index.html` 만 다른 도메인에 두고
데이터를 API 로 바꾸고 싶을 때도 `deals.json` 경로만 바꾸면 됩니다.

### 주기 갱신

현재는 **Pickle 예약 작업**(`scheduled-actions/🍼-베베딜-육아-핫딜-자동-업데이트`)이 2시간마다
`fetch_deals.py` 를 돌려 `deals.json`·`deals.js` 를 갱신하고 저장소 `main` 에 커밋·푸시합니다.
사이트는 http(s)에서 `deals.json` 을 먼저 읽으므로 갱신이 바로 화면에 반영됩니다.

저장소 안에서 GitHub Actions로 돌리고 싶다면 `.github/workflows/update-deals.yml` 을 저장소에 올리면 됩니다.
(연결된 GitHub App에 워크플로우 파일 작성 권한이 없어 자동으로는 올라가지 않았습니다.)
그때는 Settings → Actions → Workflow permissions 에서 "Read and write permissions" 도 켜야 커밋이 됩니다.

## 데이터 출처와 주의

- 수집원: 핫딜모음(hotdealmoeum.com)이 공개 커뮤니티(뽐뿌·맘스홀릭·맘이베베·어미새 등)에서 모은 목록.
  딜 링크는 원문 글 본문에 적힌 **판매처 상품 페이지**로 바로 연결되고, 상품 링크가 없는 딜만 공개 정보 페이지로 갑니다.
- 가격·재고·쿠폰 조건은 수집 시점 기준이며 이후 바뀔 수 있습니다.
- 이 사이트는 판매·배송·환불의 당사자가 아니며, 구매 판단과 거래는 원문과 판매처에서 확인해야 합니다.
- 글·사진의 권리는 각 커뮤니티와 작성자에게 있습니다. 제목과 링크만 인용합니다.
- 출처·판매처 로고는 각 서비스의 상표이고, 어느 곳의 글·상품인지 가리키는 용도로만 씁니다.
  출처 표기 방식은 `assets/logos/SOURCES.md` 참고.

## 글꼴

본문은 [Pretendard](https://github.com/orioncactus/pretendard) (SIL Open Font License 1.1) 를
`assets/` 에 함께 넣어 씁니다. 외부 CDN 을 쓰지 않아 오프라인·file:// 에서도 같은 모양으로 보입니다.

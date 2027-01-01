#!/usr/bin/env python3
"""베베딜 · 육아 핫딜 수집 스크립트 (표준 라이브러리만 사용).

공개 핫딜 모음 페이지에서 0~36개월 육아용품 딜을 읽고, 각 딜의 **구매처 상품 링크**를
원문 게시물에서 뽑아 deals.json / deals.js 를 갱신한다. GitHub Actions 같은 곳에서
하루 몇 번 돌리는 것을 전제로 만들었다.

  python3 fetch_deals.py                # 수집 후 deals.json, deals.js 갱신
  python3 fetch_deals.py --dry-run      # 파일을 쓰지 않고 결과만 출력
  python3 fetch_deals.py --days 2 --max 40
  python3 fetch_deals.py --out /tmp/deals.json --nojs

동작 순서
  1) 수집원(hotdealmoeum.com)의 육아 카테고리 + 키워드 페이지를 읽는다.
  2) 목록에서 제목·가격·판매처·출처 커뮤니티·등록시각·딜 주소를 뽑는다.
  3) 각 딜 상세 페이지에서 원문(커뮤니티 게시물) 링크를 확인한다.
  4) 원문 게시물에서 구매처 상품 직링크를 찾는다(로그인 없이 열리는 링크만).
       - 네이버 카페 글  → 카페 글 본문 API(apis.naver.com)로 본문을 읽어 링크 추출
       - 어미새·루리웹·뽐뿌 → 직접 요청이 막히면 공개 리더(r.jina.ai)로 본문 읽기
       - 클리앙·딜바다 등   → 직접 요청으로 본문 읽기
  5) 기존 deals.json 과 id 기준으로 합친다. 이미 손본 항목(제목/카테고리/hot)은 유지하고,
     이미 확인한 링크는 다시 확인하지 않는다.
  6) deals.json 을 쓰고, file:// 에서도 열리도록 같은 내용을 deals.js 로도 내보낸다.

링크 규칙
  - url 에는 로그인 없이 바로 열리는 '쇼핑몰 상품 페이지'를 넣는다(url_kind="mall").
  - 본문이 삭제됐거나 이미지에만 링크가 있어 상품 링크를 못 찾으면 url_kind="info" 로
    공개 딜 정보 페이지(hotdealmoeum 상세)를 넣는다. cafe.naver.com 은 url 로 쓰지 않는다.
  - 원문 게시물 주소는 origin 필드에 남긴다.

제휴 링크(링크프라이스)
  - 상품 직링크는 실적코드(A 코드)가 붙은 링크프라이스 딥링크로 감싼다.
      click.linkprice.com/click.php?m={머천트}&a={A코드}&l=9999&l_cd1=3&l_cd2=0&tu={인코딩한 직링크}
  - A 코드로 **승인(APR)된 머천트만** 감싼다. 승인 전(REQ) 머천트 링크는 링크프라이스가
    "승인되지 않은 링크입니다!! [REQ]" 오류 페이지로 보내 클릭이 깨지기 때문이다(2026-11-28 확인).
  - 승인 여부는 링크프라이스 어필리에이트 API(api.linkprice.com/ci/service/all_merchant)에서
    매 실행마다 읽고, API를 못 부르면 아래 LINKPRICE_FALLBACK_MERCHANTS 표만 쓴다.
  - url 에 제휴 링크, url_direct 에 원래 직링크, merchant 에 머천트 ID 를 남긴다.
  - --relink 로 수집 없이 기존 deals.json 의 링크만 다시 계산할 수 있다.

가격
  - 가격은 수집 시점 값이고 **언제나 총가격(한 번에 사는 값)**이다. '가격 확인 필요'/'할인 행사'
    처럼 **숫자 가격을 확인하지 못한 딜은 수집 결과에서 뺀다**(2026-11-28 사용자 요청).
  - 제목에 '29,900원→15,650원' 처럼 정가/판매가가 적혀 있으면 그 값을 판매가로 쓴다.
  - '장당 200원대부터'·'팩당 1,190원'·'200원/장' 처럼 **단가(장당·개당·팩당·매당·병당·봉당)를
    총가격으로 읽은 딜은 총가격을 확인할 수 없으면 뺀다**(2026-11-28 사용자 요청, 딜 45607).
    단가는 `unit` 에 적어 총가격 옆에 함께 보여 준다. 1,000원 미만 가격도 단가 오인식으로 본다.

브랜드 보완
  - '75g 물티슈 20팩' 처럼 브랜드 없이 짧은 제목은, ① VERIFIED_TITLES 에 적어 둔
    실제 상품 페이지 확인값이 있으면 그것을 쓰고, ② 없으면 상품 직링크의 <title>/og:title 을
    읽어 원래 제목의 낱말이 모두 들어 있는(= 같은 상품인) 제목일 때만 그 제목으로 바꾼다.
  - 확인되지 않은 브랜드는 지어내지 않고 제목을 그대로 둔다.

상품 썸네일(thumb)
  - 각 딜의 실제 상품 페이지(url_direct, 없으면 origin)에서 og:image / twitter:image 같은
    대표 상품 이미지 URL 을 읽어 thumb 에 넣는다. 이미지 주소는 실제로 받아 보고
    (Content-Type 이 image/*, 한 변 90px 이상, 가로 배너가 아닌 비율) 통과한 것만 쓴다.
  - G마켓·옥션·네이버 스마트스토어·무신사처럼 봇 차단(403/429)이 걸리거나, 1x1 트래킹 픽셀·
    공통 로고·유효하지 않은 URL 이 나오면 thumb 는 null 로 둔다. 다른 상품 이미지를
    추측해 붙이지 않는다. 화면에서는 null·로드 실패를 카테고리 아이콘으로 대신 보여 준다.
  - 한 번 확인한 thumb 는 다음 실행에서 그대로 쓴다(--refresh-thumbs 로 다시 확인).
  - 수집·--relink·--thumbs 어느 경로에서도 thumb 가 함께 갱신된다.

  python3 fetch_deals.py --thumbs                # 수집 없이 기존 deals.json 의 썸네일만 채우기
  python3 fetch_deals.py --thumbs --refresh-thumbs   # 확인된 썸네일도 다시 확인

필터·중복 제거 (2027-01-01 사용자 승인)
  - 반려동물(강아지·고양이·반려·애견·펫·바크테릭스) 딜과 성인·공용 성별 표기(공용·남성·여성·남자·여자·성인)
    딜은 뺀다. 단 제목에 키즈 표기(여아·남아·아동·키즈·주니어·유아·베이비·신생아 등)가 분명하면 유지한다.
  - /category/baby 에서 온 딜은 육아로 믿되 위 제외 규칙을 적용하고, 키워드(/k/...) 검색에서 들어온 딜은
    제목에 육아·키즈 화이트리스트(BABY_WHITELIST)가 있을 때만 남긴다.
  - 성인 브랜드(ADULT_APPAREL_BRANDS, 2027-01-02 디키즈·Dickies 추가)만 단독으로 나온 딜도
    키즈 표기가 없으면 /category/baby 를 포함한 어느 수집 경로에서든 뺀다.
  - 같은 상품 링크(상품 ID) 또는 같은 제목의 딜은 1건만 남긴다(직링크 → 최신 → 저가 우선).

주의
  - 사이트 구조가 바뀌면 LIST_BLOCK / META_RE 정규식을 손봐야 한다.
"""

from __future__ import annotations

import argparse
import html
import html as _html
import json
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
HERE = Path(__file__).resolve().parent

BASE = "https://hotdealmoeum.com"
# 수집 경로. /category/baby 만 '육아 카테고리'로 신뢰하고, 키워드(/k/...) 페이지에서 들어온 딜은
# 제목이 육아·키즈 화이트리스트를 통과할 때만 남긴다(2027-01-01 추가).
# 2027-01-01 확인: /k/이유식·/k/아기 는 계속 404 라 뺐고, 200 이면서 육아/키즈 딜이 있는
# 키워드(기저귀·물티슈·분유·장난감·레고·유모차·카시트)를 넣었다.
# /k/부츠·/k/패딩 은 성인 딜이 훨씬 많아 화이트리스트 통과분(아디다스키즈·베베누보 등)만 남긴다.
BABY_CATEGORY_PATH = "/category/baby"
LIST_PATHS = [
    BABY_CATEGORY_PATH,  # 육아 카테고리 전체(기본 수집원, 새벽엔 2~3건으로 준다)
    "/k/기저귀",
    "/k/물티슈",
    "/k/분유",
    "/k/장난감",
    "/k/레고",
    "/k/유모차",
    "/k/카시트",
    "/k/부츠",
    "/k/패딩",
]  # 없는 키워드 페이지는 404 로 넘어간다.
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

CATEGORIES = [
    {"key": "diaper", "label": "기저귀·물티슈"},
    {"key": "food", "label": "분유·이유식"},
    {"key": "cloth", "label": "의류·신발"},
    {"key": "toy", "label": "장난감·용품"},
]

# 카테고리 판정: 위에서부터 먼저 걸리는 규칙을 쓴다. (기저귀정리함처럼 겹치는 말은 앞 규칙이 이긴다)
CAT_RULES = [
    ("diaper", ["기저귀", "물티슈", "소독티슈", "기저기", "배변", "분유패드"]),
    ("food", ["분유", "이유식", "젖병", "쪽쪽이", "노리개", "유산균", "영양제", "간식",
              "미음", "죽", "꾸미", "비타민", "아기치즈", "요거트", "주스"]),
    ("cloth", ["양말", "모자", "가디건", "맨투맨", "팬츠", "바지", "자켓", "점퍼", "패딩",
               "부츠", "실내화", "신발", "슈퍼스타", "집업", "후리스", "기모", "내복",
               "상하복", "원피스", "우주복", "배냇", "수면조끼", "장갑", "목도리"]),
    ("toy", ["장난감", "블록", "인형", "그림자극장", "벽보", "세이펜", "트롤리", "정리함",
             "유모차", "카시트", "아기띠", "히프시트", "목욕", "욕조", "침대", "범퍼",
             "이용권", "체험", "물놀이", "미끄럼"]),
]
# '레고 원피스'처럼 다른 카테고리 낱말이 섞여도 장난감임이 분명한 말은 의류·식품보다 먼저 본다.
TOY_FIRST_WORDS = ("레고", "듀플로", "장난감", "블록", "인형", "세이펜", "벽보", "그림자극장")
# '젖병세정제'·'젖병세척솔'·'젖병소독기'처럼 '젖병'이 들어간 용품은 분유·이유식(food)이 아니다.
BOTTLE_SUPPLY_HINTS = ("세정", "세척", "세제", "소독", "건조", "솔")

# ── 육아 무관 딜 제외 + 육아 화이트리스트 (2027-01-01, 사용자 승인) ──────────
# 수집원 /category/baby 가 새벽에 2~3건으로 주는 동안 /k/패딩·/k/부츠 로 성인 의류와
# 강아지 패딩(바크테릭스)이 대거 들어왔다. 육아 딜만 남기도록 제목으로 거른다.
# 1) 반려동물 딜은 어느 수집원에서 왔든 뺀다.
#    ('12펫'은 페트병 표기, '카펫'은 바닥재라서 '펫' 단독이 아니라 펫 관련 낱말일 때만 잡는다)
PET_RE = re.compile(
    r"강아지|고양이|반려|애견|애완|댕댕|냥이|멍멍|바크테릭스|"
    r"펫\s*(?:용품|프렌즈|샵|푸드|밀크|케어|티켓|카페|호텔|용|용품)")
# 2) 성인·공용 성별 표기. 단, 제목에 키즈 표기가 분명하면(여아·남아·아동·키즈 등) 유지한다.
ADULT_GENDER_WORDS = ("공용", "남성", "여성", "남자", "여자", "성인")
ADULT_KEEP_EXCEPT = ("성인",)  # 키즈 표기가 있어도 '성인용'은 뺀다
# 3) 키즈 표기가 명확한 말
KID_MARKERS = (
    "아기", "유아", "아동", "어린이", "키즈", "주니어", "베이비", "신생아", "여아", "남아",
    "초등", "백일", "돌상", "돌잔치", "배냇", "우주복", "수면조끼",
)
# 4) /category/baby 가 아닌 키워드 검색에서 들어온 딜은 제목에 이 말이 있어야 육아 딜로 본다.
BABY_WHITELIST = KID_MARKERS + (
    "기저귀", "물티슈", "분유", "이유식", "젖병", "쪽쪽이", "노리개", "유모차", "카시트",
    "아기띠", "히프시트", "장난감", "블록", "레고", "듀플로", "인형", "세이펜", "벽보",
    "유산균", "아기치즈", "출산", "임산부", "태교", "육아",
    # 육아 브랜드
    "하기스", "팸퍼스", "모모래빗", "마미포코", "아이러브베베", "베베누보", "블루독",
    "베베숲", "베베앙", "앙블랑", "블루나", "매직컴포트",
)
# 5) 키즈 표기 없이 이 브랜드만 단독으로 나온 딜은 성인 딜로 본다.
#    /category/baby(from_baby_category=True)로 들어온 딜에도 똑같이 적용하고,
#    제목에 키즈 표기(KID_MARKERS)가 있으면 '아디다스키즈'처럼 예외로 통과시킨다.
#    2027-01-02: 성인 워크웨어 '디키즈(Dickies)'가 /category/baby로 3회 연속(04·06·08시) 들어와 추가.
#    ('디키즈' 안에 '키즈'가 들어 있어 키즈 표기 검사 전에 브랜드 이름을 지운다 — exclude_reason 참고)
ADULT_APPAREL_BRANDS = (
    "트렉스타", "머렐", "르까프", "코몽트", "네파", "블랙야크", "K2", "노스페이스", "캉골",
    "후아유", "제로플래닛", "쉐어러스", "팀버랜드", "토트넘", "맨시티", "푸마", "나이키",
    "아디다스", "뉴발란스", "MLB", "무탠다드", "유니클로", "지오다노", "캐나다구스",
    "몽클레어", "노드랙", "GAP", "밀레", "슈펜", "아크테릭스", "파타고니아", "디스커버리",
    "내셔널지오그래픽", "살로몬", "크록스", "컨버스", "반스", "휠라", "리복", "아식스",
    "데상트", "르꼬끄", "피엘라벤",
    "디키즈", "딕키즈", "Dickies", "DICKIES", "dickies",
)


def exclude_reason(title: str, from_baby_category: bool = False) -> str | None:
    """제목이 성인·반려동물 딜이거나 육아와 무관하면 이유를, 통과하면 None 을 돌려준다."""
    t = title or ""
    if PET_RE.search(t):
        return "반려동물 딜"
    # '디키즈'처럼 브랜드 이름 안에 키즈 표기('키즈')가 들어 있으면 성인 브랜드 딜을
    # 키즈 딜로 잘못 통과시키므로, 키즈 표기 검사 전에 성인 브랜드 이름을 지운다.
    # (예: '디키즈 카펜터 데님 팬츠' → ' 카펜터 데님 팬츠' = 키즈 표기 없음 → 성인 브랜드 단독 딜)
    # (예: '디키즈 키즈 맨투맨' → ' 키즈 맨투맨' = 키즈 표기 있음 → 통과)
    t_nobrand = t
    for b in ADULT_APPAREL_BRANDS:
        if b in t_nobrand:
            t_nobrand = t_nobrand.replace(b, " ")
    has_kid = any(m in t_nobrand for m in KID_MARKERS)
    for w in ADULT_GENDER_WORDS:
        if w in t and not (has_kid and w not in ADULT_KEEP_EXCEPT):
            return f"성인·공용 표기('{w}')"
    # 성인 브랜드 검사는 수집 경로와 상관없이(/category/baby 포함) 모든 딜에 적용한다.
    if not has_kid and any(b in t for b in ADULT_APPAREL_BRANDS):
        return "성인 브랜드 단독 딜"
    if not from_baby_category and not any(w in t for w in BABY_WHITELIST):
        return "육아 무관(키워드 검색 유입)"
    return None


def norm_title(title: str) -> str:
    """제목 중복 비교용: 소문자로 맞추고 한글·영문·숫자만 남긴다."""
    return re.sub(r"[^0-9a-z가-힣]+", "", (title or "").lower())


def product_key(url: str | None) -> str | None:
    """상품 링크 → 상품을 구분하는 키(예: auction:F621681689, gmarket:3486483024).

    같은 상품이 다른 딜(다른 커뮤니티 글)로 올라와도 같은 키가 나오도록 상품 ID 를 뽑는다.
    상품 ID 를 못 찾으면 호스트+경로로 대신한다.
    """
    if not url or not str(url).startswith("http"):
        return None
    u = clean_params(unwrap_affiliate(url))
    p = urllib.parse.urlparse(u)
    host = re.sub(r"^(?:www\d*|m|mobile|mitem|item|itempage\d*|smartstore|brand|shopping|s)\.", "",
                  p.netloc.lower())
    q = {k.lower(): v for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)}
    if "auction.co.kr" in host:
        for k in ("itemno", "p"):
            if q.get(k):
                return "auction:" + q[k]
    if "gmarket.co.kr" in host:
        for k in ("goodscode", "goodscode".lower()):
            if q.get(k):
                return "gmarket:" + q[k]
    for domain, prefix in (("11st.co.kr", "11st"), ("coupang.com", "coupang")):
        if domain in host:
            m = re.search(r"/products?/(\d+)", p.path)
            if m:
                return f"{prefix}:{m.group(1)}"
    if "naver" in host:
        m = re.search(r"/products?/(\d+)", p.path)
        if m:
            return "naver:" + m.group(1)
    if "lotteon.com" in host:
        m = re.search(r"/(\d+)/?$", p.path)
        if m:
            return "lotteon:" + m.group(1)
    path = p.path.rstrip("/")
    if not path:
        return host + ("?" + urllib.parse.urlencode(sorted(q.items())) if q else "")
    return host + path


def dedupe_deals(deals: list[dict], stats: dict | None = None) -> list[dict]:
    """같은 상품(상품 링크 키 또는 정규화 제목이 같은 딜)은 1건만 남긴다.

    남길 1건은 직링크(mall) → 최신 등록 → 낮은 가격 순으로 고른다.
    """
    def rank(d: dict):
        try:
            ts = -datetime.fromisoformat(d.get("posted_at") or "").timestamp()
        except ValueError:
            ts = 0
        return (0 if d.get("url_kind") == "mall" else 1, ts, d.get("price") or 0)

    kept, seen_pk, seen_title = [], set(), set()
    for d in sorted(deals, key=rank):
        pk = product_key(d.get("url_direct")) if d.get("url_kind") == "mall" else None
        nt = norm_title(d.get("title") or "")
        if (pk and pk in seen_pk) or (nt and nt in seen_title):
            if stats is not None:
                stats["dup"] = stats.get("dup", 0) + 1
            print(f"  · {d['id']} 중복 → 제외 ({pk or nt[:30]})")
            continue
        if pk:
            seen_pk.add(pk)
        if nt:
            seen_title.add(nt)
        kept.append(d)
    kept.sort(key=lambda d: (d.get("posted_at") or "", d.get("id") or ""), reverse=True)
    return kept

PARTNER_SKIP = ("hotdealmoeum.com", "dongnemart.com", "blog.hotdealmoeum.com")

META_RE = re.compile(
    r"(?P<price>[^·]+?)\s·\s*(?:(?P<ship>무료배송|배송비\s*[\d,]+원)\s·\s*)?(?P<seller>[^·]+?)\s·\s*(?P<source>[^·]+?)\s·\s*"
    r"(?P<date>\d{4}-\d{2}-\d{2})\s(?P<time>\d{2}:\d{2})"
)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})")

# ── 쇼핑몰 도메인 ────────────────────────────────────────────────────────────
# 호스트가 아래 도메인으로 끝나면 '상품 페이지'로 본다. (짧은 링크 호스트 포함)
MALL_DOMAINS = (
    "coupang.com", "gmarket.co.kr", "auction.co.kr", "11st.co.kr",
    "naver.me", "smartstore.naver.com", "brand.naver.com", "shopping.naver.com",
    "search.shopping.naver.com", "m.site.naver.com", "shopping.naver.com",
    "gift.kakao.com", "store.kakao.com", "shopping.kakao.com", "kakaostyle.com",
    "lotteon.com", "gsshop.com", "gsshop.co.kr", "hmall.com", "thehyundai.com",
    "lotteshopping.com", "ssfshop.com", "ssg.com", "emart.ssg.com",
    "musinsa.com", "wconcept.co.kr", "29cm.co.kr", "a-bly.com", "ably.kr",
    "ohouse.com", "kurly.com", "marketkurly.com", "oliveyoung.co.kr", "toss.shopping",
    "himart.com", "tmon.co.kr", "wemakeprice.com", "interpark.com", "yes24.com",
    "uniclo.co.kr", "uniqlo.com", "nike.com", "adidas.co.kr", "newbalance.co.kr",
    "converse.co.kr", "vans.co.kr", "crocs.co.kr", "fila.co.kr", "mlb-korea.com",
    "topten.co.kr", "toptenkids.com", "polham.com", "elandmall.co.kr",
    "mixxmix.co.kr", "stylenanda.com", "chicor.com", "lalavla.com",
    "aliexpress.com", "amazon.com", "amazon.co.jp", "iherb.com", "ebay.com",
    "kidsmall.co.kr", "babyshop.co.kr", "momsshop", "cjonestyle.com",
    "cjmall.com", "cgv.co.kr", "megabox", "lottecinema",
)

# 판매처 표기 → 링크 도메인 힌트 (같은 판매처 링크를 우선 고른다)
SELLER_HINT = {
    "G마켓": "gmarket", "지마켓": "gmarket", "옥션": "auction", "11번가": "11st",
    "네이버쇼핑": "naver", "네이버": "naver", "쿠팡": "coupang", "카카오쇼핑": "kakao",
    "카카오선물하기": "kakao", "롯데온": "lotteon", "GS샵": "gsshop", "무신사": "musinsa",
    "W컨셉": "wconcept", "에이블리": "a-bly", "SSG": "ssg", "올리브영": "oliveyoung",
    "컬리": "kurly", "오늘의집": "ohouse", "29CM": "29cm", "하이마트": "himart",
    "토스쇼핑": "toss.shopping", "토스": "toss.shopping",
    "티몬": "tmon", "위메프": "wemakeprice", "인터파크": "interpark",
    "탑텐": "topten", "탑텐키즈": "topten", "폴햄": "polham", "폴햄키즈": "polham",
    "뉴발란스": "newbalance", "아디다스": "adidas", "나이키": "nike", "MLB": "mlb",
    "알리익스프레스": "aliexpress", "아마존": "amazon", "아이허브": "iherb",
}

# ── 링크프라이스 제휴 딥링크 ────────────────────────────────────────────────
# 최용환 님 실적코드(A코드). 쇼핑몰 상품 직링크를 이 코드가 붙은 제휴 링크로 감싼다.
LINKPRICE_A_CODE = "A100710710"
LINKPRICE_CLICK = "https://click.linkprice.com/click.php"
LINKPRICE_MERCHANT_API = (
    "https://api.linkprice.com/ci/service/all_merchant/{a_code}/{subscription}/cps/detail")

# 위 API 에서 2026-11-28 에 확인한 값: A100710710 으로 승인(APR)됐고 딥링크가 허용된 머천트만.
# 11번가(11st)·GS샵(gseshop)·더현대(thehyundai)·G마켓 프로모션(gmarket2)은 승인 신청(REQ) 상태라 뺐다.
# 무신사·카카오쇼핑·에이블리·쿠팡·네이버쇼핑은 링크프라이스에 해당 머천트가 없다.
# API 를 못 부를 때 쓰는 대체 표다. 없는 머천트는 딥링크를 만들지 않고 직링크로 둔다.
LINKPRICE_FALLBACK_MERCHANTS = {
    "gmarket.co.kr": ("gmarket", "G마켓"),
    "auction.co.kr": ("auction", "옥션"),
    "lotteon.com": ("lotteon", "롯데온"),
    "wconcept.co.kr": ("wconcept", "더블유컨셉코리아"),
    "hmall.com": ("hmall", "Hmall"),
    "emart.ssg.com": ("emart", "이마트인터넷쇼핑몰"),
    "e-himart.co.kr": ("himart", "하이마트쇼핑몰"),
    "gongyoungshop.kr": ("gongyoung", "공영홈쇼핑"),
    "nsmall.com": ("nsseshop", "NS홈쇼핑"),
    "lotteimall.com": ("woori", "롯데홈쇼핑"),
    "thirtymall.com": ("thirtymall", "떠리몰"),
    "newpermarket.com": ("newper", "뉴퍼마켓"),
    "eyoumall.co.kr": ("eyoumall", "이유몰"),
    "halfclub.com": ("halfclub1", "하프클럽"),
    "hfashionmall.com": ("hfashion", "H패션몰"),
    "shoemarker.co.kr": ("smk", "슈마커"),
    "boribori.co.kr": ("boribori", "보리보리"),
    "babybjorn.kr": ("babybjorn", "Babybjorn"),
    "pulmuone.co.kr": ("pulmuone", "#풀무원"),
    "cjthemarket.com": ("cjbrand", "CJ더마켓"),
    "wellife.co.kr": ("dswellife", "대상웰라이프"),
    "kyobobook.co.kr": ("kbbook", "인터넷교보문고"),
    "yes24.com": ("yes24", "예스이십사"),
    "ypbooks.co.kr": ("ypbooks", "인터넷영풍문고"),
    "iherb.com": ("iherb", "아이허브"),
    "shein.com": ("shein", "쉬인"),
    "charleskeith.com": ("charlesnk", "찰스앤키스"),
    "posty.kr": ("posty", "포스티"),
    "naturerepublic.com": ("naturerep", "네이처리퍼블릭"),
    "clubclio.co.kr": ("clubclio", "클리오"),
    "stockx.com": ("stockx", "스탁엑스"),
    "farfetch.com": ("farfetch", "파페치"),
    "arket.com": ("arket", "ARKET"),
    "stories.com": ("stories", "&Otherstories"),
}

# 원문 게시물 본문을 읽는 방법: direct = 그대로 요청, reader = r.jina.ai 경유
SOURCE_READERS = {
    "eomisae.co.kr": "reader",
    "www.ppomppu.co.kr": "reader",
    "ppomppu.co.kr": "reader",
    "bbs.ruliweb.com": "reader",
    "m.ruliweb.com": "reader",
    "post.malltail.com": "reader",
    "www.clien.net": "direct",
    "clien.net": "direct",
    "www.dealbada.com": "direct",
    "dealbada.com": "direct",
    "www.algumon.com": "direct",
    "algumon.com": "direct",
}
READER_PREFIX = "https://r.jina.ai/"

# 커뮤니티·이미지·SNS 처럼 상품 페이지가 아닌 호스트
NON_PRODUCT = (
    "cafe.naver.com", "blog.naver.com", "m.blog.naver.com", "post.naver.com",
    "pstatic.net", "naver.com/cafe", "youtube.com", "youtu.be", "instagram.com",
    "facebook.com", "twitter.com", "x.com", "t.me", "band.us", "kakao.com/o",
    "open.kakao.com", "docs.google.com", "forms.gle", "linktr.ee", "tistory.com",
    "brunch.co.kr", "dcinside.com", "theqoo.net", "82cook.com", "ruliweb.com",
    "ppomppu.co.kr", "eomisae.co.kr", "clien.net", "dealbada.com", "algumon.com",
    "malltail.com", "hotdealmoeum.com", "dongnemart.com", "google.com", "apple.com",
    "adobe.com", "w3.org", "schema.org", "gstatic.com", "googletagmanager.com",
    "doubleclick.net", "kakao.co.kr", "nate.com", "daum.net", "navercorp.com",
    # 원문 페이지에 섞여 오는 광고/브랜드 목록 링크는 상품 페이지가 아니다
    "musinsa.com/brand/", "musinsa.com/brands/", "musinsa.com/ranking",
)

URL_RE = re.compile(r"https?://[^\s<>\"'\)\]}]+")
CAFE_RE = re.compile(r"https?://cafe\.naver\.com/(?:f-e/)?cafes/(\d+)/articles/(\d+)")


def fetch(url: str, timeout: int = 25, ua: str = UA, referer: str | None = None) -> str:
    if not url.isascii():  # 한글 경로(/k/기저귀)는 퍼센트 인코딩해서 보낸다
        url = urllib.parse.quote(url, safe=":/?&=%#")
    hdr = {"User-Agent": ua, "Accept-Language": "ko-KR,ko"}
    if referer:
        hdr["Referer"] = referer
    req = urllib.request.Request(url, headers=hdr)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def text_lines(chunk: str) -> list[str]:
    t = re.sub(r"<(script|style).*?</\1>", " ", chunk, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return [l.strip() for l in t.split("\n") if l.strip()]


def parse_list(page: str) -> list[dict]:
    """목록 HTML → [{id, title, price_text, shipping, seller, source, posted_at}]"""
    out, seen = [], set()
    for block in re.split(r'(?=<a[^>]+href="/deal/\d+")', page)[1:]:
        m = re.match(r'<a[^>]+href="/deal/(\d+)"', block)
        if not m:
            continue
        did = m.group(1)
        if did in seen:
            continue
        lines = text_lines(block[:4000])
        if not lines:
            continue
        meta = next((l for l in lines[:8] if META_RE.search(l)), None)
        if not meta:
            continue
        g = META_RE.search(meta).groupdict()
        seen.add(did)
        out.append({
            "id": did,
            "title": lines[0],
            "price_text": g["price"].strip(),
            "shipping": g["ship"],
            "seller": g["seller"].strip(),
            "source": g["source"].strip(),
            "posted_at": f'{g["date"]}T{g["time"]}:00+09:00',
        })
    return out


def parse_price(price_text: str) -> tuple[int | None, str | None]:
    """'16,900원' → (16900, None) / '가격 확인 필요' → (None, '가격 확인 필요')"""
    txt = price_text.replace("무료배송", "").strip(" ·")
    if "할인" in txt or "행사" in txt or ("%" in txt and "원" not in txt):
        return None, txt
    m = re.search(r"([\d,]{3,})\s*원", txt)
    if m:
        return int(m.group(1).replace(",", "")), None
    m = re.search(r"([\d,]{3,})", txt)
    if m:
        return int(m.group(1).replace(",", "")), None
    return None, txt or "가격 확인 필요"


def title_prices(title: str) -> tuple[int | None, int | None]:
    """제목의 '29,900원→15,650원' 같은 표기에서 (판매가, 정가)를 읽는다."""
    nums = [int(n.replace(",", "")) for n in re.findall(r"([\d,]{3,})\s*원", title)]
    if len(nums) >= 2 and "→" in title:
        return nums[1], nums[0]
    return None, None


# ── 단가(장당·개당·팩당…) 오인식 걸러내기 ────────────────────────────────────
# 목록 가격은 제목에서 뽑은 값이라 '장당 200원대부터' 같은 **단가**가 총가격으로 잡힌다.
# (2026-11-28: 모모래빗 기저귀 8팩 딜 45607 이 '200원'으로 표시됨 → 사용자 요청으로 제외)
MIN_TOTAL_PRICE = 1000  # 육아용품 총가격이 이보다 싸면 사실상 단가를 잘못 읽은 것이다
UNIT_WORDS = "장|개|팩|매|병|봉|입|정|포|캔|통|박스|세트|g|kg|ml|ℓ|l"
# 숫자 바로 앞: '장당 200원'·'팩당1,190원'
UNIT_BEFORE_RE = re.compile(r"(?:" + UNIT_WORDS + r")\s*당\s*$")
# 숫자 바로 뒤: '200원/장'·'1,000원당'
UNIT_AFTER_RE = re.compile(r"^\s*(?:원\s*)?[/당]\s*(?:" + UNIT_WORDS + r")")
# 숫자 바로 뒤: '200원대부터'·'200원부터' = 최저 단가
START_AFTER_RE = re.compile(r"^\s*대?\s*(?:부터|씩)")
# 가격 칸 자체가 단가로 적힌 경우: '팩당 845원'
UNIT_RATE_RE = re.compile(r"(?:" + UNIT_WORDS + r")\s*당|/\s*(?:" + UNIT_WORDS + r")")
UNIT_TEXT_RE = re.compile(
    r"((?:" + UNIT_WORDS + r")\s*당\s*[\d,]+\s*원(?:대)?)")


def price_in_unit_context(price: int, text: str) -> bool:
    """text 안에서 같은 숫자가 '장당 200원'·'200원/장'·'200원대부터'처럼 단가 자리에 있는지.

    숫자에 바로 붙은 단가 표기만 본다('12팩 6,900원 (팩당575원)' 처럼 다른 숫자의 단가는 무시).
    """
    if not price or not text:
        return False
    for m in re.finditer(r"([\d,]{1,9})\s*(?:원|₩)", text):
        try:
            v = int(m.group(1).replace(",", ""))
        except ValueError:
            continue
        if v != price:
            continue
        before = text[max(0, m.start() - 6): m.start()]
        after = text[m.end(): m.end() + 8]
        if UNIT_BEFORE_RE.search(before) or UNIT_AFTER_RE.search(after) or START_AFTER_RE.search(after):
            return True
    return False


def unit_price_reason(price: int | None, price_text: str = "", title: str = "") -> str | None:
    """그 값이 총가격이 아니라 단가(또는 단가에서 나온 최저가)로 보이면 이유를 돌려준다."""
    if not price:
        return None
    if UNIT_RATE_RE.search(price_text or ""):
        return "단가 표기('" + price_text.strip() + "')"
    for text in (price_text or "", title or ""):
        if price_in_unit_context(price, text):
            return f"단가 문맥('{text.strip()[:50]}')"
    if price < MIN_TOTAL_PRICE:
        return f"{MIN_TOTAL_PRICE:,}원 미만({price:,}원)"
    return None


# 숫자 바로 뒤: '78,000원 상당' = 증정품 가치 표기 (상품 가격이 아니다)
# 2026-12-14 02시: '분유쉐이커(78,000원 상당)까지 득템' 카시트 딜이 78,000원으로 잡혔다.
GIFT_VALUE_RE = re.compile(r"([\d,]{3,})\s*원\s*상당")


def gift_value_reason(price: int | None, price_text: str = "", title: str = "") -> str | None:
    """가격으로 읽은 숫자가 'N원 상당'(증정품 가치) 표기에서 나왔으면 이유를 돌려준다."""
    if not price:
        return None
    for text in (price_text or "", title or ""):
        for m in GIFT_VALUE_RE.finditer(text):
            try:
                v = int(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if v != price:
                continue
            # 같은 문맥에 상품 가격으로 볼 다른 숫자가 없을 때만 증정품 가치로 본다
            others = [n for n in re.findall(r"([\d,]{3,})\s*원", text)
                      if n.replace(",", "") != m.group(1).replace(",", "")]
            if not others:
                return f"증정품 가치 표기('{m.group(0).strip()}')"
    return None


def extract_unit_text(text: str) -> str | None:
    """제목의 '팩당 1,190원' 같은 단가 표기를 꺼낸다(총가격과 함께 보여 줄 unit)."""
    m = UNIT_TEXT_RE.search(text or "")
    if not m:
        return None
    txt = re.sub(r"\s+", " ", m.group(1)).strip()
    txt = re.sub(r"(당)\s*(?=\d)", r"\1 ", txt)   # '팩당575원' → '팩당 575원'
    return re.sub(r"([\d,])\s*원", r"\1원", txt)


def price_suspects(deals: list[dict]) -> list[tuple[dict, str]]:
    """deals 전체에서 비정상적으로 낮은 가격·단가 오인식 항목을 찾는다(전수 검사)."""
    out = []
    for d in deals:
        p = d.get("price")
        if not p:
            out.append((d, "가격 없음"))
            continue
        why = unit_price_reason(p, d.get("price_label") or "", d.get("raw") or d.get("title") or "")
        if not why:
            why = gift_value_reason(p, d.get("price_label") or "", d.get("raw") or d.get("title") or "")
        if why:
            out.append((d, why))
    return out


def clean_title(title: str) -> str:
    """커뮤니티 제목에서 이모지·과한 수식어를 걷어낸다."""
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u2B00-\u2BFF]", "", title)
    t = re.sub(r"\s{2,}", " ", t).strip(" -·|")
    return t[:90] or title[:90]


# ── 브랜드 보완 ──────────────────────────────────────────────────────────────
# 실제 상품 페이지에서 확인한 제목 (브랜드가 빠져 있던 딜). 확인한 날짜와 근거를 함께 적는다.
VERIFIED_TITLES = {
    # G마켓 상품 3094789285, 상품명 '시그니앙75 오션 70매 20팩 캡형 75g 고평량 엠보 아기물티슈',
    # 상품정보 브랜드 '아이러브베베' (2026-11-28 확인, 판매가 16,900원이 수집가와 같다)
    "55681": {
        "title": "아이러브베베 시그니앙75 오션 물티슈 70매 20팩 캡형 75g",
        "brand": "아이러브베베",
        "brand_src": "https://item.gmarket.co.kr/Item?goodscode=3094789285",
    },
    # 제목이 상품코드(NJ3NS62A)로 시작해 브랜드가 빠져 있던 딜. 29CM 상품 페이지와
    # G마켓 상품정보(브랜드 '노스페이스')에서 같은 상품임을 확인 (2026-11-28)
    "45339": {
        "title": "노스페이스 NJ3NS62A 남성 엘도라 EX 온볼 패딩 자켓 BLACK 12만원대",
        "brand": "노스페이스",
        "brand_src": "https://www.29cm.co.kr/products/4374121",
    },
}

# 브랜드 없이 짧은 제목 판별용: 이런 낱말로 시작하면 브랜드가 빠진 것으로 본다.
GENERIC_HEADS = (
    "물티슈", "기저귀", "분유", "이유식", "양말", "모자", "부츠", "패딩", "실내화",
    "가디건", "유산균", "영양제", "간식", "도마", "벽보", "트롤리", "정리함",
    "칫솔", "수세미", "핫팩", "물놀이", "장난감", "블록", "인형", "젖병", "쪽쪽이",
)
AGE_PREFIX = ("아기", "유아", "신생아", "아동", "키즈", "베이비", "어린이")
SPEC_HEAD_RE = re.compile(r"^\s*\d+(?:\.\d+)?\s*(?:g|kg|ml|l|매|개|팩|봉|정|입|cm|mm|호|%)", re.I)
SKU_HEAD_RE = re.compile(r"^\s*[A-Z]{1,3}\d[A-Z0-9-]{4,}\b")  # NJ3NS62A 처럼 상품코드로 시작
OG_TITLE_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\']og:title["\'][^>]*content=["\']([^"\']*)["\']', re.I)
OG_TITLE_RE_REV = re.compile(
    r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']og:title["\']', re.I)
HTML_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
BLOCKED_TITLE_HINT = ("Just a moment", "Access Denied", "Sign in", "로그인", "에러",
                      "봇 확인", "자동화", "쇼핑을 바꾸는 쇼핑")


def needs_brand(title: str) -> bool:
    """'75g 물티슈 20팩' 처럼 브랜드 없이 규격·일반명으로 시작하는 제목인지."""
    t = (title or "").strip()
    if not t:
        return False
    if SPEC_HEAD_RE.match(t):
        return True
    if SKU_HEAD_RE.match(t):  # 상품코드만 앞에 붙어 브랜드가 빠진 제목
        return True
    head = t.split()[0]
    for p in AGE_PREFIX:
        if head.startswith(p) and len(head) > len(p):
            head = head[len(p):]
            break
    return any(head.startswith(g) for g in GENERIC_HEADS)


def key_tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[0-9A-Za-z가-힣]+", text or "") if len(w) >= 2]


def same_product(deal_title: str, page_title: str) -> bool:
    """원래 제목의 낱말이 상품 페이지 제목에 모두 들어 있는지(같은 상품인지) 확인한다."""
    toks = key_tokens(deal_title)
    return bool(toks) and all(t in page_title for t in toks)


def product_page_title(url: str, timeout: int = 20) -> str | None:
    """상품 페이지의 og:title / <title>. 막히면 공개 리더(r.jina.ai)로 한 번 더 시도한다."""
    bodies = []
    try:
        bodies.append(fetch(url, timeout=timeout))
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass
    if not bodies:
        body = read_reader(url)
        if body:
            bodies.append(body)
    for body in bodies:
        if body.startswith("Title: "):  # 리더 결과
            t = body.split("\n", 1)[0][len("Title: "):].strip()
        else:
            m = OG_TITLE_RE.search(body) or OG_TITLE_RE_REV.search(body)
            t = m.group(1) if m else ""
            if not t:
                mt = HTML_TITLE_RE.search(body)
                t = mt.group(1) if mt else ""
            t = html.unescape(re.sub(r"\s+", " ", t)).strip()
        if not t or any(h in t for h in BLOCKED_TITLE_HINT):
            continue
        return t
    return None


def brand_title(deal_title: str, url: str | None, stats: dict) -> tuple[str | None, str | None]:
    """(보완한 제목, 근거 페이지 제목). 같은 상품임이 확인될 때만 제목을 바꾼다."""
    if not url:
        return None, None
    page = product_page_title(url)
    if not page:
        stats["brand_unread"] = stats.get("brand_unread", 0) + 1
        return None, None
    if not same_product(deal_title, page):
        stats["brand_mismatch"] = stats.get("brand_mismatch", 0) + 1
        return None, page
    return clean_title(page), page


# ── 상품 썸네일 ──────────────────────────────────────────────────────────────
# 상품 사진이 아닌 og:image 가 나오는 곳(원문 커뮤니티·블로그 글)
THUMB_NOT_PRODUCT = (
    "cafe.naver.com", "blog.naver.com", "m.blog.naver.com", "post.naver.com",
    "eomisae.co.kr", "ppomppu.co.kr", "clien.net", "dealbada.com", "algumon.com",
    "ruliweb.com", "malltail.com", "hotdealmoeum.com", "dongnemart.com",
    "instagram.com", "youtube.com", "youtu.be", "tistory.com", "brunch.co.kr",
    "dcinside.com", "theqoo.net", "82cook.com", "facebook.com", "x.com",
)
# 트래킹 픽셀·사이트 공통 이미지로 쓰이는 호스트 / 경로 조각
THUMB_BAD_IMG_HOSTS = ("shopv.pstatic.net", "google-analytics.com", "googletagmanager.com",
                       "doubleclick.net", "facebook.com", "t.co")
THUMB_BAD_IMG_HINTS = ("logo", "/og/", "og_image", "og-img", "noimage", "no_image", "no-img",
                       "blank.gif", "blank.png", "spacer", "1x1", "pixel", "default_img",
                       "defaultimg", "placeholder", "favicon")
THUMB_MIN_SIDE = 90        # 한 변이 90px 미만(아이콘·픽셀)은 상품 사진으로 보지 않는다
THUMB_RATIO = (0.45, 2.2)  # 가로 배너(사이트 공통 OG 이미지)를 걸러낸다
THUMB_TIMEOUT = 20


def meta_content(body: str, key: str) -> str | None:
    """<meta property|name="key" content="..."> 값을 속성 순서와 무관하게 읽는다."""
    k = re.escape(key)
    for pat in (
        r'<meta[^>]+(?:property|name|itemprop)\s*=\s*["\']' + k + r'["\'][^>]*?content\s*=\s*["\']([^"\']*)["\']',
        r'<meta[^>]+content\s*=\s*["\']([^"\']*)["\'][^>]*?(?:property|name|itemprop)\s*=\s*["\']' + k + r'["\']',
    ):
        m = re.search(pat, body, re.I)
        if m and m.group(1).strip():
            return html.unescape(m.group(1).strip())
    return None


def link_href(body: str, rel: str) -> str | None:
    """<link rel="rel ..." href="..."> 주소."""
    r = re.escape(rel)
    for pat in (
        r'<link[^>]+rel\s*=\s*["\'][^"\']*' + r + r'[^"\']*["\'][^>]*?href\s*=\s*["\']([^"\']+)["\']',
        r'<link[^>]+href\s*=\s*["\']([^"\']+)["\'][^>]*?rel\s*=\s*["\'][^"\']*' + r + r'[^"\']*["\']',
    ):
        m = re.search(pat, body, re.I)
        if m:
            return html.unescape(m.group(1).strip())
    return None


def jsonld_images(body: str) -> list[str]:
    """구조화 데이터(application/ld+json)의 image 값. (og 태그가 없는 상점 대비)"""
    out = []
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', body, re.S | re.I):
        for pat in (r'"image"\s*:\s*"([^"]+)"',
                    r'"image"\s*:\s*\[\s*"([^"]+)"',
                    r'"image"\s*:\s*\[?\s*\{[^}]*?"url"\s*:\s*"([^"]+)"',
                    r'"thumbnailUrl"\s*:\s*"([^"]+)"'):
            out += re.findall(pat, block, re.I)
    return out


def thumb_img_bad(url: str) -> bool:
    low = url.lower()
    host = host_of(url)
    if any(host == h or host.endswith("." + h) for h in THUMB_BAD_IMG_HOSTS):
        return True
    return any(h in low for h in THUMB_BAD_IMG_HINTS)


def norm_img_url(raw: str, page_url: str) -> str | None:
    """대표 이미지 주소를 절대 http(s) 주소로 다듬는다. 쓸 수 없는 값은 None."""
    u = html.unescape((raw or "").strip().strip("'\""))
    if not u or u.startswith("data:"):
        return None
    if u.startswith("//"):
        u = "https:" + u
    elif not u.lower().startswith(("http://", "https://")):
        u = urllib.parse.urljoin(page_url, u)
    p = urllib.parse.urlparse(u)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    return u


def thumb_candidates(body: str, page_url: str) -> list[str]:
    """상품 페이지 HTML → 대표 이미지 후보(og:image → twitter:image → image_src → JSON-LD)."""
    raw = []
    for key in ("og:image", "og:image:url", "og:image:secure_url",
                "twitter:image", "twitter:image:src"):
        v = meta_content(body, key)
        if v:
            raw.append(v)
    v = link_href(body, "image_src")
    if v:
        raw.append(v)
    raw += jsonld_images(body)
    out, seen = [], set()
    for u in raw:
        n = norm_img_url(u, page_url)
        if n and n not in seen and not thumb_img_bad(n):
            seen.add(n)
            out.append(n)
    return out


def img_size(head: bytes) -> tuple[int, int] | None:
    """이미지 앞부분 바이트에서 (가로, 세로)를 읽는다. PNG·JPEG·GIF·WebP."""
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", head[16:24])
        return int(w), int(h)
    if head[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", head[6:10])
        return int(w), int(h)
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        kind = head[12:16]
        if kind == b"VP8X":
            w = 1 + int.from_bytes(head[24:27], "little")
            h = 1 + int.from_bytes(head[27:30], "little")
            return w, h
        if kind == b"VP8 ":
            i = head.find(b"\x9d\x01\x2a", 16)
            if i > 0:
                w, h = struct.unpack("<HH", head[i + 3:i + 7])
                return w & 0x3FFF, h & 0x3FFF
        if kind == b"VP8L" and len(head) > 25:
            b = int.from_bytes(head[21:25], "little")
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        return None
    if head[:2] == b"\xff\xd8":  # JPEG: SOF 마커 찾기
        i = 2
        while i < len(head) - 9:
            if head[i] != 0xFF:
                i += 1
                continue
            m = head[i + 1]
            if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            ln = struct.unpack(">H", head[i + 2:i + 4])[0]
            if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                return int(w), int(h)
            i += 2 + ln
        return None
    return None


def probe_image(url: str, referer: str | None = None, timeout: int = 12) -> tuple[int, int] | None:
    """이미지 주소를 실제로 받아 보고 상품 사진으로 쓸 만한지 확인한다.

    Content-Type 이 image/* 이고, 한 변이 THUMB_MIN_SIDE 이상이며, 가로 배너가 아닌
    비율일 때만 (가로, 세로)를 돌려준다. Referer 를 막는 CDN 을 위해 한 번은 Referer 없이 재시도.
    """
    headers = [{"User-Agent": UA, "Accept": "image/*,*/*"}]
    if referer:
        headers[0]["Referer"] = referer
    for hdr in headers + [{"User-Agent": UA, "Accept": "image/*,*/*"}]:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr),
                                        timeout=timeout) as r:
                ctype = (r.headers.get("Content-Type") or "").lower()
                if not ctype.startswith("image/"):
                    return None
                head = r.read(65536)
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        dim = img_size(head)
        if not dim:
            return None
        w, h = dim
        if w < THUMB_MIN_SIDE or h < THUMB_MIN_SIDE:
            return None
        ratio = w / h if h else 0
        if not THUMB_RATIO[0] <= ratio <= THUMB_RATIO[1]:
            return None
        return w, h
    return None


def page_html(url: str, timeout: int = THUMB_TIMEOUT, wait: float = 3.0) -> str | None:
    """상품 페이지 HTML. 429·503 은 잠깐 쉬었다 한 번 더 시도한다."""
    for attempt in range(2):
        try:
            return fetch(url, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt == 0:
                time.sleep(wait)
                continue
            raise
    return None


def find_thumb(deal: dict, prev: dict, stats: dict, refresh: bool = False) -> str | None:
    """딜의 상품 페이지에서 대표 상품 이미지를 확인해 돌려준다(확인 못 하면 None).

    prev 에 이미 확인한 thumb 가 있으면 그대로 쓴다(refresh=True 면 다시 확인).
    """
    if prev.get("thumb") and not refresh:
        stats["thumb_kept"] = stats.get("thumb_kept", 0) + 1
        return prev["thumb"]
    pages = []
    for u in (deal.get("url_direct"), deal.get("origin")):
        if not u or not str(u).lower().startswith("http") or u in pages:
            continue
        host = host_of(u)
        if any(host == h or host.endswith("." + h) for h in THUMB_NOT_PRODUCT):
            continue
        pages.append(u)
    for page in pages:
        try:
            body = page_html(page)
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            stats["thumb_blocked"] = stats.get("thumb_blocked", 0) + 1
            print(f"  · {deal.get('id')} 썸네일: 상품 페이지를 못 읽음"
                  f"({getattr(e, 'code', None) or type(e).__name__}) {page[:70]}")
            continue
        if not body:
            continue
        for cand in thumb_candidates(body, page)[:3]:
            dim = probe_image(cand, referer=page)
            if dim:
                stats["thumb_ok"] = stats.get("thumb_ok", 0) + 1
                print(f"  · {deal.get('id')} 썸네일 {dim[0]}×{dim[1]} ← {cand[:90]}")
                return cand
        stats["thumb_unverified"] = stats.get("thumb_unverified", 0) + 1
        print(f"  · {deal.get('id')} 썸네일: 대표 이미지 후보가 검증을 통과하지 못함 {page[:70]}")
    stats["thumb_none"] = stats.get("thumb_none", 0) + 1
    return None


def categorize(title: str, seller: str = "", source: str = "") -> str:
    body = f"{title} {seller}"
    # ① 기저귀·물티슈가 가장 확실하다
    for w in CAT_RULES[0][1]:
        if w in body:
            return "diaper"
    # ② 레고·장난감처럼 장난감임이 분명한 말은 '원피스'(레고 원피스) 같은 의류 낱말보다 먼저 본다
    if any(w in body for w in TOY_FIRST_WORDS):
        return "toy"
    # ③ 분유·이유식: '젖병세정제'·'젖병세척솔' 처럼 젖병 관련 용품은 식품이 아니다
    food_body = body
    if "젖병" in food_body and any(h in food_body for h in BOTTLE_SUPPLY_HINTS):
        food_body = food_body.replace("젖병", "")
    if any(w in food_body for w in CAT_RULES[1][1]):
        return "food"
    # ④ 의류·신발
    if any(w in body for w in CAT_RULES[2][1]):
        return "cloth"
    # ⑤ 나머지는 장난감·용품
    return "toy"


# ── 링크 해석 ────────────────────────────────────────────────────────────────
def host_of(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).netloc.lower()
    except ValueError:
        return ""


def is_mall(url: str) -> bool:
    low = url.lower()
    if any(bad in low for bad in NON_PRODUCT):
        return False
    host = host_of(low)
    if not host:
        return False
    return any(host == d or host.endswith("." + d) for d in MALL_DOMAINS)


def unwrap_affiliate(url: str) -> str:
    """제휴/클릭 래퍼에서 실제 상품 주소를 꺼낸다. (링크프라이스 click.php?...&tu=, 링크프로인 등)"""
    low = url.lower()
    if any(k in low for k in ("linkprice.com", "linkprice.co.kr", "linkproin.com", "tenping.kr")):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        for k in ("tu", "url", "u", "link"):
            if q.get(k):
                inner = urllib.parse.unquote(q[k][0])
                if inner.startswith("http"):
                    return unwrap_affiliate(inner)
    return url


def clean_params(url: str) -> str:
    """추적용 utm_* 파라미터만 걷어낸다."""
    p = urllib.parse.urlparse(url)
    if not p.query:
        return url
    keep = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")]
    if len(keep) == len(urllib.parse.parse_qsl(p.query, keep_blank_values=True)):
        return url
    return urllib.parse.urlunparse(p._replace(query=urllib.parse.urlencode(keep)))


def linkprice_merchants(timeout: int = 10) -> dict[str, tuple[str, str]]:
    """A 코드로 지금 쓸 수 있는 머천트 표(도메인 → (머천트 ID, 이름)).

    링크프라이스 어필리에이트 API 에서 승인(APR)·딥링크 허용 머천트만 골라 만든다.
    API 를 못 부르면 확인해 둔 대체 표를 쓴다.
    (미승인(REQ) 머천트를 감싸면 링크프라이스 오류 페이지로 가 클릭이 깨진다)
    """
    url = LINKPRICE_MERCHANT_API.format(a_code=LINKPRICE_A_CODE, subscription="apr")
    try:
        body = fetch(url, timeout=timeout, ua="Mozilla/5.0 (compatible; bebedeal/1.0)")
        rows = json.loads(body)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as e:
        print(f"  · 링크프라이스 머천트 목록을 못 읽어 대체 표를 쓴다: {e}", file=sys.stderr)
        return dict(LINKPRICE_FALLBACK_MERCHANTS)
    table: dict[str, tuple[str, str]] = {}
    for m in rows if isinstance(rows, list) else []:
        if m.get("subscript") != "APR" or m.get("deeplink_yn") != "Y":
            continue
        # www·m·shop 같은 하위도메인은 대표 도메인으로 줄여서 받는다(하위도메인은 매칭에서 걸린다).
        host = re.sub(r"^(?:www\d*|m|c|rd|shop|nol|travel|kr)\.", "",
                      host_of(m.get("merchant_url") or ""))
        mid = m.get("merchant_id")
        if host and mid:
            table[host] = (mid, m.get("merchant_name") or mid)
    return table or dict(LINKPRICE_FALLBACK_MERCHANTS)


def linkprice_affiliate(url: str,
                        merchants: dict[str, tuple[str, str]]) -> tuple[str, str, str] | None:
    """상품 직링크 → (제휴 딥링크, 머천트 ID, 머천트 이름). 매핑된 승인 머천트가 없으면 None."""
    host = host_of(url)
    if not host:
        return None
    hit = None
    for domain, (mid, name) in merchants.items():
        if host == domain or host.endswith("." + domain):
            if hit is None or len(domain) > len(hit[0]):
                hit = (domain, mid, name)
    if not hit:
        return None
    _, mid, name = hit
    # l=9999&l_cd1=3&l_cd2=0 이어야 tu(목적지)가 살아 있다. l=0000(기본 링크)은 몰 메인으로 보낸다.
    click = "{}?m={}&a={}&l=9999&l_cd1=3&l_cd2=0&tu={}".format(
        LINKPRICE_CLICK, mid, LINKPRICE_A_CODE, urllib.parse.quote(url, safe=""))
    return click, mid, name


def deal_links(deal_id: str, url: str | None, url_kind: str | None,
               merchants: dict[str, tuple[str, str]] | None) -> dict:
    """딜의 클릭 링크를 정한다. 상품 직링크가 승인된 머천트 것이면 제휴 링크로 감싼다."""
    if url_kind != "mall" or not url:
        return {"url": f"{BASE}/deal/{deal_id}", "url_kind": "info",
                "url_direct": None, "affiliate": None, "merchant": None}
    direct = unwrap_affiliate(url)
    aff = linkprice_affiliate(direct, merchants) if merchants else None
    return {
        "url": aff[0] if aff else direct,
        "url_kind": "mall",
        "url_direct": direct,
        "affiliate": "linkprice" if aff else None,
        "merchant": aff[1] if aff else None,
    }


def link_looks_truncated(url: str) -> bool:
    """본문에 ...로 줄여 쓴 주소는 실제 페이지 주소가 아니다."""
    return "..." in url or "\u2026" in url or any(ch.isspace() for ch in url)


def info_page_ok(deal_id: str, timeout: int = 15) -> bool:
    """공개 정보 페이지가 실제로 열리는지 확인한다(없는 딜은 '찾는 딜이 없어요')."""
    try:
        page = fetch(f"{BASE}/deal/{deal_id}", timeout=timeout)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return False
    m = HTML_TITLE_RE.search(page) or OG_TITLE_RE.search(page) or OG_TITLE_RE_REV.search(page)
    title = _html.unescape(m.group(1)) if m else ""
    return "찾는 딜이 없어요" not in title


def check_links(deals: list[dict]) -> list[str]:
    """클릭 링크 점검: https 이고 cafe.naver.com 이 아니며, 제휴 링크에는 A 코드가 들어 있을 것."""
    bad = [d["id"] for d in deals
           if not (d.get("url") or "").startswith("https://")
           or "cafe.naver.com" in (d.get("url") or "")]
    bad += [d["id"] for d in deals
            if d.get("affiliate") == "linkprice" and LINKPRICE_A_CODE not in (d.get("url") or "")]
    if bad:
        print(f"! 잘못된 url {len(bad)}건: {bad[:5]}", file=sys.stderr)
    return bad
def normalize_links(cands: list[str]) -> list[str]:
    out, seen = [], set()
    for c in cands:
        c = _html.unescape(c.strip()).strip('.,;)\'"')
        if not c.startswith("http"):
            continue
        # 본문에 보기 좋게 줄여 쓴 주소(.../s...&page=1)는 실제 페이지가 아니다.
        if "..." in c or "\u2026" in c or any(ch.isspace() for ch in c):
            continue
        c = unwrap_affiliate(c)
        c = clean_params(c)
        if c in seen:
            continue
        seen.add(c)
        out.append(c)
    return out


def extract_urls(markup: str) -> list[str]:
    """HTML/마크다운에서 링크 후보를 뽑는다 (href + 본문에 적힌 주소)."""
    cands = [html.unescape(h) for h in re.findall(r'href="([^"]+)"', markup)]
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    cands += URL_RE.findall(text)
    return normalize_links(cands)


def pick_mall_link(urls: list[str], seller: str = "") -> str | None:
    """후보 중 'https' 상품 페이지를 고른다. 판매처가 맞는 링크 → 상세 경로가 있는 링크 순."""
    mall = [u for u in urls if u.startswith("https://") and is_mall(u)]
    if not mall:
        return None
    hint = SELLER_HINT.get(seller.strip(), "")

    def score(u: str) -> tuple:
        host = host_of(u)
        path = urllib.parse.urlparse(u).path.strip("/")
        seller_ok = 0 if (hint and hint in host) else 1
        deep = 0 if path else 1
        return (seller_ok, deep)

    mall.sort(key=score)
    return mall[0]


def cafe_article(cafe_id: str, article_id: str) -> str | None:
    """네이버 카페 글 본문 HTML. 비회원도 읽을 수 있는 공개 글만 가져온다."""
    api = f"https://apis.naver.com/cafe-web/cafe-articleapi/v2.1/cafes/{cafe_id}/articles/{article_id}"
    ref = f"https://cafe.naver.com/f-e/cafes/{cafe_id}/articles/{article_id}"
    try:
        body = fetch(api, referer=ref)
        data = json.loads(body)
        art = data.get("result", {}).get("article") or {}
        return art.get("contentHtml") or ""
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as e:
        print(f"    · 카페 본문 실패 {cafe_id}/{article_id}: {e}", file=sys.stderr)
        return None


def read_reader(url: str) -> str | None:
    """r.jina.ai 공개 리더로 본문을 읽는다(직접 요청이 막힌 사이트용)."""
    try:
        body = fetch(READER_PREFIX + url, ua="Mozilla/5.0 (compatible; bebedeal/1.0)")
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"    · 리더 실패 {url}: {e}", file=sys.stderr)
        return None
    if "Target URL returned error" in body[:600]:
        print(f"    · 리더가 원문을 못 읽음: {url}", file=sys.stderr)
        return None
    return body


def resolve_purchase_link(origin: str, seller: str, stats: dict) -> tuple[str | None, str]:
    """원문 게시물 → (상품 링크, 근거). 못 찾으면 (None, 이유)."""
    if not origin:
        return None, "원문 없음"
    m = CAFE_RE.match(origin)
    if m:
        html_body = cafe_article(m.group(1), m.group(2))
        if html_body is None:
            stats["cafe_fail"] = stats.get("cafe_fail", 0) + 1
            return None, "카페 글 읽기 실패(삭제·비공개)"
        if not html_body.strip():
            return None, "카페 본문 비어 있음"
        stats["cafe"] = stats.get("cafe", 0) + 1
        link = pick_mall_link(extract_urls(html_body), seller)
        return link, ("카페 본문에 상품 링크 있음" if link else "카페 본문에 상품 링크 없음(이미지·매장구매)")
    host = host_of(origin).replace("www.", "")
    mode = SOURCE_READERS.get(host_of(origin)) or SOURCE_READERS.get(host)
    if not mode:
        return None, "모르는 출처"
    if mode == "reader":
        body = read_reader(origin)
    else:
        try:
            body = fetch(origin, timeout=20)
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"    · 원문 직접 요청 실패({e}) → 리더로 재시도: {origin}", file=sys.stderr)
            body = read_reader(origin)
    if not body:
        return None, "원문 읽기 실패"
    stats["origin"] = stats.get("origin", 0) + 1
    link = pick_mall_link(extract_urls(body), seller)
    return link, ("원문 본문에 상품 링크 있음" if link else "원문 본문에 상품 링크 없음")


def resolve_source_url(deal_id: str) -> str | None:
    """상세 페이지에서 원문(커뮤니티 게시물) 링크를 찾는다."""
    try:
        page = fetch(f"{BASE}/deal/{deal_id}")
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"  ! {deal_id} 상세 실패: {e}", file=sys.stderr)
        return None
    for href in re.findall(r'href="([^"]+)"', page):
        url = html.unescape(href)
        if url.startswith("http") and not any(p in url for p in PARTNER_SKIP):
            return url
    return None


def print_thumb_stats(deals: list[dict], stats: dict) -> None:
    have = sum(1 for d in deals if d.get("thumb"))
    print(f"썸네일: 확보 {have}건 · 대체 아이콘 {len(deals) - have}건 "
          f"(새로 확인 {stats.get('thumb_ok', 0)} · 못 읽은 페이지 {stats.get('thumb_blocked', 0)} · "
          f"검증 실패 {stats.get('thumb_unverified', 0)})")


def main() -> int:
    ap = argparse.ArgumentParser(description="육아 핫딜 수집 → deals.json")
    ap.add_argument("--days", type=int, default=3, help="최근 며칠치를 남길지 (기본 3)")
    ap.add_argument("--max", type=int, default=60, help="최대 수집 건수 (기본 60)")
    ap.add_argument("--out", type=Path, default=HERE / "deals.json")
    ap.add_argument("--nojs", action="store_true", help="deals.js 를 만들지 않는다")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않는다")
    ap.add_argument("--sleep", type=float, default=0.4, help="요청 간 대기(초)")
    ap.add_argument("--link-budget", type=int, default=40,
                    help="한 번에 새로 확인할 원문 링크 수 상한 (기본 40)")
    ap.add_argument("--brand-budget", type=int, default=12,
                    help="한 번에 상품 페이지로 브랜드를 확인할 제목 수 상한 (기본 12)")
    ap.add_argument("--stats", action="store_true", help="링크 해석 통계를 출력한다")
    ap.add_argument("--no-affiliate", action="store_true",
                    help="링크프라이스 제휴 링크로 감싸지 않는다")
    ap.add_argument("--relink", action="store_true",
                    help="수집 없이 기존 deals.json 의 클릭 링크만 다시 계산한다(제휴 링크 반영)")
    ap.add_argument("--audit", action="store_true",
                    help="기존 deals.json 의 가격을 전수 검사한다(1,000원 미만·단가 오인식)")
    ap.add_argument("--thumbs", action="store_true",
                    help="수집하지 않고 기존 deals.json 의 상품 썸네일(thumb)만 채운다")
    ap.add_argument("--refresh-thumbs", action="store_true",
                    help="이미 확인한 thumb 도 상품 페이지에서 다시 확인한다")
    ap.add_argument("--thumb-budget", type=int, default=30,
                    help="한 번에 썸네일을 새로 확인할 딜 수 상한 (기본 30)")
    args = ap.parse_args()

    now = datetime.now(KST)
    cutoff = (now - timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M")

    # 링크프라이스: A 코드로 승인된 머천트 표 (못 읽으면 확인해 둔 대체 표)
    merchants = None if args.no_affiliate else linkprice_merchants()
    if merchants:
        print(f"링크프라이스 {LINKPRICE_A_CODE}: 쓸 수 있는 머천트 {len(merchants)}개")

    # 기존 데이터 (손본 제목·카테고리·hot 플래그, 이미 확인한 링크 재사용)
    existing = {}
    if args.out.exists():
        try:
            old = json.loads(args.out.read_text(encoding="utf-8"))
            existing = {d["id"]: d for d in old.get("deals", [])}
        except (json.JSONDecodeError, KeyError):
            print("! 기존 deals.json 을 읽지 못해 새로 만든다", file=sys.stderr)

    # --relink: 수집원을 다시 읽지 않고 기존 딜의 클릭 링크만 다시 계산한다
    if args.relink:
        if not existing:
            print("! --relink 할 기존 deals.json 이 없다", file=sys.stderr)
            return 1
        old_doc = json.loads(args.out.read_text(encoding="utf-8"))
        deals = []
        wrapped = 0
        dropped = 0
        tstats: dict = {}
        thumb_budget = args.thumb_budget
        for d in old_doc.get("deals", []):
            why = unit_price_reason(d.get("price"), d.get("price_label") or "",
                                    d.get("raw") or d.get("title") or "")
            if why:  # 숫자 가격 없음·단가 오인식은 내보내지 않는다
                dropped += 1
                print(f"  · {d['id']} 제외: {why}")
                continue
            ex_why = exclude_reason(d.get("title") or d.get("raw") or "", True)
            if ex_why:  # 성인·반려동물 딜은 링크 재계산에서도 뺄다
                dropped += 1
                print(f"  · {d['id']} 제외: {ex_why}")
                continue
            src = d.get("url_direct") or (d.get("url") if d.get("url_kind") == "mall" else None)
            links = deal_links(d["id"], src, d.get("url_kind"), merchants)
            wrapped += 1 if links["affiliate"] else 0
            d.update(links)
            # 썸네일도 함께 갱신한다(이미 확인한 값은 그대로, 새로 확인할 때만 예산을 쓴다)
            prev_thumb = d.get("thumb")
            if prev_thumb and not args.refresh_thumbs:
                d["thumb"] = prev_thumb
            elif thumb_budget > 0:
                thumb_budget -= 1
                d["thumb"] = find_thumb(d, {}, tstats)
            else:
                d["thumb"] = prev_thumb
            deals.append(d)
        deals = dedupe_deals(deals, tstats)
        old_doc["deals"] = deals
        bad = check_links(deals)
        print(f"링크 재계산 {len(deals)}건 · 제휴 링크 {wrapped}건 · 가격 없음 제외 {dropped}건")
        print_thumb_stats(deals, tstats)
        if args.dry_run:
            for d in deals:
                print(f"  {d['id']} [{d.get('merchant') or d['url_kind']}] {d['seller']} → {d['url']}")
            return 0 if not bad else 1
        args.out.write_text(json.dumps(old_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not args.nojs:
            args.out.with_suffix(".js").write_text(
                "// 자동 생성: deals.json → window.DEAL_DATA (file:// 에서도 열리도록)\n"
                "window.DEAL_DATA = " + json.dumps(old_doc, ensure_ascii=False, indent=2) + ";\n",
                encoding="utf-8")
        print(f"저장: {args.out}")
        return 0 if not bad else 1

    # --thumbs: 수집 없이 기존 deals.json 의 상품 썸네일만 채운다
    if args.thumbs:
        if not existing:
            print("! --thumbs 할 기존 deals.json 이 없다", file=sys.stderr)
            return 1
        old_doc = json.loads(args.out.read_text(encoding="utf-8"))
        tstats: dict = {}
        budget = args.thumb_budget
        for d in old_doc.get("deals", []):
            prev_thumb = d.get("thumb")
            if prev_thumb and not args.refresh_thumbs:
                print(f"  · {d['id']} 썸네일 유지")
                continue
            if budget <= 0:
                d["thumb"] = prev_thumb
                break
            budget -= 1
            d["thumb"] = find_thumb(d, {} if args.refresh_thumbs else d, tstats)
            time.sleep(args.sleep)
        if args.dry_run:
            for d in old_doc.get("deals", []):
                print(f"  {d['id']} {d.get('thumb') or '—'}")
            print_thumb_stats(old_doc.get("deals", []), tstats)
            return 0
        args.out.write_text(json.dumps(old_doc, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        if not args.nojs:
            args.out.with_suffix(".js").write_text(
                "// 자동 생성: deals.json → window.DEAL_DATA (file:// 에서도 열리도록)\n"
                "window.DEAL_DATA = " + json.dumps(old_doc, ensure_ascii=False, indent=2) + ";\n",
                encoding="utf-8")
        print_thumb_stats(old_doc.get("deals", []), tstats)
        print(f"저장: {args.out}")
        return 0

    # --audit: 수집 없이 기존 deals.json 의 가격만 전수 검사한다
    if args.audit:
        bad_prices = price_suspects(list(existing.values()))
        if not bad_prices:
            print(f"가격 전수 검사 {len(existing)}건: 단가 오인식·비정상 저가 없음")
            return 0
        print(f"가격 전수 검사 {len(existing)}건: 의심 {len(bad_prices)}건")
        for d, why in bad_prices:
            print(f"  {d['id']} {d.get('price')}원 · {why} · {d.get('title', '')[:60]}")
        return 1

    # 1~2) 목록 수집 (어느 경로에서 왔는지 paths 에 남긴다)
    found: dict[str, dict] = {}
    for path in LIST_PATHS:
        url = BASE + path
        try:
            page = fetch(url)
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"! {url} 실패: {e}", file=sys.stderr)
            time.sleep(args.sleep)
            continue
        rows = parse_list(page)
        print(f"{path}: {len(rows)}건")
        for r in rows:
            if r["posted_at"] < cutoff:
                continue
            if r["id"] in found:
                found[r["id"]]["paths"].add(path)
            else:
                r["paths"] = {path}
                found[r["id"]] = r
        time.sleep(args.sleep)

    if not found:
        print("수집된 딜이 없다. 사이트 구조가 바뀌었는지 확인할 것.", file=sys.stderr)
        return 1

    # 2.5) 제목 1차 필터: 반려동물·성인 딜은 빼고, /category/baby 밖에서 들어온 딜은
    #      육아·키즈 화이트리스트를 통과한 것만 남긴다.
    stats = {"mall": 0, "info": 0, "reused": 0, "no_price": 0, "brand_fixed": 0}
    filtered: dict[str, dict] = {}
    for did, r in found.items():
        why = exclude_reason(r["title"], BABY_CATEGORY_PATH in r.get("paths", ()))
        if why:
            print(f"  · {did} 제외 ({why}): {r['title'][:50]}")
            if why.startswith("반려"):
                key = "excluded_pet"
            elif "성인" in why:
                key = "excluded_adult"
            else:
                key = "excluded_not_baby"
            stats[key] = stats.get(key, 0) + 1
            continue
        filtered[did] = r
    # 같은 제목으로 반복 게시된 딜은 가장 최신 1건만 남긴다(링크 확인 전에 줄여 요청을 아낀다)
    seen_titles: set[str] = set()
    deduped: dict[str, dict] = {}
    for did, r in sorted(filtered.items(), key=lambda kv: (kv[1]["posted_at"], kv[0]), reverse=True):
        nt = norm_title(r["title"])
        if nt and nt in seen_titles:
            print(f"  · {did} 같은 제목 중복 → 제외: {r['title'][:50]}")
            stats["dup_title"] = stats.get("dup_title", 0) + 1
            continue
        if nt:
            seen_titles.add(nt)
        deduped[did] = r
    found = deduped
    if not found:
        print("필터를 통과한 딜이 없다.", file=sys.stderr)
        return 1
    print(f"필터 후 {len(found)}건 (제외: 반려동물 {stats.get('excluded_pet', 0)} · "
          f"성인·공용 {stats.get('excluded_adult', 0)} · 육아 무관 {stats.get('excluded_not_baby', 0)} · "
          f"제목 중복 {stats.get('dup_title', 0)})")

    # 3) 원문 링크 + 구매 링크 + 정리
    deals = []
    budget = args.link_budget
    brand_budget = args.brand_budget
    thumb_budget = args.thumb_budget
    for did, r in sorted(found.items(), key=lambda kv: kv[1]["posted_at"], reverse=True)[: args.max]:
        prev = existing.get(did, {})
        price, label = parse_price(r["price_text"])
        t_price, t_list = title_prices(r["title"])
        unit_why = None
        gift_why = None
        if t_price:  # 제목에 '정가→판매가'가 있으면 그 판매가가 총가격이다
            price, label = t_price, None
        else:
            unit_why = unit_price_reason(price, r["price_text"], r["title"])
            if unit_why:  # 단가를 총가격으로 읽은 딜은 총가격을 확인할 수 없으므로 내보내지 않는다
                print(f"  · {did} 단가로 보이는 가격 → 제외 ({unit_why})")
                stats["unit_suspect"] = stats.get("unit_suspect", 0) + 1
                price, label = None, None
            else:
                gift_why = gift_value_reason(price, r["price_text"], r["title"])
                if gift_why:  # 증정품 가치를 상품 가격으로 읽은 딜도 총가격을 모르므로 뺀다
                    print(f"  · {did} 증정품 가치로 보이는 가격 → 제외 ({gift_why})")
                    stats["gift_value"] = stats.get("gift_value", 0) + 1
                    price, label = None, None
        list_price = prev.get("list_price") or t_list

        # 숫자 가격을 확인하지 못한 딜(가격 확인 필요·할인 행사 등)은 목록에서 뺀다.
        if not price or price <= 0:
            if not unit_why and not gift_why:
                stats["no_price"] += 1
                print(f"  · {did} 가격 없음('{r['price_text']}') → 제외")
            continue

        origin = prev.get("origin") or resolve_source_url(did)
        if not prev.get("origin") and origin:
            time.sleep(args.sleep)

        # 이미 확인한 링크는 그대로 쓴다(상품 링크만 재사용, info 는 다시 시도하지 않음)
        url, url_kind = prev.get("url"), prev.get("url_kind")
        if url and url_kind == "mall":
            url = unwrap_affiliate(url)  # 예전에 감싸 둔 제휴 링크는 직링크로 되돌려 쓴다
            stats["reused"] += 1
        elif url and url_kind == "info" and prev.get("origin") == origin:
            url = prev.get("url_direct") or None
            stats["reused"] += 1
        else:
            if origin and budget > 0:
                budget -= 1
                mall_url, why = resolve_purchase_link(origin, r["seller"], stats)
                if mall_url:
                    url, url_kind = mall_url, "mall"
                else:
                    print(f"  · {did} 상품 링크 없음({why}) → 공개 정보 페이지")
            else:
                url, url_kind = None, None

        # 썸네일: 이미 확인한 값은 그대로, 새로 확인할 때만 예산을 쓴다
        if prev.get("thumb") and not args.refresh_thumbs:
            thumb = prev["thumb"]
        elif thumb_budget > 0:
            thumb_budget -= 1
            thumb = find_thumb({"id": did, "url_direct": url, "origin": origin}, {}, stats)
        else:
            thumb = prev.get("thumb")

        links = deal_links(did, url, url_kind, merchants)
        if links["url_kind"] == "mall":
            stats["mall"] += 1
            if links["affiliate"]:
                stats["affiliate"] = stats.get("affiliate", 0) + 1
        else:
            stats["info"] += 1

        # 제목: ① 확인해 둔 상품 페이지 제목 → ② 기존에 손본 제목 → ③ 원문 제목
        fixed = VERIFIED_TITLES.get(did)
        title = fixed["title"] if fixed else (prev.get("title") or clean_title(r["title"]))
        brand = (fixed or {}).get("brand") or prev.get("brand")
        brand_src = (fixed or {}).get("brand_src") or prev.get("brand_src")
        # 브랜드가 빠진 짧은 제목은 상품 페이지 제목으로 보완한다(같은 상품임이 확인될 때만).
        if not fixed and not brand and brand_budget > 0 and needs_brand(title):
            brand_budget -= 1
            new_title, page_title = brand_title(title, links["url_direct"], stats)
            if new_title and new_title != title:
                print(f"  · {did} 브랜드 보완: '{title}' → '{new_title}'")
                title = new_title
                brand_src = links["url_direct"]
                stats["brand_fixed"] += 1
            elif page_title:
                print(f"  · {did} 다른 상품으로 보여 제목을 그대로 둠: '{title}' ≠ '{page_title[:60]}'")
            else:
                print(f"  · {did} 상품 페이지를 읽지 못해 제목을 그대로 둠: '{title}'")

        # 단가 표기: 손본 값 → 제목의 '팩당 1,190원'. 단가 숫자가 총가격과 같으면 단가가 아니다.
        unit = prev.get("unit")
        if not unit:
            unit = extract_unit_text(r["title"]) or extract_unit_text(title)
            if unit and int(re.sub(r"\D", "", unit) or 0) == price:
                unit = None

        deal = {
            "id": did,
            "title": title,
            "raw": prev.get("raw") or (r["title"] if r["title"] != clean_title(r["title"]) else None),
            "price": price,
            "price_label": label,
            "list_price": list_price,
            "unit": unit,
            "seller": r["seller"],
            "shipping": r["shipping"],
            "source": r["source"],
            "cat": prev.get("cat") or categorize(r["title"], r["seller"]),
            "kind": prev.get("kind"),
            "note": prev.get("note"),
            "posted_at": r["posted_at"],
            "hot": prev.get("hot", False),
            "url": links["url"],
            "url_kind": links["url_kind"],
            "url_direct": links["url_direct"],
            "affiliate": links["affiliate"],
            "merchant": links["merchant"],
            "origin": origin,
            "via": f"{BASE}/deal/{did}",
            "thumb": thumb,
        }
        if brand:
            deal["brand"] = brand
        if brand_src:
            deal["brand_src"] = brand_src
        deals.append(deal)

    deals = [d for d in deals if d.get("price")]  # 숫자 가격 없는 딜은 내보내지 않는다
    suspects = price_suspects(deals)  # 단가 오인식·비정상 저가 전수 검사
    if suspects:
        drop = {id(d) for d, _ in suspects}
        for d, why in suspects:
            print(f"  ! {d['id']} 가격 의심({why}) → 제외", file=sys.stderr)
        deals = [d for d in deals if id(d) not in drop]
    if not deals:
        print("원문 링크를 하나도 확인하지 못했다.", file=sys.stderr)
        return 1

    # 4) 같은 상품(상품 ID·정규화 제목) 중복은 1건만 남긴다: 직링크 → 최신 → 저가 순
    deals = dedupe_deals(deals, stats)

    bad = check_links(deals)

    # 깨진 링크는 내보내지 않는다: 잘린 상품 주소는 공개 정보 페이지로 돌리고,
    # 정보 페이지마저 없는(삭제·만료) 딜은 목록에서 뺀다.
    kept, gone = [], []
    for d in deals:
        url = d.get("url") or ""
        if d.get("url_kind") == "mall" and not link_looks_truncated(url):
            kept.append(d)
            continue
        if d.get("url_kind") == "mall":
            d.update(deal_links(d["id"], None, None, merchants))
        if info_page_ok(d["id"]):
            kept.append(d)
        else:
            gone.append(d["id"])
    if gone:
        print(f"정보 페이지가 없는 딜 {len(gone)}건은 제외: {gone}")
    deals = kept
    if not deals:
        print("남은 딜이 없다.", file=sys.stderr)
        return 1

    doc = {
        "site": {
            "name": "베베딜",
            "tagline": "육아 핫딜 모음",
            "updated_at": now.replace(microsecond=0).isoformat(),
            "window": f"{deals[-1]['posted_at'][:10]} ~ {deals[0]['posted_at'][:10]}",
        },
        "categories": CATEGORIES,
        "deals": deals,
    }

    print(f"수집 {len(deals)}건 · {doc['site']['window']}")
    print_thumb_stats(deals, stats)
    print(f"제외: 반려동물 {stats.get('excluded_pet', 0)}건 · 성인·공용 {stats.get('excluded_adult', 0)}건 · "
          f"육아 무관 {stats.get('excluded_not_baby', 0)}건 · "
          f"중복 {stats.get('dup_title', 0) + stats.get('dup', 0)}건")
    if stats.get("gift_value"):
        print(f"증정품 가치를 상품 가격으로 읽은 딜 {stats['gift_value']}건은 목록에서 제외했다")
    if stats["no_price"]:
        print(f"가격 없는 딜 {stats['no_price']}건은 목록에서 제외했다")
    if stats.get("unit_suspect"):
        print(f"단가를 총가격으로 읽은 딜 {stats['unit_suspect']}건은 목록에서 제외했다")
    if args.stats:
        print(f"링크: 상품 {stats['mall']}건(제휴 {stats.get('affiliate', 0)}건) · "
              f"정보페이지 {stats['info']}건 · 재사용 {stats['reused']}건")
        print(f"브랜드 보완 {stats['brand_fixed']}건 · 상품 페이지 못 읽음 {stats.get('brand_unread', 0)}건 · "
              f"다른 상품 {stats.get('brand_mismatch', 0)}건")
    if args.dry_run:
        for d in deals:
            print(f"  {d['id']} [{d.get('merchant') or d['url_kind']}] {d['seller']} {d['cat']} "
                  f"{d['title'][:30]} → {d['url']}")
        return 0 if not bad else 1

    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.nojs:
        js = args.out.with_suffix(".js")
        js.write_text(
            "// 자동 생성: deals.json → window.DEAL_DATA (file:// 에서도 열리도록)\n"
            "window.DEAL_DATA = " + json.dumps(doc, ensure_ascii=False, indent=2) + ";\n",
            encoding="utf-8",
        )
    print(f"저장: {args.out}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())

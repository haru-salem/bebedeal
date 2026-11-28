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

주의
  - 가격은 수집 시점 값이다. '가격 확인 필요'/'할인 행사' 처럼 숫자가 없는 딜은
    price 를 null 로 두고 price_label 에 원문 표기를 그대로 담는다(값을 지어내지 않는다).
  - 사이트 구조가 바뀌면 LIST_BLOCK / META_RE 정규식을 손봐야 한다.
"""

from __future__ import annotations

import argparse
import html
import html as _html
import json
import re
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
LIST_PATHS = [
    "/category/baby",   # 육아 카테고리 전체(기본 수집원)
    "/k/기저귀",
    "/k/물티슈",
    "/k/분유",
    "/k/이유식",
    "/k/아기",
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

PARTNER_SKIP = ("hotdealmoeum.com", "dongnemart.com", "blog.hotdealmoeum.com")

META_RE = re.compile(
    r"(?P<price>[^·]+?)\s·\s*(?:(?P<ship>무료배송)\s·\s*)?(?P<seller>[^·]+?)\s·\s*(?P<source>[^·]+?)\s·\s*"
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
    "ohouse.com", "kurly.com", "marketkurly.com", "oliveyoung.co.kr",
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
    "티몬": "tmon", "위메프": "wemakeprice", "인터파크": "interpark",
    "탑텐": "topten", "탑텐키즈": "topten", "폴햄": "polham", "폴햄키즈": "polham",
    "뉴발란스": "newbalance", "아디다스": "adidas", "나이키": "nike", "MLB": "mlb",
    "알리익스프레스": "aliexpress", "아마존": "amazon", "아이허브": "iherb",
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


def clean_title(title: str) -> str:
    """커뮤니티 제목에서 이모지·과한 수식어를 걷어낸다."""
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u2B00-\u2BFF]", "", title)
    t = re.sub(r"\s{2,}", " ", t).strip(" -·|")
    return t[:90] or title[:90]


def categorize(title: str, seller: str = "", source: str = "") -> str:
    body = f"{title} {seller}"
    for key, words in CAT_RULES:
        if any(w in body for w in words):
            return key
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


def normalize_links(cands: list[str]) -> list[str]:
    out, seen = [], set()
    for c in cands:
        c = _html.unescape(c.strip()).strip('.,;)\'"')
        if not c.startswith("http"):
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
    ap.add_argument("--stats", action="store_true", help="링크 해석 통계를 출력한다")
    args = ap.parse_args()

    now = datetime.now(KST)
    cutoff = (now - timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M")

    # 기존 데이터 (손본 제목·카테고리·hot 플래그, 이미 확인한 링크 재사용)
    existing = {}
    if args.out.exists():
        try:
            old = json.loads(args.out.read_text(encoding="utf-8"))
            existing = {d["id"]: d for d in old.get("deals", [])}
        except (json.JSONDecodeError, KeyError):
            print("! 기존 deals.json 을 읽지 못해 새로 만든다", file=sys.stderr)

    # 1~2) 목록 수집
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
            found.setdefault(r["id"], r)
        time.sleep(args.sleep)

    if not found:
        print("수집된 딜이 없다. 사이트 구조가 바뀌었는지 확인할 것.", file=sys.stderr)
        return 1

    # 3) 원문 링크 + 구매 링크 + 정리
    deals = []
    stats = {"mall": 0, "info": 0, "reused": 0}
    budget = args.link_budget
    for did, r in sorted(found.items(), key=lambda kv: kv[1]["posted_at"], reverse=True)[: args.max]:
        prev = existing.get(did, {})
        price, label = parse_price(r["price_text"])
        t_price, t_list = title_prices(r["title"])
        if t_price and (price is None or t_price < price):  # 제목에 '정가→판매가'가 있으면 그쪽이 실제 판매가
            price, label = t_price, None
        list_price = prev.get("list_price") or t_list

        origin = prev.get("origin") or resolve_source_url(did)
        if not prev.get("origin") and origin:
            time.sleep(args.sleep)

        # 이미 확인한 링크는 그대로 쓴다(상품 링크만 재사용, info 는 다시 시도하지 않음)
        url, url_kind = prev.get("url"), prev.get("url_kind")
        if url and url_kind == "mall":
            stats["reused"] += 1
        elif url and url_kind == "info" and prev.get("origin") == origin:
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

        if url_kind == "mall":
            stats["mall"] += 1
        else:
            url, url_kind = f"{BASE}/deal/{did}", "info"
            stats["info"] += 1

        deal = {
            "id": did,
            "title": prev.get("title") or clean_title(r["title"]),
            "raw": prev.get("raw") or (r["title"] if r["title"] != clean_title(r["title"]) else None),
            "price": price,
            "price_label": label,
            "list_price": list_price,
            "unit": prev.get("unit"),
            "seller": r["seller"],
            "shipping": r["shipping"],
            "source": r["source"],
            "cat": prev.get("cat") or categorize(r["title"], r["seller"]),
            "kind": prev.get("kind"),
            "note": prev.get("note"),
            "posted_at": r["posted_at"],
            "hot": prev.get("hot", False),
            "url": url,
            "url_kind": url_kind,
            "origin": origin,
            "via": f"{BASE}/deal/{did}",
        }
        deals.append(deal)

    if not deals:
        print("원문 링크를 하나도 확인하지 못했다.", file=sys.stderr)
        return 1

    # url 무결성 점검: https 이고 cafe.naver.com 이 아닐 것
    bad = [d["id"] for d in deals
           if not (d["url"] or "").startswith("https://") or "cafe.naver.com" in (d["url"] or "")]
    if bad:
        print(f"! 잘못된 url {len(bad)}건: {bad[:5]}", file=sys.stderr)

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
    if args.stats:
        print(f"링크: 상품 {stats['mall']}건 · 정보페이지 {stats['info']}건 · 재사용 {stats['reused']}건")
    if args.dry_run:
        for d in deals:
            print(f"  {d['id']} [{d['url_kind']}] {d['seller']} {d['cat']} {d['title'][:30]} → {d['url']}")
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

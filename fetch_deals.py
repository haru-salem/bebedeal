#!/usr/bin/env python3
"""베베딜 · 육아 핫딜 수집 스크립트 (표준 라이브러리만 사용).

공개 핫딜 모음 페이지에서 0~36개월 육아용품 딜을 읽어 deals.json / deals.js 를 갱신한다.
GitHub Actions 같은 곳에서 하루 몇 번 돌리는 것을 전제로 만들었다.

  python3 fetch_deals.py                # 수집 후 deals.json, deals.js 갱신
  python3 fetch_deals.py --dry-run      # 파일을 쓰지 않고 결과만 출력
  python3 fetch_deals.py --days 2 --max 40
  python3 fetch_deals.py --out /tmp/deals.json --nojs

동작 순서
  1) 수집원(기본: hotdealmoeum.com)의 육아 카테고리 + 키워드 페이지를 읽는다.
  2) 목록에서 제목·가격·판매처·출처 커뮤니티·등록시각·딜 주소를 뽑는다.
  3) 각 딜 상세 페이지에서 원문(커뮤니티 게시물) 링크를 확인한다.
  4) 기존 deals.json 과 id 기준으로 합친다. 이미 손본 항목(제목/카테고리/hot)은 유지.
  5) deals.json 을 쓰고, file:// 에서도 열리도록 같은 내용을 deals.js 로도 내보낸다.

주의
  - 가격은 수집 시점 값이다. '가격 확인 필요'/'할인 행사' 처럼 숫자가 없는 딜은
    price 를 null 로 두고 price_label 에 원문 표기를 그대로 담는다(값을 지어내지 않는다).
  - 사이트 구조가 바뀌면 LIST_BLOCK / META_RE 정규식을 손봐야 한다.
"""

from __future__ import annotations

import argparse
import html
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
    "/k/부츠",
    "/k/패딩",
]  # 없는 키워드 페이지는 404 로 넘어간다.
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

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


def fetch(url: str, timeout: int = 25) -> str:
    if not url.isascii():  # 한글 경로(/k/기저귀)는 퍼센트 인코딩해서 보낸다
        url = urllib.parse.quote(url, safe=":/?&=%#")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko"})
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
    args = ap.parse_args()

    now = datetime.now(KST)
    cutoff = (now - timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M")

    # 기존 데이터 (손본 제목·카테고리·hot 플래그 유지용)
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

    # 3) 원문 링크 + 정리
    deals = []
    for did, r in sorted(found.items(), key=lambda kv: kv[1]["posted_at"], reverse=True)[: args.max]:
        prev = existing.get(did, {})
        price, label = parse_price(r["price_text"])
        t_price, t_list = title_prices(r["title"])
        if t_price and (price is None or t_price < price):  # 제목에 '정가→판매가'가 있으면 그쪽이 실제 판매가
            price, label = t_price, None
        list_price = prev.get("list_price") or t_list
        url = prev.get("url") or resolve_source_url(did)
        if not url:
            print(f"  - {did} 원문 링크 없음 → 건너뜀")
            continue
        if not prev.get("url"):
            time.sleep(args.sleep)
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
            "via": f"{BASE}/deal/{did}",
        }
        deals.append(deal)

    if not deals:
        print("원문 링크를 하나도 확인하지 못했다.", file=sys.stderr)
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
    if args.dry_run:
        print(json.dumps(doc, ensure_ascii=False, indent=2)[:1500])
        return 0

    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.nojs:
        js = args.out.with_suffix(".js")
        js.write_text(
            "// 자동 생성: deals.json → window.DEAL_DATA (file:// 에서도 열리도록)\n"
            "window.DEAL_DATA = " + json.dumps(doc, ensure_ascii=False, indent=2) + ";\n",
            encoding="utf-8",
        )
    print(f"저장: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

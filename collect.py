"""매일 한 번 네이버 쇼핑 검색 API로 지포스 그래픽카드 가격을 모아 평균을 낸다.

모델마다: 그래픽카드 카테고리 상품 중 모델명이 정확히 맞는 것만 남기고,
터무니없이 싸거나 비싼 것(부품·묶음상품)을 뺀 뒤, 가장 싼 10개의 평균과 최저가를 저장한다.
새 제품이 3개 미만이면 중고 상품까지 포함해 다시 찾는다.

환경 변수: NAVER_CLIENT_ID, NAVER_CLIENT_SECRET
결과: site/data/latest.json, site/data/history.json
"""
import html
import json
import os
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "site", "data")
TAKE = 10          # 평균에 쓰는 상품 수
MIN_NEW = 3        # 이보다 적으면 중고 포함으로 다시 검색
SLEEP = 0.12
KST = timezone(timedelta(hours=9))

EXCLUDE = re.compile(
    r"노트북|랩탑|게이밍\s*PC|조립\s*PC|조립컴|완본체|본체|데스크탑|데스크톱|미니\s*PC|"
    r"쿨러|방열판|서멀|써멀|백플레이트|브라켓|지지대|케이블|라이저|워터\s*블럭|"
    r"기판\s*제거|부품용|고장|불량|박스만|빈\s*박스|키캡|슈라우드|매입|삽니다|구매합니다|렌탈|대여",
    re.I,
)


def model_regex(name):
    parts = name.upper().split()
    fam, num = parts[0], parts[1]
    ti, sup = "TI" in parts, "SUPER" in parts
    pat = rf"(?<![A-Z0-9]){fam}\s*-?\s*{num}"
    if ti:
        pat += r"\s*TI"
    if sup:
        pat += r"\s*SUPER"
    # 기본 모델이 Ti/SUPER/다른 숫자로 이어지면 다른 모델이다
    pat += r"(?!\d|\s*(TI|SUPER|S\b))"
    return re.compile(pat)


def clean(title):
    return html.unescape(re.sub(r"<[^>]+>", "", title)).strip()


def matches(model, item):
    title = clean(item.get("title", ""))
    up = title.upper()
    cats = " ".join(item.get(f"category{i}", "") for i in range(1, 5))
    if "그래픽카드" not in cats:
        return False
    if EXCLUDE.search(title):
        return False
    if not model_regex(model["name"]).search(up):
        return False
    mem = model.get("mem")
    if mem and not re.search(rf"(?<!\d){mem}\s*G", up):
        return False
    return True


def summarize(model, items):
    """맞는 상품만 골라 이상치를 빼고, 가장 싼 TAKE개로 통계를 낸다."""
    rows, seen = [], set()
    for it in items:
        if not matches(model, it):
            continue
        try:
            price = int(it.get("lprice") or 0)
        except ValueError:
            continue
        key = it.get("productId") or it.get("link")
        if price <= 0 or key in seen:
            continue
        seen.add(key)
        used = str(it.get("productType", "")) in {"4", "5", "6"}
        rows.append({"title": clean(it["title"]), "price": price, "mall": it.get("mallName", ""),
                     "link": it.get("link", ""), "used": used})
    if not rows:
        return None
    med = statistics.median(r["price"] for r in rows)
    rows = [r for r in rows if 0.5 * med <= r["price"] <= 3 * med]
    rows.sort(key=lambda r: r["price"])
    top = rows[:TAKE]
    return {
        "avg": round(sum(r["price"] for r in top) / len(top)),
        "min": top[0]["price"],
        "n": len(top),
        "found": len(rows),
        "used": any(r["used"] for r in top),
        "cheapest": [{k: r[k] for k in ("title", "price", "mall", "link")} for r in top[:3]],
    }


def naver(query, include_used):
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if not cid or not sec:
        sys.exit("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 환경 변수가 없습니다.")
    q = {"query": query, "display": 100, "sort": "sim"}
    if not include_used:
        q["exclude"] = "used:rental:cbshop"
    req = urllib.request.Request(
        "https://openapi.naver.com/v1/search/shop.json?" + urllib.parse.urlencode(q),
        headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get("items", [])
        except Exception as e:  # 일시 오류는 잠깐 쉬고 다시
            if attempt == 2:
                raise
            print(f"  재시도 ({e})", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    return []


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def collect(fetch=naver, now=None):
    now = now or datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    with open(os.path.join(ROOT, "models.json"), encoding="utf-8") as f:
        models = json.load(f)
    prev = {m["name"]: m for m in load(os.path.join(DATA, "latest.json"), {}).get("models", [])}

    out, failed = [], 0
    for m in models:
        q = f"{m['name']} 그래픽카드"
        try:
            s = summarize(m, fetch(q, False))
            if not s or s["n"] < MIN_NEW:
                s2 = summarize(m, fetch(q, True))
                if s2 and (not s or s2["n"] > s["n"]):
                    s = s2
            time.sleep(SLEEP)
        except Exception as e:
            print(f"{m['name']}: 실패 {e}", file=sys.stderr)
            s, failed = None, failed + 1
        row = dict(m)
        if s:
            row.update(s, date=today, stale=False)
        elif m["name"] in prev and prev[m["name"]].get("avg"):
            p = prev[m["name"]]  # 이번에 못 구하면 지난 값을 '지난 자료'로 표시
            row.update({k: p[k] for k in ("avg", "min", "n", "found", "used", "cheapest", "date") if k in p}, stale=True)
        else:
            row.update(avg=None, stale=True)
        print(f"{m['name']:<18} {row.get('avg') or '-':>12} n={row.get('n', 0)}{' (중고 포함)' if row.get('used') else ''}{' (지난 자료)' if row['stale'] else ''}")
        out.append(row)

    if failed == len(models):
        sys.exit("모든 모델 수집에 실패했습니다. 이전 데이터를 유지합니다.")

    save(os.path.join(DATA, "latest.json"), {"updated": now.strftime("%Y-%m-%d %H:%M KST"), "source": "네이버 쇼핑 검색 API", "take": TAKE, "models": out})

    hist = load(os.path.join(DATA, "history.json"), {"dates": [], "avg": {}, "min": {}})
    if today in hist["dates"]:  # 같은 날 다시 돌리면 그날 값을 바꾼다
        idx = hist["dates"].index(today)
    else:
        hist["dates"].append(today)
        idx = len(hist["dates"]) - 1
    for r in out:
        for key in ("avg", "min"):
            col = hist[key].setdefault(r["name"], [])
            col += [None] * (len(hist["dates"]) - len(col))
            col[idx] = None if r["stale"] else r.get(key)
    save(os.path.join(DATA, "history.json"), hist)


if __name__ == "__main__":
    collect()

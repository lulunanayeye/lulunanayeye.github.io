#!/usr/bin/env python3
"""무료응모 이벤트 데이터 병합 빌드 스크립트.

입력
  downloads/hotdealhunter-deals-<YYYY-MM-DD>.json  (핫딜헌터 배포 데이터)
  downloads/wani-jini/events.json                  (와니와지니 목록 파싱 결과)

출력
  event-site/events.json   (병합·정리된 이벤트 데이터)
  event-site/index.html    (index.template.html 에 데이터를 심어 생성)

사용법
  python3 event-site/build_events.py [기준일 YYYY-MM-DD]
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "event-site"
BASE_DATE = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2026, 12, 1)

MANWON = 10_000


# --------------------------------------------------------------------------- #
# 공통 유틸
# --------------------------------------------------------------------------- #
def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def url_key(url: str) -> str | None:
    """같은 이벤트를 가리키는 URL 끼리 같은 키가 되도록 정규화."""
    if not url:
        return None
    u = url.strip()
    m = re.search(r"instagram\.com/(?:[^/]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)", u)
    if m:
        return "ig:" + m.group(1)
    m = re.search(r"(?:forms\.gle|docs\.google\.com/forms/d/e?)/([A-Za-z0-9_-]+)", u)
    if m:
        return "form:" + m.group(1)
    m = re.search(r"form\.naver\.com/([A-Za-z0-9_%-]+)", u)
    if m:
        return "nform:" + m.group(1)
    p = urlparse(u)
    host = p.netloc.lower().replace("www.", "")
    path = p.path.rstrip("/")
    # 같은 도메인이라도 쿼리(설문 ID 등)가 다르면 다른 이벤트이므로 쿼리를 유지한다.
    # 추적용 파라미터만 걸러낸다.
    drop = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "gclid"}
    pairs = [
        kv for kv in p.query.split("&")
        if kv and kv.split("=", 1)[0].lower() not in drop
    ]
    query = "&".join(sorted(pairs))
    return f"{host}{path}" + (("?" + query) if query else "")


def org_key(org: str) -> str:
    s = re.sub(r"\(주\)|㈜|주식회사|\(사\)|\(재\)|재단법인|사단법인", "", org or "")
    return re.sub(r"[\s\W_]+", "", s).lower()


# --------------------------------------------------------------------------- #
# 분류 규칙
# --------------------------------------------------------------------------- #
HIGH_VALUE = [
    # IT·가전
    "맥북", "노트북", "엘지 그램", "lg 그램", "그램 노트북", "갤럭시북", "아이패드", "태블릿", "갤럭시 탭", "아이폰",
    "갤럭시 s", "갤럭시 z", "갤럭시s", "갤럭시z", "에어팟", "버즈", "이어폰", "헤드폰",
    "헤드셋", "스피커", "모니터", "tv", "oled", "냉장고", "세탁기", "건조기", "청소기",
    "공기청정기", "전자레인지", "에어프라이어", "커피머신", "비데", "안마의자", "마사지기",
    "드론", "카메라", "닌텐도", "플레이스테이션", "ps5", "스마트워치", "애플워치",
    "갤럭시워치", "프로젝터", "빔프로젝터", "키보드", "프린터", "가습기", "제습기",
    "인덕션", "식기세척기", "스타일러", "그래픽카드", "rtx", "게이밍", "로봇청소기",
    "선풍기", "전기포트", "오븐", "워치", "무선청소기", "전동칫솔", "충전기", "보조배터리",
    # 여행·숙박·항공
    "숙박권", "호텔", "리조트", "펜션", "항공권", "왕복 항공", "크루즈", "여행 상품",
    "골프", "리조트", "객실", "스테이",
    # 고가 상품·상품권
    "금 1돈", "골드", "다이슨", "샤넬", "루이비통", "명품", "가죽", "자전거",
    "전동킥보드", "캠핑", "텐트", "등산", "낚시", "골프채", "드럼", "피아노",
]
GIFT = [
    "커피", "아메리카노", "라떼", "기프티콘", "기프트콘", "배스킨라빈스", "베라",
    "던킨", "크리스피", "도넛", "치킨", "피자", "햄버거", "버거", "아이스크림",
    "편의점", "cu", "gs25", "세븐일레븐", "스타벅스", "투썸", "메가커피", "컴포즈",
    "이디야", "파리바게뜨", "뚜레쥬르", "샌드위치", "샐러드", "영화", "팝콘", "라면",
    "과자", "음료", "주유권", "떡볶이", "핫도그", "요거트", "빙수", "케이크", "초콜릿",
    "올리브영", "네이버페이", "카카오페이", "토스", "문화상품권", "모바일상품권",
    "상품권", "교환권", "이용권", "쿠폰", "포인트",
    # 브랜드·외식
    "배민", "배달", "요기요", "쿠팡", "11번가", "다이소", "신세계", "롯데", "현대",
    "이마트", "홈플러스", "공차", "할리스", "폴바셋", "빽다방", "매머드", "더벤티",
    "교촌", "bhc", "굽네", "푸라닭", "도미노", "맥도날드", "롯데리아", "버거킹",
    "황금올리브", "허니콤보", "처갓집", "네네치킨",
    "써브웨이", "서브웨이", "노브랜드", "컬리", "성심당", "베이커리", "디저트", "쿠키",
    "핫초코", "자몽", "돈까스", "샐러디", "본죽", "김밥", "우동", "만두", "빵", "우유",
    "콜라", "사이다", "생수", "스낵", "젤리", "마카롱", "와플", "샌드",
]

# 경품 추정 단가표 (원). 문구에 이 키워드가 있으면 이 값을 후보로 삼고, 가장 큰 값을 쓴다.
PRICE_TABLE: list[tuple[tuple[str, ...], int]] = [
    (("안마의자",), 2_500_000),
    (("김치냉장고", "냉장고"), 2_000_000),
    (("그래픽카드", "rtx"), 2_000_000),
    (("맥북",), 2_000_000),
    (("oled", "tv"), 1_600_000),
    (("세탁기", "건조기", "스타일러"), 1_500_000),
    (("아이폰",), 1_500_000),
    (("리코", "카메라"), 1_300_000),
    (("노트북", "그램 노트북"), 1_300_000),
    (("크루즈",), 1_000_000),
    (("아이패드",), 1_000_000),
    (("갤럭시 탭", "태블릿"), 900_000),
    (("에어팟 맥스",), 900_000),
    (("식기세척기",), 900_000),
    (("항공권", "왕복 항공"), 800_000),
    (("플레이스테이션", "ps5"), 800_000),
    (("드론",), 800_000),
    (("로봇청소기",), 800_000),
    (("갤럭시 s", "갤럭시 z", "갤럭시s", "갤럭시z", "갤럭시 버즈"), 800_000),
    (("커피머신",), 700_000),
    (("다이슨",), 600_000),
    (("청소기",), 600_000),
    (("프로젝터",), 600_000),
    (("공기청정기",), 500_000),
    (("비데",), 500_000),
    (("자전거",), 500_000),
    (("전동킥보드",), 500_000),
    (("금 1돈", "골드"), 500_000),
    (("명품", "샤넬", "루이비통", "가죽"), 500_000),
    (("스마트워치", "애플워치", "갤럭시워치", "워치"), 400_000),
    (("모니터",), 400_000),
    (("인덕션",), 400_000),
    (("닌텐도",), 400_000),
    (("마샬", "스피커"), 350_000),
    (("숙박권", "호텔", "리조트", "객실", "스테이", "펜션"), 300_000),
    (("마사지기",), 300_000),
    (("골프",), 300_000),
    (("제습기",), 300_000),
    (("에어팟",), 250_000),
    (("버즈",), 200_000),
    (("캠핑", "텐트"), 200_000),
    (("오븐",), 200_000),
    (("프린터",), 200_000),
    (("이어폰", "헤드폰", "헤드셋"), 150_000),
    (("가습기",), 150_000),
    (("전자레인지",), 150_000),
    (("키보드",), 150_000),
    (("에어프라이어",), 120_000),
    (("전동칫솔",), 100_000),
    (("선풍기",), 80_000),
    (("전기포트",), 60_000),
    (("화장품", "세럼", "쿠션", "립틴트", "스킨"), 60_000),
    (("초대권", "관람권", "티켓"), 50_000),
    (("한우", "한돈", "농수산물", "상주쌀", "쌀"), 50_000),
    (("보조배터리",), 40_000),
    (("상품권",), 30_000),  # 금액이 따로 적혀 있으면 그 금액이 우선
    (("도서", "책"), 30_000),
    (("주유권",), 30_000),
    (("피자",), 25_000),
    (("치킨", "황금올리브", "허니콤보"), 20_000),
    (("영화",), 15_000),
    (("이용권", "쿠폰", "굿즈", "달력", "캘린더", "피규어"), 12_000),
    (("네이버페이", "카카오페이", "토스", "포인트"), 10_000),
    (("햄버거", "버거", "샌드위치", "샐러드", "세트"), 9_000),
    (("배스킨", "아이스크림", "빙수"), 8_000),
    (("도넛", "베이커리", "빵", "쿠키", "디저트", "케이크"), 6_000),
    (("편의점", "gs25", "cu", "세븐일레븐"), 5_000),
    (("커피", "아메리카노", "라떼", "핫초코", "자몽"), 4_500),
]
DEFAULT_VALUE = 20_000

AMOUNT_RE = re.compile(r"(\d[\d,]*)\s*(만\s*원|천\s*원|원)")


def max_amount(text: str) -> int:
    """경품 텍스트에서 가장 큰 금액(원)을 뽑아낸다."""
    best = 0
    for num, unit in AMOUNT_RE.findall(text or ""):
        n = int(num.replace(",", ""))
        if "만" in unit:
            n *= 10_000
        elif "천" in unit:
            n *= 1_000
        best = max(best, n)
    return best


# 금액을 담는 그릇일 뿐인 키워드: 적힌 금액이 있으면 그 금액을 그대로 쓴다.
GENERIC_KEYS = {"상품권", "이용권", "쿠폰", "네이버페이", "카카오페이", "토스", "포인트", "달력", "캘린더", "굿즈", "피규어", "도서", "책"}


def estimate_value(reward: str, detail: str = "") -> int:
    """경품의 대표 가치(원)를 추정한다. 적힌 금액 > 제품 단가 > 기본값 순."""
    text = f"{reward} {detail}".lower()
    explicit = max_amount(text)
    specific = 0
    generic = 0
    for keys, value in PRICE_TABLE:
        if not any(k in text for k in keys):
            continue
        if all(k in GENERIC_KEYS for k in keys):
            generic = max(generic, value)
        else:
            specific = max(specific, value)
    if explicit:
        return max(explicit, specific)
    return specific or generic or DEFAULT_VALUE


def value_label(v: int) -> str:
    if v >= 100_000 and v % 10_000 == 0:
        return f"약 {v // 10_000}만원"
    if v >= 10_000 and v % 1_000 == 0:
        rest = (v % 10_000) // 1_000
        return f"약 {v // 10_000}만원" if rest == 0 else f"약 {v // 10_000}만 {rest}천원"
    return f"약 {v:,}원"


def classify(reward: str, detail: str = "", org: str = "", value: int = 0) -> str:
    text = f"{reward} {detail}".lower()
    if value >= 100_000 or any(k in text for k in HIGH_VALUE):
        return "고액·가전·IT"
    if any(k in text for k in GIFT) or value >= 3_000:
        return "기프티콘·커피"
    return "기타"


TYPE_LABEL = {
    "설문·웹폼": "설문·웹폼",
    "인스타": "인스타",
    "유튜브": "유튜브",
    "기타": "기타",
}


def guess_type(url: str, how: str, entry: str = "") -> str:
    if entry in ("instagram", "instagram_story", "instagram_feed"):
        return "인스타"
    if entry == "youtube":
        return "유튜브"
    host = (urlparse(url).netloc or "").lower()
    if "instagram.com" in host:
        return "인스타"
    if "youtube.com" in host or "youtu.be" in host:
        return "유튜브"
    if entry in ("direct", "signup"):
        return "설문·웹폼"
    h = how or ""
    if "인스타" in h:
        return "인스타"
    if "유튜브" in h:
        return "유튜브"
    if any(k in h for k in ("폼", "설문", "퀴즈", "신청", "응모", "제출", "가입", "로그인")):
        return "설문·웹폼"
    return "기타"


# --------------------------------------------------------------------------- #
# 날짜 처리
# --------------------------------------------------------------------------- #
DATE_WORDS = re.compile(r"(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})")
DATE_KR = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일")
DATE_DOT = re.compile(r"(?<![\d.])(\d{1,2})\s*[.]\s*(\d{1,2})(?![\d.])")


def infer_year(month: int) -> int:
    """연도가 없을 때: 11~12월은 올해, 1~10월은 다음 해로 본다."""
    return BASE_DATE.year if month >= 11 else BASE_DATE.year + 1


def parse_date(expr: str) -> dt.date | None:
    m = DATE_WORDS.search(expr)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = DATE_KR.search(expr)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        try:
            return dt.date(infer_year(month), month, day)
        except ValueError:
            return None
    m = DATE_DOT.search(expr)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        try:
            return dt.date(infer_year(month), month, day)
        except ValueError:
            return None
    return None


def wani_deadline(period_line: str) -> tuple[dt.date | None, str]:
    """'🗓 기간 ~ 12월 4일 마감 · 발표 12.6' 형태에서 마감일을 뽑는다."""
    raw = re.sub(r"^🗓\s*기간\s*", "", period_line).strip()
    label = norm_space(raw.split("·")[0]) or raw
    if "~" in raw:
        tail = raw.rsplit("~", 1)[1]
        tail = tail.split("·")[0]
        d = parse_date(tail)
        if d:
            return d, label
    return None, label


def dday_label(deadline: dt.date | None) -> tuple[int | None, str]:
    if deadline is None:
        return None, "상시"
    n = (deadline - BASE_DATE).days
    return n, f"D-{n}" if n >= 0 else f"D+{-n}"


def clean(text: str, limit: int = 0) -> str:
    t = norm_space(text)
    if limit and len(t) > limit:
        t = t[: limit - 1].rstrip() + "…"
    return t


# --------------------------------------------------------------------------- #
# 소스 로더
# --------------------------------------------------------------------------- #
def load_hotdeal() -> list[dict]:
    path = ROOT / "downloads" / f"hotdealhunter-deals-{BASE_DATE.isoformat()}.json"
    if not path.exists():
        candidates = sorted((ROOT / "downloads").glob("hotdealhunter-deals-20*.json"))
        candidates = [c for c in candidates if "live" not in c.name]
        if not candidates:
            raise SystemExit("핫딜헌터 데이터 파일을 찾을 수 없습니다.")
        path = candidates[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    print(f"· 핫딜헌터: {path.name} / {len(data['deals'])}건")

    out = []
    for d in data["deals"]:
        deadline = None
        if d.get("ends_at"):
            end = dt.datetime.fromisoformat(d["ends_at"])
            # 00:00 마감은 '전날 24시'이므로 하루 앞당긴다.
            deadline = end.date() - dt.timedelta(days=1) if end.time() == dt.time(0, 0) else end.date()
        steps = [norm_space(s) for s in d.get("steps") or [] if norm_space(s)]
        core = [s for s in steps if not any(f in s for f in FILLER) and not NAV.search(s)]
        how = " → ".join(core or steps)
        benefit = norm_space(d.get("benefit") or "")
        detail = norm_space(d.get("reward_detail") or "")
        value = estimate_value(benefit, detail)
        eligibility = norm_space(d.get("eligibility") or "")
        org = norm_space(d.get("organizer") or "기관")
        out.append(
            {
                "src": "hotdeal",
                "id": d.get("id"),
                "org": org,
                "title": "",  # 와니와지니 병합 또는 아래에서 생성
                "reward": benefit,
                "reward_detail": detail,
                "eligibility": eligibility,
                "deadline": deadline,
                "deadline_label": norm_space(d.get("deadline_label") or ""),
                "type": guess_type(d.get("official_url") or "", how, d.get("entry") or ""),
                "category": classify(benefit, detail, org, value),
                "reward_value": value,
                "how": clean(how, 90),
                "url": d.get("official_url") or "",
                "announcement": norm_space(d.get("announcement") or ""),
                "verified_at": (d.get("verified_at") or "")[:10],
                "order": d.get("display_order") or 9999,
                "source": "핫딜헌터",
                "steps": steps,
            }
        )
    return out


STATUS_RE = re.compile(r"^(D-\d+|오늘|내일|마감|진행 중|상시|선착순)")


def load_wani() -> list[dict]:
    path = ROOT / "downloads" / "wani-jini" / "events.json"
    if not path.exists():
        print("· 와니와지니: 파싱 파일 없음 — 건너뜀")
        return []
    items = json.loads(path.read_text(encoding="utf-8"))
    print(f"· 와니와지니: {path.name} / {len(items)}건")

    out = []
    for it in items:
        block = [norm_space(b) for b in it.get("block") or []]
        si = next((i for i, s in enumerate(block) if STATUS_RE.match(s)), None)
        if si is None or si < 2:
            continue
        org = block[si - 2]
        title = block[si - 1]
        status = block[si]
        reward_line = next((s for s in block[si:] if s.startswith("🎁")), "")
        period_line = next((s for s in block[si:] if s.startswith("🗓")), "")
        how_line = next((s for s in block[si:] if s.startswith("✅")), "")

        reward = re.sub(r"^🎁\s*(경품)?\s*", "", reward_line).strip()
        how = re.sub(r"^✅\s*참여\s*", "", how_line).strip()
        deadline, label = wani_deadline(period_line)
        url = it.get("link") or ""
        out.append(
            {
                "src": "wani",
                "id": None,
                "org": org,
                "title": title,
                "reward": reward,
                "reward_detail": "",
                "eligibility": block[0] if len(block) > 7 else "",
                "deadline": deadline,
                "deadline_label": label,
                "type": guess_type(url, how),
                "category": classify(reward, "", org, estimate_value(reward, "")),
                "reward_value": estimate_value(reward, ""),
                "how": clean(how, 90),
                "url": url,
                "announcement": "",
                "verified_at": "",
                "order": 9999,
                "source": "와니와지니",
                "steps": [how] if how else [],
                "status": status,
            }
        )
    return out


# --------------------------------------------------------------------------- #
# 제목 생성 (핫딜헌터는 이벤트명이 없어 참여 내용으로 만든다)
# --------------------------------------------------------------------------- #
CONSTRAINT = ("만 14세", "만 19세", "1인 1회", "중복", "부담", "제한", "불가", "취소")
NAV = re.compile(r"(게시물 열기|페이지 열기|영상·글 열기|글 열기|열기$|접속$|접속하기$)")
FILLER = ("원문에 적힌", "원문 공지", "제한 없음", "누구나", "전 국민", "응모하기")
ACTION_WORDS = (
    "퀴즈", "설문", "조사", "댓글", "응원", "공유", "감상", "후기", "인증", "사전", "투표",
    "찾기", "맞히기", "작성", "참여", "이벤트", "캠페인", "미션", "소감", "추천", "계산기",
    "신청", "구독", "좋아요", "태그", "팔로우", "제출", "선택", "보기", "읽기", "풀기",
)


def step_title(steps: list[str]) -> str:
    """참여 단계에서 이벤트 성격을 가장 잘 드러내는 한 줄을 뽑는다."""
    for s in steps:
        if any(f in s for f in FILLER) or NAV.search(s):
            continue
        t = re.sub(r"^(프로필 링크[^ ]*|공지의|이벤트 페이지|해당 페이지|홈페이지)\s*(에서|의)?\s*", "", s)
        t = re.sub(r"^@[\w.]+\s*(이벤트 게시물)?\s*", "", t)
        t = re.sub(r"\s*(하기|참여하기|응모하기|제출하기|작성하기|남기기|쓰기|풀기|선택하기|신청하기|인증하기)$", "", t)
        t = re.sub(r"\s*\([^)]{0,40}\)\s*$", "", t)  # 꼬리 괄호 설명 제거
        t = t.strip(" ,.·→")
        if len(t) >= 5 and any(k in t for k in ACTION_WORDS):
            return clean(t, 44)
    for s in steps:
        if any(f in s for f in FILLER) or NAV.search(s):
            continue
        if len(s) >= 5:
            return clean(s, 44)
    return ""


def tidy_title(t: str) -> str:
    t = norm_space(t)
    t = re.sub(r"\s*(하기|참여하기|응모하기|제출하기|작성하기|남기기|쓰기|풀기|선택하기|신청하기|인증하기|축하하기|공유하기)$", "", t)
    t = re.sub(r"\s*\([^)]{0,40}\)\s*$", "", t)
    return t.strip(" ,.·→")


def make_title(item: dict) -> str:
    title = item["title"]
    generic = (not title) or re.search(r"(SNS 이벤트|채널 이벤트|이벤트)$", title) or "게시물" in title
    if not generic:
        return tidy_title(title)
    cand = step_title(item["steps"])
    if cand and (not title or len(title) < 14):
        return tidy_title(cand)
    if title:
        return tidy_title(title)
    elig = item["eligibility"].split("·")[0].strip()
    if (
        4 <= len(elig) <= 40
        and any(k in elig for k in ACTION_WORDS)
        and not any(k in elig for k in CONSTRAINT)
        and not any(f in elig for f in FILLER)
    ):
        return tidy_title(elig)
    return tidy_title(f"{item['reward']} 이벤트")


# --------------------------------------------------------------------------- #
# 병합
# --------------------------------------------------------------------------- #
def similar(a: str, b: str) -> bool:
    ta = {t for t in re.split(r"[\s·,\-/()]+", a) if len(t) >= 2}
    tb = {t for t in re.split(r"[\s·,\-/()]+", b) if len(t) >= 2}
    if not ta or not tb:
        return False
    inter = ta & tb
    return len(inter) >= 2 or (len(inter) >= 1 and len(inter) / min(len(ta), len(tb)) >= 0.6)


def title_tokens(s: str) -> set[str]:
    return {t for t in re.split(r"[\s·,\-—/()']+", s or "") if len(t) >= 2}


def merge() -> tuple[list[dict], dict]:
    hot = load_hotdeal()
    wani = load_wani()
    stats = {"hotdeal": len(hot), "wani": len(wani)}

    # URL 기준 인덱스
    by_key: dict[str, dict] = {}
    merged: list[dict] = []
    for item in hot:
        k = url_key(item["url"])
        if k and k in by_key:
            continue  # 같은 URL 중복
        if k:
            by_key[k] = item
        merged.append(item)

    added_from_wani = 0
    enriched = 0
    for w in wani:
        k = url_key(w["url"])
        target = by_key.get(k) if k else None
        if target is None:
            # 기관 + 경품이 비슷한 중복 찾기
            for m in merged:
                if org_key(m["org"]) == org_key(w["org"]) and similar(m["reward"], w["reward"]):
                    target = m
                    break
        if target:
            enriched += 1
            target["source"] = "핫딜헌터·와니와지니"
            # 같은 링크에 와니 항목이 여러 개 걸릴 때는 경품이 가장 비슷한 항목의 제목을 쓴다.
            score = len(title_tokens(w["reward"]) & title_tokens(target["reward"]))
            if not target["title"] or score > target.get("_title_score", -1):
                target["title"] = w["title"]
                target["_title_score"] = score
            if w["deadline"] and not target["deadline"]:
                target["deadline"] = w["deadline"]
                target["deadline_label"] = w["deadline_label"]
            if len(w["how"]) > len(target["how"]):
                target["how"] = w["how"]
            if len(w["steps"]) > len(target["steps"]):
                target["steps"] = w["steps"]
            # 와니가 더 정확한 유형(설문/인스타)을 알려주는 경우 보정
            if target["type"] == "기타" and w["type"] != "기타":
                target["type"] = w["type"]
        else:
            added_from_wani += 1
            if k:
                by_key[k] = w
            merged.append(w)

    stats["matched"] = enriched
    stats["wani_added"] = added_from_wani

    # 2차 중복 정리: 기관·경품·마감일이 모두 같고 제목이 겹치는 경우
    # (같은 행사를 안내 페이지/단축링크로 각각 받은 경우)
    groups: dict[tuple, list[dict]] = {}
    for m in merged:
        k = (org_key(m["org"]), norm_space(m["reward"]).lower()[:20], str(m["deadline"]))
        groups.setdefault(k, []).append(m)
    dropped = 0
    for key, group in groups.items():
        if len(group) < 2:
            continue
        tokens = [set(t for t in re.split(r"[\s·,\-—/()']+", g["title"] or g["how"]) if len(t) >= 3) for g in group]
        if not any(tokens[i] & tokens[j] for i in range(len(group)) for j in range(i + 1, len(group))):
            continue
        group.sort(key=lambda g: (len(g["how"]) + len(g["reward"]), 0 if g["url"].startswith("https://naver.me") else 1))
        keep = group[-1]
        for g in group[:-1]:
            merged.remove(g)
            dropped += 1
    stats["second_pass"] = dropped

    # 마감 지난 이벤트 제외 (기준일 이전 마감)
    alive = [m for m in merged if m["deadline"] is None or m["deadline"] >= BASE_DATE]
    stats["expired_removed"] = len(merged) - len(alive)

    # 필드 정리
    events = []
    seen_ids: set[str] = set()
    for m in alive:
        title = clean(make_title(m), 60)
        reward = clean(m["reward"], 80) or "경품"
        n, dd = dday_label(m["deadline"])
        base_id = m["id"] or re.sub(r"[^a-z0-9]+", "-", (m["org"] + "-" + title).lower())[:40]
        base_id = re.sub(r"[^A-Za-z0-9_-]+", "-", base_id).strip("-") or "event"
        eid = base_id
        i = 2
        while eid in seen_ids:
            eid = f"{base_id}-{i}"
            i += 1
        seen_ids.add(eid)
        events.append(
            {
                "id": eid,
                "org": m["org"],
                "title": title,
                "reward": reward,
                "reward_detail": clean(m["reward_detail"], 60),
                "deadline": m["deadline"].isoformat() if m["deadline"] else "상시",
                "deadline_label": m["deadline_label"] or ("상시 진행" if m["deadline"] is None else ""),
                "d_day": dd,
                "d_num": n,
                "type": m["type"],
                "category": m["category"],
                "how": clean(m["how"], 80),
                "url": m["url"],
                "source": m["source"],
                "announcement": clean(m["announcement"], 50),
                "verified_at": m["verified_at"],
                "reward_value": m["reward_value"],
                "reward_value_label": value_label(m["reward_value"]),
                "steps": m["steps"][:4],
                "high_value": m["reward_value"] >= 100_000,
                "amount": max_amount(m["reward"] + " " + m["reward_detail"]),
                "order": m["order"],
            }
        )

    # 정렬: 마감 임박 → 고액 우선 → 원본 순서
    events.sort(key=lambda e: (e["d_num"] is None, e["d_num"] if e["d_num"] is not None else 0, not e["high_value"], e["order"]))
    stats["total"] = len(events)
    return events, stats


def main() -> None:
    events, stats = merge()
    SITE.mkdir(exist_ok=True)
    payload = {
        "updated": BASE_DATE.isoformat(),
        "base_date": BASE_DATE.isoformat(),
        "count": len(events),
        "sources": ["핫딜헌터 (hotdealhunter-dist.vercel.app)", "와니와지니 (hi1639.tistory.com/133)"],
        "stats": stats,
        "events": events,
    }
    (SITE / "events.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    template = (SITE / "index.template.html").read_text(encoding="utf-8")
    data_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    html = template.replace("/*__EVENT_DATA__*/null", data_json)
    (SITE / "index.html").write_text(html, encoding="utf-8")

    print(
        f"· 결과: {len(events)}건 "
        f"(원본 {stats['hotdeal']}+{stats['wani']} → 중복통합 {stats['matched']}, "
        f"와니 신규 {stats['wani_added']}, 마감제외 {stats['expired_removed']})"
    )


if __name__ == "__main__":
    main()

# 무료응모 모아

구매 없이 참여하는 **무료 경품·이벤트를 모아 보여주는 정적 웹사이트**입니다.
GitHub Pages(`https://lulunanayeye.github.io/`)에서 그대로 서비스됩니다.

- `index.html` — 실제 서비스 페이지 (데이터가 안에 들어 있어 단독으로 열어도 동작)
- `events.json` — 병합·정리된 이벤트 원본 데이터
- `index.template.html` — 페이지 템플릿 (여기에 데이터가 삽입됩니다)
- `build_events.py` — 데이터 병합·생성 스크립트
- `preview.png` / `preview-mobile.png` — 화면 미리보기

## 화면 구성

- **목록형 리스트**: 한 줄에 D-day 배지 · 이벤트 제목 · 종료일만 표시
- **클릭하면 상세 펼침**: 기관, 경품(추정 가치), 참여 방법, 마감·발표일, `응모하러 가기`, `🤖 내 AI에게 응모 시키기 (복사)`
- **정렬 4가지**: 종료 임박순(기본) · 종료일 늦은순 · 고액경품순 · 소액경품순
- **필터/검색**: 전체 · 마감임박(D-3) · 고액 경품 · 설문·웹폼 · 인스타그램 · 유튜브, 실시간 키워드 검색
- **스레드 링크**: 헤더 오른쪽과 푸터에 `🧵 @start_coo` 버튼(`https://www.threads.com/@start_coo`, 새 탭)
- **광고 자리**: 상단 · 목록 중간 · 하단에 `<!-- AD_SLOT_TOP -->`, `<!-- AD_SLOT_MIDDLE -->`, `<!-- AD_SLOT_BOTTOM -->` 주석과 placeholder 영역 준비

## AI 프롬프트 복사

상세 영역의 버튼을 누르면 아래 문장이 클립보드에 복사됩니다.

```
이 이벤트 응모해 줘: [이벤트명] (마감: [종료일]) - [응모 링크]
```

## 데이터 갱신 방법

1. 핫딜헌터 배포 데이터를 `downloads/hotdealhunter-deals-YYYY-MM-DD.json` 으로 받습니다.
2. 와니와지니(https://hi1639.tistory.com/133) 목록을 파싱해 `downloads/wani-jini/events.json` 으로 저장합니다.
3. 아래 명령으로 병합 → `events.json` 과 `index.html` 이 새로 만들어집니다.

```bash
python3 build_events.py 2026-12-01   # 인자는 기준일(선택, 기본 2026-12-01)
```

## 정리 규칙

- 마감일이 기준일보다 이전인 이벤트는 제외합니다.
- 같은 참여 링크(인스타 게시물 · 폼 · 설문 ID 기준)는 하나로 합칩니다.
- 기관·경품·마감일이 같고 제목이 겹치는 경우도 하나로 합칩니다.
- 필드: `id, org, title, reward, deadline, d_day, type, category, how, url, source, steps, reward_value`

### 경품 추정 가치 (`reward_value`)

`build_events.py` 의 `PRICE_TABLE` 단가표로 계산합니다.

1. 경품 문구에 적힌 금액(예: "상품권 5만원", "네이버페이 1만원")이 있으면 그 금액
2. 제품명이 있으면 단가표 값(예: 맥북 200만원, 에어팟 25만원, 치킨 2만원, 커피 4,500원) 중 가장 큰 값
3. 둘 다 없으면 기본 2만원

단가표는 `PRICE_TABLE` 만 고치면 되고, `고액 경품` 탭은 10만원 이상을 기준으로 합니다.

## 배포

`main` 브랜치 루트가 그대로 서비스됩니다. 수정 후 커밋·푸시하면 1~2분 안에 반영됩니다.

```bash
git add -A && git commit -m "update events" && git push
```

## 출처

- 핫딜헌터 (https://hotdealhunter-dist.vercel.app)
- 와니와지니 (https://hi1639.tistory.com/133)

마감일·경품 내용은 원문 공지 기준으로 다시 확인해야 하며, 표시된 경품 가치는 사이트가 임의로 추정한 값입니다.

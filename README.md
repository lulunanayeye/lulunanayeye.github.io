# 무료응모 모아

구매 없이 참여하는 **무료 경품·이벤트를 모아 보여주는 정적 웹사이트**입니다.
GitHub Pages(`https://lulunanayeye.github.io/`)에 그대로 올라가는 구조입니다.

- `index.html` — 실제 서비스되는 페이지 (데이터가 안에 들어 있어 단독으로 열어도 동작)
- `events.json` — 병합·정리된 이벤트 원본 데이터 (다른 앱이나 스크립트에서 재사용 가능)
- `index.template.html` — 페이지 템플릿 (여기에 데이터가 삽입됩니다)
- `build_events.py` — 데이터 병합·생성 스크립트

## 데이터 갱신 방법

1. 핫딜헌터 배포 데이터를 `downloads/hotdealhunter-deals-YYYY-MM-DD.json` 으로 받습니다.
2. 와니와지니(https://hi1639.tistory.com/133) 목록을 파싱해 `downloads/wani-jini/events.json` 으로 저장합니다.
3. 아래 명령으로 병합 → `events.json` 과 `index.html` 이 새로 만들어집니다.

```bash
python3 build_events.py 2026-12-01   # 인자는 기준일(선택, 기본 2026-12-01)
```

## 정리 규칙

- 마감일이 기준일보다 이전인 이벤트는 제외합니다.
- 같은 참여 링크(인스타 게시물·폼·설문 ID 기준)는 하나로 합칩니다.
- 기관·경품·마감일이 같고 제목이 겹치는 경우도 하나로 합칩니다.
- 필드: `id, org, title, reward, deadline, d_day, type, category, how, url, source`
- 유형(`type`): 설문·웹폼 / 인스타 / 유튜브 / 기타
- 분류(`category`): 고액·가전·IT / 기프티콘·커피 / 기타

## 배포

GitHub Pages 는 `main` 브랜치 루트를 그대로 서비스합니다. 커밋 후 푸시하면 1~2분 안에 반영됩니다.

```bash
git add -A && git commit -m "update events" && git push
```

## 출처

- 핫딜헌터 (https://hotdealhunter-dist.vercel.app)
- 와니와지니 (https://hi1639.tistory.com/133)

마감일·경품 내용은 원문 공지 기준으로 다시 확인해야 하며, 이 사이트는 정보를 모아 보여주는 역할만 합니다.

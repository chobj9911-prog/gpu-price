# 그래픽카드 시세 트래커

GTX 1050부터 RTX 5090까지 지포스 그래픽카드 47종의 국내 시세를 매일 자동으로 모아 보여주는 사이트입니다.

- **수집**: 매일 한국 시간 오전 9시에 GitHub Actions가 `collect.py`를 실행합니다.
- **계산**: 네이버 쇼핑 검색 API로 모델마다 그래픽카드 상품을 최대 100개 가져옵니다. 모델명이 정확히 맞는 것만 남기고, 노트북·완본체·부품·매입 글과 중앙값의 절반 미만이거나 3배를 넘는 가격은 뺍니다. 남은 상품 중 가장 싼 10개의 평균이 평균가입니다. 새 제품이 3개 미만이면 중고 상품까지 포함합니다.
- **사이트**: `site/` 폴더가 GitHub Pages로 배포됩니다. 데이터는 `site/data/latest.json`(오늘 값)과 `site/data/history.json`(날짜별 기록)에 쌓입니다.

## 처음 한 번만 하는 설정

1. **네이버 API 키 발급**: https://developers.naver.com/apps/#/register 에서 애플리케이션을 등록합니다. 사용 API는 **검색**, 환경은 **WEB 설정**(주소는 `https://아이디.github.io` 같은 사이트 주소)으로 합니다. 발급되는 Client ID와 Client Secret을 메모해 둡니다. 하루 25,000회까지 무료이고, 이 사이트는 하루 약 50~100회를 씁니다.
2. **GitHub에 키 등록**: 저장소 → Settings → Secrets and variables → Actions → New repository secret에서 아래 두 개를 추가합니다.
   - `NAVER_CLIENT_ID`
   - `NAVER_CLIENT_SECRET`
3. **Pages 켜기**: Settings → Pages → Build and deployment → Source를 **GitHub Actions**로 바꿉니다.
4. **첫 실행**: Actions 탭 → "매일 가격 수집" → Run workflow. 2~3분 뒤 `https://아이디.github.io/저장소이름/` 에 시세가 나타납니다.

## 모델 추가·수정

`models.json`에 한 줄을 추가하면 다음 수집부터 반영됩니다. 같은 칩인데 메모리가 다른 제품(예: 5060 Ti 8GB/16GB)은 `"mem": 16`처럼 메모리 용량을 넣어 구분합니다.

## 내 컴퓨터에서 돌려보기

```powershell
$env:NAVER_CLIENT_ID = "발급받은 ID"
$env:NAVER_CLIENT_SECRET = "발급받은 Secret"
python collect.py
python -m http.server 8000 --directory site
```

그다음 브라우저에서 http://127.0.0.1:8000 을 엽니다. 테스트는 `python -m unittest test_collect`로 돌립니다.

## 알아둘 점

- 가격은 네이버 쇼핑에 올라온 판매가 기준이며, 실제 결제가(카드 할인·배송비)와 다를 수 있습니다.
- 공개 저장소에서 60일 동안 아무 활동이 없으면 GitHub가 예약 실행을 멈춥니다. 매일 자동 커밋이 쌓이므로 보통은 괜찮지만, 멈췄다는 메일이 오면 Actions 탭에서 다시 켜면 됩니다.
- 네이버 검색 API의 이용약관(출처 표시 등)을 지켜 주세요. 사이트 하단에 출처가 표시됩니다.

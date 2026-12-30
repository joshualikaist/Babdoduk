# 밥도둑 운영·개발 안내서

짧은 소개와 화면은 [README](../README.md)에 있습니다. 이 문서는 페이지·데이터·파이프라인·수집 에이전트·검증·배포의 자세한 안내입니다(예전 README 본문).

**KAIST 중심의 음식 플랫폼입니다.** 오늘 캠퍼스에서 먹을 수 있는 것(학식·무료 음식 일정)을 확인하고,
못 정했다면 메뉴를 고르고, 음식 이야기와 밥도둑의 활동을 읽는 사이트입니다.

공개 사이트: **https://www.babdodukms.com** (`main` 브랜치)

무료 일정 아래 **먹거리 소식**을 별도 `news.json`으로 표시합니다(2026-09-30부터 production). 식당 개점·영업 변경은 무료 음식 수에 포함하지 않습니다. [출처 검증과 운영](CAMPUS_FOOD_NEWS.md).

## 실험 사이트의 학교별 공개 정보

[학교 선택](https://babdoduk-lab.vercel.app/?school=choose)에서 서울권 6개교의 홈으로 이동한다. 선택한 학교는 이 브라우저에 저장하며 홈에서 바꿀 수 있다. 학교별 달력, 식당과 건물 찾기, 메뉴 뽑기, 정산을 제공한다. 약도의 위치는 학교 안내도 기준이다. 건물 모양과 도로는 설명용이며 길 찾기에는 원본 지도를 이용한다. 고려대 A 번호는 서비스 안에서만 쓰는 표식이다.

| 캠퍼스 | 주요 지점 | 학교 공개 정보 |
| --- | ---: | --- |
| [서울대 관악캠퍼스](https://babdoduk-lab.vercel.app/?school=snu) | 30 | [식당](https://snuco.snu.ac.kr/foodmenu/) · [공지·행사](https://www.snu.ac.kr/snunow/events) · [안내도](https://student.snu.ac.kr/wp-content/uploads/sites/361/2026/01/campusmap.pdf) |
| [연세대 신촌캠퍼스](https://babdoduk-lab.vercel.app/?school=yonsei) | 21 | [식당](https://www.yonsei.ac.kr/sc/366/subview.do) · [공지·행사](https://www.yonsei.ac.kr/sc/254/subview.do) · [안내도](https://admission.yonsei.ac.kr/seoul/upload/guide/20231230095301glgpca.pdf#page=62) |
| [고려대 서울캠퍼스 · 안암](https://babdoduk-lab.vercel.app/?school=korea) | 27 | [식당](https://www.korea.ac.kr/ko/508/subview.do) · [애기능](https://www.korea.ac.kr/ko/504/subview.do) · [공지·행사](https://www.korea.ac.kr/ko/566/subview.do) · [안내도](https://oku.korea.ac.kr/attach/201908/1566890408481_0.pdf#page=107) |
| [성균관대 인문사회과학캠퍼스](https://babdoduk-lab.vercel.app/?school=skku) | 15 | [식당](https://www.skku.edu/skku/campus/support/welfare_11.do) · [공지·행사](https://www.skku.edu/skku/campus/skk_comm/notice01.do) · [안내도](https://swb.skku.edu/_res/scc/etc/Map_seoul.pdf) |
| [서강대 신촌 · 대흥동](https://babdoduk-lab.vercel.app/?school=sogang) | 27 | [식당](https://www.sogang.ac.kr/ko/menu-life-info) · [공지·행사](https://www.sogang.ac.kr/ko/story/notification-general) · [안내도](https://admission3.sogang.ac.kr/upload/GUIDES/20231211100655A3C6GB.pdf#page=18) |
| [한양대 서울캠퍼스 · 행당동](https://babdoduk-lab.vercel.app/?school=hanyang) | 36 | [식당](https://fnb.hanyang.ac.kr/fnbmMdMenu) · [공지·행사](https://www.hanyang.ac.kr/notice_all) · [안내도](https://www.hanyang.ac.kr/documents/20122/223827120/map_seoul_kor.pdf/c488e526-760d-0827-ecac-36b746ae24bd?download=true&t=1772521578173) |

2026년 12월 30일 확인 기준으로 연세대는 신촌 학생회관 식당 세 곳의 위치와 학기·방학 운영시간, 식당 뽑기를 제공한다. 일별 메뉴는 [연세대 통합앱 안내 6쪽](https://www.yonsei.ac.kr/bbs/sc/58/1016219/download.do#page=6)을 참고한다. 다른 다섯 학교는 실험 도메인에서만 `/api/cnu-menu?school=학교코드&date=YYYY-MM-DD`로 한국 시간 이번 주의 해당 날짜를 조회한다. 서울대 생협의 가격이 표시된 메뉴, 고려대 학생회관·애기능 학생식당, 성균관대 인사캠 세 식당의 점심, 서강대 BW관 점심, 한양대 서울캠퍼스 네 식당의 공개 메뉴가 대상이다. 학교가 게시한 일부 메뉴만 선별하며 메뉴명은 원문을 유지한다.

학교 코드와 날짜만 받아 서버에 지정한 공식 공개 주소로 조회한다. 서강대는 학교 홈페이지의 주간 식단 조회에 고정 식당 번호와 월~금 날짜를 전송한다. 인증이나 쿠키 전달은 없다. 조회 실패 시 같은 날짜의 검토된 식단이 있을 때만 확인 시각과 함께 표시한다. 예비 자료는 `js/kaist-menu.js`의 `seoulWeek`에 있으며 주가 바뀌면 자동 제외한다. 연세대는 식단 조회를 호출하지 않는다. 학교 내부 포털·메일은 연동하지 않으며 공지 링크는 꽁밥 일정으로 집계하지 않는다.

실험 서버에서 성균관대 연결 지연이나 서강대 인증서 오류가 발생하면 공식 공개 주간표를 별도로 검토할 수 있다. 로그인 없이 공개된 식단 응답 본문만 저장소 밖에 저장한다. 요청 헤더, 쿠키, 브라우저 세션 기록은 사용하지 않는다. 아래 도구는 네트워크 접속이나 배포 없이 해당 학교의 예비 식단만 준비한다. 확인 시각은 원문 확인 당시 한국 시간으로 지정하고, 변경된 메뉴를 날짜별로 대조한 뒤 `python scripts/sync_site_chrome.py`와 실험 배포 검사를 실행한다.

```sh
node scripts/stage_seoul_meals.cjs skku "2026-12-30 18:15 KST" /tmp/eunhaenggol.html /tmp/geumjandi.html /tmp/beopgoeul.html
node scripts/stage_seoul_meals.cjs sogang "2026-12-30 18:15 KST" /tmp/public-menuList.json
```


[국립한밭대](https://babdoduk-lab.vercel.app/?school=hanbat)는 학교별 홈·달력·학식·메뉴 뽑기·정산을 사용한다. 지도는 학생회관 S2를 나타내는 설명용 모형이다. [학생식당](https://www.hanbat.ac.kr/kor/sub06_030302.do)의 백반은 [교직원식당 주간표](https://www.hanbat.ac.kr/prog/carteGuidance/kor/sub06_030301/C1/calendar.do)와 동일하다. 방학 중 2층 교직원식당은 운영하지 않으므로 학생식당 1층 중식으로 안내한다. 실험 사이트의 api/hanbat-menu.js는 한국 기준 이번 주의 선택일만 허용한다. 학교가 공개한 주간표에서 주 시작일과 중식 구분을 확인하고 메뉴 항목만 선별한다. 주말·미등록·휴무는 빈 목록으로 남기며 조회 실패 시 같은 날짜의 검토된 예비 자료만 쓴다. 2026년 12월 29일 확인한 단품 31종은 날짜별 백반과 별도로 표시한다. 단품과 가격은 공식 안내 변경 시 다시 확인한다. 행사 원문은 학교 공지로 연결하며 검증 전에는 일정 수에 포함하지 않는다.

[한남대](https://babdoduk-lab.vercel.app/?school=hannam)는 멘사크리스티 운영시간과 학기 중 단품 뽑기, 공식 공지를 제공한다. [오늘의 백반](https://www.hannam.ac.kr/kor/community/community_03_1.html)은 학교 포털 로그인 후 확인하며 공개 식단 API를 호출하지 않는다. 학교 선택과 언어는 브라우저에 저장한다.

충남대는 실험 도메인에서 홈·뽑기 진입 시 오늘, 학식 탭에서는 선택한 날짜에 [공식 식단](https://mobileadmin.cnu.ac.kr/food/index.jsp)을 확인한다. `api/cnu-menu.js`는 한국 시간 이번 주의 날짜 한 개만 허용하며 고정한 공식 서버에만 요청한다. 로그인, 쿠키 전달, 리디렉션을 사용하지 않는다. 날짜·표 구조·메뉴 항목을 확인해 식당과 메뉴만 돌려준다. 같은 날짜의 성공 응답은 Vercel CDN에서 1시간 캐시하고 최대 10분간 갱신 중 응답을 허용한다. 접속이 없을 때는 요청하지 않는다.

요청 실패 시 같은 주와 날짜의 검토된 메뉴가 있으면 확인 시각과 함께 사용하고 없으면 공식 식단 링크를 제공한다. `python scripts/stage_cnu_meals.py`는 로컬 식단 파일에서 날짜가 있는 식단만 선별해 기존 메뉴 스크립트의 예비 자료를 갱신한다. 원문과 대조하고 동기화 후 변경을 검토한다. 기한 없는 제1학생회관 이미지와 공지 후보는 제외한다. [HUSS 행사](https://huss.cnu.ac.kr/php/extracurriculum-2026.php)의 지난 제공 사례는 별도 안내이며 확정 일정으로 집계하지 않는다.

`python scripts/sync_site_chrome.py`는 HTML 동기화 후 인라인 스크립트 및 import map의 해시를 vercel.json에 반영한다. 인라인 이벤트 속성은 허용하지 않는다. 페이지와 정책을 함께 커밋한다. GitHub Actions의 버전 변경은 공식 저장소의 서명 검증된 커밋과 릴리스 태그를 대조한 후 전체 SHA로 고정한다.

## 학교 선택과 충남대 로컬 검토

작업 브랜치에서 처음 `/`를 열면 학교를 선택한다. 재방문 시 이 브라우저의 `babdoduk-school` 값을 사용한다.
학교 변경은 `/?school=choose`, 직접 진입은 `/?school=학교코드`다. 코드는 `kaist`, `cnu`, `hanbat`, `hannam`, `snu`, `yonsei`, `korea`, `skku`, `sogang`, `hanyang`이다.

학교별 페이지는 한 디렉터리의 같은 HTML을 쓴다. `js/site.js`의 `campusPages`에 등록한 경로에 학교 코드를 붙이고 학식·지난 일정 같은 탭은 해시로 유지한다. 예를 들어 `ggongbab.html?school=snu#menu`, `my.html?school=snu`, `tip.html?school=snu`로 이동한다. 홈, 꽁밥, 메뉴 뽑기, 소식, 매거진, 역사, 월드컵, 개인정보처리방침에서도 학교 선택을 유지한다.

KAIST 외 9개교에서는 내 일정, 식당 즐겨찾기, 저장한 지도 위치, 먹킷리스트가 학교별로 이 브라우저에만 남는다. 일정은 홈 달력과 꽁밥 탭에서 다시 열고, 마이 밥도둑에서 삭제하거나 ICS로 내려받는다. 한국 시간 기준 어제까지의 개인 일정은 `#past`에서 볼 수 있다. 개인 일정은 학교의 확정 행사와 따로 표시한다. 꽁밥 제보는 메일 앱에서 사용자가 직접 검토하고 발송하며 KAIST의 제보 DB, 계정 동기화, 푸시 알림을 호출하지 않는다. 주변 식당 검색은 학교 이름과 메뉴를 넣어 네이버 지도에서 찾는다. KAIST 인근 매장·가격표를 다른 학교 추천에 사용하지 않는다.

[충남대 대덕](https://plus.cnu.ac.kr/Upl/kr/campusmap03.pdf?ver=20241120), [한밭대 덕명](https://www.hanbat.ac.kr/thumbnail/dataDetail/IPSI2_202609010902536280.pdf#page=74), [한남대 오정](https://ibsi.hannam.ac.kr/upload/BBS0004/20260529181230001.pdf#page=93) 약도는 학교 안내도에서 주요 지점의 상대 위치를 참고해 그렸다. 도로, 지형, 건물 형태와 높이는 설명용이며 실제 길찾기에는 학교 안내도를 이용한다.
세 학교의 내부 공지는 연결 전이다. 달력에서 공식 공지와 식당 안내를 열 수 있고 충남대·한밭대는 이번 주에 한해 선택한 날짜를 식단 탭으로 전달한다.
기존 `/index.html` 링크는 KAIST 홈으로 열리며 저장한 학교는 바꾸지 않는다.
충남대도 같은 홈, 월간 달력, 학식 탭, 메뉴 뽑기와 매거진을 쓴다.
`ggongbab.html?school=cnu#menu`에서 충남대 [공식 식단](https://mobileadmin.cnu.ac.kr/food/index.jsp)을,
꽁밥 탭에서 새소식과 로컬 후보 검토를 연다. 검토 중인 후보는 홈 달력과 확정 건수에서 제외한다.
학교별 학식 즐겨찾기, 끼니와 탭 선택은 따로 저장한다. 정산은 메뉴 뽑기 아래에 있다.
지도는 [대덕캠퍼스 안내도](https://plus.cnu.ac.kr/Upl/kr/campusmap03.pdf?ver=20241120#page=1)와
[상록회관 기록](https://plus.cnu.ac.kr/Upl/kr/70y/15.pdf#page=135)을 바탕으로 주요 건물 여덟 곳의 상대 위치를 나타낸다.
크기, 지형, 도로와 주변 건물은 설명용 모형이다. 지도 아래에서 건물을 선택하면 해당 핀을 열 수 있다.

로컬 검토 서버는 이 작업 폴더와 나란한 기존 수집 환경을 사용한다. 기본 경로는 작업 폴더 기준
`../../chungnam-prototype`이고 다른 경로는 `--prototype`으로 지정한다. 저장된 자료는 Python 3.10 이상으로
열 수 있다. 갱신에는 해당 폴더 README의 Python 패키지·Chrome·공통 자료가 필요하다.

```bash
python3 scripts/cnu_preview.py
```

[로컬 첫 화면](http://127.0.0.1:8129/)에서 충남대학교를 선택한다. 포트 변경은 `--port`를 쓴다.
`--refresh`를 붙이면 시작 전 공개 새소식·HUSS·식단·메뉴판을 갱신하고 후보를 분류한다.
`--repeat-hours 6`을 붙이면 서버 실행 중 6시간 간격으로 갱신한다. 새로고침하면 마지막으로 수집이 완료된 세대를 읽는다.
Ctrl+C로 종료한다. 별도 시스템 예약이나 GitHub Actions 등록은 없다.

- 날짜·학생/직원·끼니·식당을 고르면 그 조건의 식단만 표시하고 추천한다. 제1학생회관의 적용일 없는 메뉴판은 별도로 표시한다.
- 공지의 행사일만 한국 시각 기준 오늘 이후와 지난 후보를 나누는 데 쓴다. 미검토 후보는 모두 로컬에 남는다. 저장한 공지 번호는 이 브라우저의 `babdoduk-cnu-saved`에 둔다.
- 서버는 `current` 링크를 한 번 해석해 같은 세대의 자료를 검사한다. 검토 HTML은 루프백에서만 생성한다. 검토 자료·원문 본문·메뉴판을 저장소의 공개 파일로 복사하지 않는다. 공개 데이터 배포와 정식 일정 승인 절차는 별도 결정 사항이다.

## 한눈에 보기

### 공개 기능

| 기능 | 위치 | 답하는 질문 | 데이터 |
|------|------|-------------|--------|
| **오늘의 꽁밥** | `ggongbab.html` (꽁밥 탭, `#free`) | 지금·곧 참여할 수 있는 KAIST 무료 음식 일정은? | `data/ggongbab/latest.json` (생성) |
| **KAIST 학식** | `ggongbab.html#menu` (학식 탭) | 이번 주 학식 메뉴는? (월–일, 날짜를 골라 봄) | `data/kaist-menu/` 날짜별 파일·`week.json`·`latest.json`(오늘) (생성, AI 없음) |
| **밥도둑 매거진** | `mukbang.html` | 요리 비법·유행·건강·식습관 네 갈래의 원문 출처 이야기. 유행은 근거(원문 주장·여러 매체·조회수·판매 수치)가 있을 때만, 식습관은 날짜가 있는 조사·기사·연구만 | `data/magazine/` (생성, 원문 링크가 있는 글만) |
| **오늘 뭐 먹지** (상단 메뉴, 2026-11-04) | `choose.html` | One draw picks a cafeteria meal, campus dish or nearby restaurant menu with a listed price and map link. | Cafeteria `data/kaist-menu/`, campus `data/foods/campus-kiosk.json`, nearby `data/foods/nearby-menus.json`, and the fallback dish dictionary. The legacy `mukbang.html#what` opens the picker. [docs/PICK.md](PICK.md) |
| **소식·이벤트** | `event.html` | 밥도둑의 공지·예정 활동과 지난 활동 기록 | `data/content/events.json` (sync 가 `event.html` 에 씀) |
| **맛집 지도** | 네이버 지도 (외부 링크) | 밥도둑이 저장해 둔 KAIST 근처 식당 | 외부 서비스 |

먹방 가계부(`food.html`)는 **공개 전(실험실 전용)** 입니다: 공개 내비·푸터·홈에 링크가 없고 `noindex, nofollow` 이며 `lab.html` 에서만 엽니다. 실험 페이지(`lab.html`, `lab-ggongbab.html`, `food.html`, 카드뉴스 `cardnews.html`, 밥약 메이커 `bobyak.html`)와 그 데이터(`data/food-log.json`, `data/cardnews/`, `data/places/`)는 `vercel.json` 이 babdoduk-lab 이 아닌 모든 주소에서 404 로 막아, production 에서는 열리지 않습니다. 같은 규칙에 남아 있는 `calendar.ics`(Portal 일정 내보내기)는 2026-11-13 에 지웠습니다.

홈(`index.html`)은 오늘의 꽁밥과 메뉴 뽑기(`choose.html`)로 바로 시작하게 하고, 바로 아래에 오늘의 꽁밥 달력과
학식 한 줄을 둡니다(`docs/HOME_CALENDAR.md`). 그 아래에는 아무것도 두지 않습니다(01 오늘 먹기 · 02 읽어보기 · 03 밥도둑 소식은 소유자 결정으로 2026-11-02 에 없앴습니다). `history.html` 은 밥도둑이 걸어온 길입니다.

### 섞지 않는 두 가지

- **밥도둑 소식 (`event.html`)** — 밥도둑이 직접 연 이벤트·협업·활동입니다. 지난 활동도 기록으로 계속 남습니다.
  날짜가 지났다고 “진행됨”으로 바꾸지 않으며, 지난 일정의 링크는 “당시 게시물 보기”, 참여 방법은 “당시 안내”로 표시됩니다.
- **오늘의 꽁밥 (`ggongbab.html`)** — KAIST 무료 음식 기회를 알려 주는 도구입니다. 현재·예정 일정만 보여 주고,
  끝난 일정은 목록에서 자동으로 빠지고, 그 아래 따로 떨어진 흐린 **지난 꽁밥 기록**에 30일 동안 남습니다. 기록은
  “공개 목록에 실렸다가 끝난 안내”라는 뜻일 뿐, 행사가 열렸다는 뜻이 아니며 신청 링크도 없습니다
  (`data/ggongbab/archive/index.json`, `docs/GGONGBAB_PAGE.md` 11절).

### 구조

```
생성 (GitHub Actions 예약 실행, Python)
  refresh_kaist_menu.py ─▶ data/kaist-menu/ ─┐
  refresh_magazine.py   ─▶ data/magazine/   ─┼─▶ validate_content.py ─▶ publish_generated.py
  refresh_ggongbab.py   ─▶ data/ggongbab/   ─┘   (실패하면 이전 파일 유지)  (허용 경로만 lab·main 에 커밋)
    └ Dooray·KAIST 공지·수동 입력 → 개인정보 제거 → OpenAI 추출 → 결정적 검증 → Supabase → 공개 조건 export
                                                                                     │
공개 사이트 (정적 HTML·CSS·JS, 빌드 없음, Vercel) ◀── main push 마다 배포 ─────────────┘
  브라우저는 같은 사이트의 정적 JSON 만 fetch
```

- 화면은 정적 HTML·CSS·JS 이고 빌드 단계가 없습니다. 공통 내비·푸터·토큰은 `css/site.css` 가 맡습니다.
- 브라우저는 같은 사이트의 정적 파일만 읽습니다. DB 접속·API 키·백엔드 호출이 없습니다.
  예외는 꽁밥 제보(`tip.html`) 하나로, 공개 키로 검사하는 함수만 부릅니다(AGENTS.md, `docs/GGONGBAB_TIPS.md`).
- `main` 에 push(merge)하면 Vercel Git 연동이 production 을 배포합니다. `lab` 은 본편 기준선에 lab 전용 실험을 더한
  스테이징이며, **제품 변경은 반드시 lab 을 거쳐 본편에 갑니다**(§11).

### 데이터는 스냅숏입니다

- `main` 이 내보내는 데이터는 **생성 시점의 정적 스냅숏**입니다. 화면은 “실시간”이라고 하지 않고, 각 데이터의 날짜나
  **마지막 변경** 시각을 함께 보여 줍니다. 예약 실행은 GitHub 사정으로 늦거나 건너뛸 수 있습니다.
- 공개 건수처럼 수집·승인·만료에 따라 바뀌는 값은 이 README 에 적지 않습니다. 현재 상태는 생성 파일
  (`data/…/latest.json` 의 `generatedAt`·`date`)이나 공개 사이트에서 확인합니다.
- 생성이나 검증이 실패하면 이전 파일이 남습니다. 그래서 학식은 데이터의 날짜가 고른 날짜와 다르면 그 날의 메뉴로 보여 주지 않습니다.

### 개발자 빠른 시작

```powershell
python scripts\check_ggongbab_ui.py --serve   # http://127.0.0.1:8000 — 루프백 전용, .local/·디렉터리 목록 차단
python scripts\check_all.py --changed --plan   # Inspect the selected checks without running them
python scripts\check_all.py --changed          # During editing: affected tests, sync and content
python scripts\check_all.py --quick            # Before a lab push: the full quick gate
python scripts\ci_status.py <commit> --wait --expect tests --expect site-ui  # Read both remote gates
python scripts\check_all.py                    # Before production: every gate, once each
python scripts\check_real_fonts.py              # 별도: 실제 웹 폰트로 가로 넘침 확인 (네트워크 필요, PASS/FAIL/SKIP)
```

`python -m http.server` 는 쓰지 않습니다(§7). 작업 규칙은 [`AGENTS.md`](../AGENTS.md), 제품·디자인·구현 경계의 기준은
[`PRD.md`](../PRD.md) · [`DESIGN_SYSTEM.md`](../DESIGN_SYSTEM.md) · [`ARCHITECTURE.md`](../ARCHITECTURE.md) 입니다.

### 문서 지도

| 알고 싶은 것 | 볼 곳 |
|---|---|
| 페이지와 데이터 파일 | §1 · §2 |
| 꽁밥 파이프라인 · 공개 기준 · AI 모델 정책 | §3 · §6, `docs/GGONGBAB_PAGE.md` |
| 메일·Portal 수집 에이전트, 로컬 미리보기 | §5 · §7, `docs/GGONGBAB_PREVIEW.md` |
| UI 검증 · 테스트 | §8 · §9 |
| 자동화 · 브랜치 · 배포 | §10 · §11, `docs/DEPLOYMENT_AND_BRANCHES.md` |
| 소식·이벤트 쓰는 법 (`data/content/events.json`) | `docs/EVENT_DETAIL_FIELDS.md` |
| 밥도둑 2.0 (꽁밥 LIVE, 마이 밥도둑·로그인, 밥약 메이커, 계획) | `docs/GGONGBAB_LIVE.md`, `docs/MY_BABDODUK.md`, `docs/CALENDAR_FEED.md`(내 꽁밥 캘린더 구독, 2026-11-12 부터 운영), `docs/PUSH_ALERTS.md`(별 누른 꽁밥 30분 전 알림, 2026-11-12 부터 운영), `docs/BOBYAK.md`, `docs/BABDODUK_2_PLAN.md` |
| 보안 원칙 | §12 |

아래 운영 기록 중 날짜가 있는 상태 설명은 현재 상태 보장이 아니며, 실행 전 코드·데이터·배포 브랜치를 확인합니다.

---

## 1. 페이지 구성

| 파일 | 역할 |
|------|------|
| **`index.html`** | 홈 — 에디토리얼 히어로(오늘의 꽁밥·오늘 뭐 먹지 버튼; 넓은 화면에서는 옆에 **3D 꽁밥 지도**, 720px 이하 휴대폰은 '꽁밥 지도' 버튼이 지도를 창으로 연다: `js/home-map.js`, `js/campus-map.js`, `docs/CAMPUS_MAP.md`) 바로 아래 **오늘의 꽁밥 달력**(오늘 한 줄 요약, 일요일 시작 KST 월 달력, 고른 날의 일정, 다가오는 꽁밥; `js/home-calendar.js`, `docs/HOME_CALENDAR.md`)과 학식 한 줄. 고른 날의 꽁밥이 4개 이상이면 그 목록이 세 줄 높이에서 안쪽으로 스크롤된다(2026-11-05). 그 아래는 없다(01 오늘 먹기·02 읽어보기·03 밥도둑 소식은 2026-11-02 소유자 결정으로 없앰; 매거진·역사·맛집 지도는 더보기에, 소식은 위 메뉴에 있다. 인스타그램은 2026-11-05부터 더보기 대신 맨 위 왼쪽 Babdoduk 옆의 로고 링크다) |
| **`food.html`** | 먹방 가계부 — **공개 전, 실험실 전용**(`noindex, nofollow`, 공개 링크 없음, `lab.html` 에서 진입). 밥도둑 공개 기록(`data/food-log.json`)과 이 브라우저 기록(`localStorage` `babdoduk-food-local`)을 합쳐 월/주 합계·달력으로 표시. 기록 주체는 소유자 결정 대기 |
| **`event.html`** | 밥도둑 소식 — **지금**(작성된 공지와 진행 중·예정 활동, 없으면 “예정된 활동 없음”)과 **지난 활동**(날짜·제목·짧은 상태·당시 게시물). Instagram 링크는 목록 아래 한 줄로 따로 있다. 날짜 구간과 확인 상태는 따로 계산하고, 날짜가 지났다고 진행됐다고 하지 않는다. 진행 중·예정 활동은 상세 본문을 펼친 채 바로 보여 주고(게시물 링크·“자세히” 없음, owner 2026-11-19), 지난 활동의 당시 안내 전문은 “자세히” 안에. 링크에 화살표 없음 (`css/event.css`, `docs/EVENT_DETAIL_FIELDS.md`) |
| **`mukbang.html`** | 02 밥도둑 매거진 — `data/magazine/`의 네 세로 카테고리. **원문 출처가 있는 글만** 싣고(‘밥도둑 데스크’ 대체 글 없음), 갈래마다 5건을 싣는다(새 글 먼저, 모자라면 아직 싣지 않은 예전 글). 그래도 모자란 갈래는 있는 만큼 싣고 수집 보고(`research/magazine/health.json`)에 경고로 남긴다. 대표 글은 근거가 있는 요즘 유행 글이면 “지금 뜨는 먹거리”, 아니면 “오늘의 추천 글”로 표시하고, 자기 이미지가 없으면 글만 있는 히어로. YouTube 는 운영 PC 의 로컬 수집(`scripts/magazine_local_discovery.py`, 수집만 하고 발행하지 않음)으로 들어온다. 첫 화면의 대표 글 옆(좁은 화면에서는 바로 아래) `#what` 은 오늘 뭐 먹지(`choose.html`)로 가는 카드이고 옛 `#what` 주소는 그리로 이동. 네 갈래 아래의 오늘 학식 요약은 2026-12-09 주인 결정으로 뺐다(학식은 `ggongbab.html#menu`). 수집·선정 방식은 `docs/MAGAZINE_DISCOVERY.md` |
| **`choose.html`** | 오늘 뭐 먹지 — one capsule draw for cafeteria, campus and nearby restaurant dishes (`js/pick.js)). |
| **`ggongbab.html`** | **오늘의 꽁밥** — 공개된 현재·예정 꽁밥 피드 + KAIST 학식. 날짜 칸 없이 오늘부터 예정된 전체를 날짜 제목 아래 보여 주고, 행사는 "시간 칸 | 음식(굵게) / 제목·장소(작게)"이며 누르면 펼쳐짐(2026-11-05). 끝난 일정은 목록에서 자동으로 빠지며, 목록 위에 마지막 변경 시각을 표시. 목록 아래 “지난 꽁밥 기록”(최근 30일, 신청 링크 없음)은 버튼 하나로 접혀 있음. `#menu`/`#free`로 탭을 바로 열 수 있음 (`css/ggongbab.css`, `js/ggongbab.js`, `js/kaist-menu.js`). **꽁밥 LIVE**(2.0 1단계, lab): ☆ 저장(이 브라우저만, 바뀐 시간·장소 표시, 지난 꽁밥), 행사·주간 공유 링크(`?e=`, `?week=`), 한 행사씩 캘린더 추가, 날짜·대상·위치 필터 (`js/ggongbab-live.js`, [GGONGBAB_LIVE.md](GGONGBAB_LIVE.md)) |
| **`history.html`** | 밥도둑의 역사 — 연도별 타임라인 (`data/content/history.json` 에서 동기화) |
| **`worldcup.html`** | 밥도둑 먹방 월드컵 — 밥도둑 소식의 활동에서 여는 놀이. `data/content/worldcup.json` 의 메뉴 700여 개(음식 사전 id, 같은 요리는 5개까지 — `scripts/page_content.py` `SAME_DISH`) 중 매 판 32개를 뽑아 둘씩 고르고(시작 화면: 카드 둘레에 떠 있는 음식 사진, "오늘의 32강, 뭐가 나올까?", 이모지 카테고리 타일 8개와 🙈 아무거나, 다음 판에 실제로 나오는 메뉴 사진 다섯 장, 숨 쉬는 🎰 시작 버튼 — 시작하면 약 5초 캡슐 뽑기 장면, 이어하기에는 없음, 탭이나 키로 건너뜀; 고른 카드에 효과, 8강부터 새 라운드마다 검은 화면에 라운드 이름이 찍히는 장면 — 결승은 두 메뉴가 부딪히는 VS 장면, 탭이나 키로 건너뜀, 동작 줄이기면 없음 — 우승 때 폭죽과 인스타 스토리 카드 저장·공유, 친구 도전 링크 — `docs/WORLDCUP_SHARE.md`), 진행과 우승 기록은 이 브라우저(localStorage `babdoduk-worldcup`)에만 남는다. lab 에서는 끝난 판을 익명 합계로 모아 '모두의 랭킹'과 직전 경기 승률을 보여 준다(`docs/WORLDCUP_STATS.md`). 메뉴마다 위키미디어 공용의 자유 이용 사진(`images/worldcup/`, 작가·라이선스를 사진 아래 표시). 경품 없음 |
| **`lab-ggongbab.html`** | 같은 꽁밥 렌더러를 쓰는 실험 페이지. fixture·localhost preview 모드가 여기에만 있다. `noindex` |
| **`monthly.html`** | 실험실 전용. 이달의 꽁밥왕에서 먹은 꽁밥 기록, 월별 결산과 초대 모임 순위를 시험합니다. [MONTHLY_MEALS.md](MONTHLY_MEALS.md) |
| **`my.html`** | 마이 밥도둑 — 2026-11-11 부터 공개(2.0 2단계, 소유자 결정). 모든 페이지 맨 위 인스타그램 옆 사람 아이콘, 그리고 더보기(휴대폰 메뉴 패널)의 첫 항목으로 들어감. 선택 로그인(Google·카카오), 계정에 저장한 꽁밥, 비공개 표시 이름, 로그아웃, 데이터 지우기·탈퇴. 먹킷리스트 수는 밥약 메이커와 함께 lab 에만 보임 ([MY_BABDODUK.md](MY_BABDODUK.md)). lab 에서는 **내 캘린더에 연결**(별 누른 꽁밥을 휴대폰 캘린더로 구독, [CALENDAR_FEED.md](CALENDAR_FEED.md))와 **30분 전 알림**(이 기기로 웹 푸시, [PUSH_ALERTS.md](PUSH_ALERTS.md)) |
| **`tip.html`** | 꽁밥 제보 게시판 — 2026-11-02 부터 공개 페이지(모든 페이지 더보기의 "꽁밥 제보"에서 진입, `noindex, nofollow`). 방문자가 모르는 오프라인 꽁밥을 사진과 함께 보내고, 소유자가 하루 한 번 확인한 제보만 게시판에 올라간다(`docs/GGONGBAB_TIPS.md`) |
| **`privacy.html`** | 개인정보처리방침 — 2026-11-08 소유자 요청. 구글·카카오 로그인 동의 화면이 사이트 도메인 위의 주소를 요구해서 모든 호스트에 공개한다(메뉴 항목 없음; lab 에서는 마이 밥도둑 맨 아래에서 연결). 글은 `i18n/ko.json`·`en.json` 의 `privacy.*`. 적힌 사실(제보 1,000자·사진 3장, 사진 14일 뒤 삭제, 남용 방지 값 하루, 분석 도구 없음, 꽁밥 알림의 알림 업체 넷과 끄면 삭제·10번 거절하면 삭제, 캘린더 연결은 탈퇴하면 예전 주소까지 삭제)은 `tests/test_privacy_page.py` 가 코드·문서와 맞춰 본다. 수집 항목·위탁 업체가 바뀌면 이 페이지도 같이 고친다(2026-11-19 개정: 11-13 운영에 올린 알림·캘린더 연결이 빠져 있었다) |
| **`cardnews.html`** | 주간 꽁밥 카드뉴스 시안 — **실험실 전용**(`noindex, nofollow`, `vercel.json` 이 lab 밖에서 404, lab 주소의 더보기 "카드뉴스"에서 진입). `scripts/render_cardnews.py` 가 꽁밥 목록으로 그린 표지+월~금 6장(1080×1350)을 보여 준다(`docs/CARDNEWS.md`) |
| **`panel.html`** | 가상 평가단 대화 — **실험실 전용**(`noindex, nofollow`, `vercel.json` 이 lab 밖에서 404, lab 더보기 "가상 평가단"). `data/panel/latest.json` 을 대화 형태로 보여 준다. 실시간 연결(`/api/panel-live`)로 평가단 전용 공개 기록을 읽으며, 사용량 한도와 재시도 시간을 표시한다. 연결 실패 시 지난 평가를 재생한다(`docs/PANEL.md`) |
| **`bobyak.html`** | 밥약 메이커(2.0 3단계) — **실험실 전용**(`noindex, nofollow`, `vercel.json` 이 lab 밖에서 404, `lab.html` 버튼으로 진입). 식당 뽑기(확인된 식당 먼저, 후보는 동의 뒤), 식당 카드(확인된 사실만, 네이버·카카오 지도 검색 링크, `?p=` 공유), 먹킷리스트(이 브라우저만), 정산(1/N·한턱·제외·직접 금액, 합이 늘 총액). 식당은 `data/places/latest.json`(처음엔 비어 있음, 운영자 승인으로만 채움, `docs/BOBYAK.md`) |

상단 내비: Babdoduk 워드마크와 바로 옆 인스타그램 로고(새 창, 2026-11-05) · 오늘의 꽁밥(꽁밥·학식) · 오늘 뭐 먹지(2026-11-04) · 소식·이벤트(2026-10-13 소유자 결정으로 더보기에서 꺼냄) · 더보기(밥도둑 매거진·역사·꽁밥 제보·맛집 지도) · 언어(EN/한국어). 푸터: 위 줄과 같은 오늘의 꽁밥 · 오늘 뭐 먹지 · 소식·이벤트(2026-11-12 소유자 결정, "3개만 넣어달라는거야"). 워드마크는 원래의 홀로그램 그라데이션을 유지합니다.
휴대폰(폭 520px 이하)에서는 위 줄에 ☰ 메뉴 버튼 · 워드마크와 인스타그램 로고 · 언어만 둡니다. ☰ 를 누르면 왼쪽에서 메뉴 판이 열려 오늘의 꽁밥 · 오늘 뭐 먹지 · 소식·이벤트, 그 아래 줄을 그어 밥도둑 매거진 · 역사 · 꽁밥 제보 · 맛집 지도가 한 줄씩(글씨 16px, 칸 높이 52px) 나오고, 지금 페이지는 강조색으로 표시됩니다. 나머지 화면은 어두워지고, 그곳을 누르거나 Esc, 메뉴를 고르면 닫힙니다(2026-11-02 소유자 결정, "버튼이 다닥다닥 붙어있거든", "어떤 버튼을 누르면 이렇게 왼쪽에 탭이 뜨도록").
babdoduk-lab 주소에서만 모든 페이지의 더보기에 실험실 · 꽁밥 실험 · 카드뉴스가 붙습니다(`js/site.js`).
언어는 `localStorage` 키 `babdoduk-lang`(`ko`/`en`)으로 모든 페이지가 공유합니다.
홈은 첫 방문 환영 팝업을 띄우지 않습니다(핵심 과업을 가리지 않기 위해). 기존 `babdoduk-welcome-snooze-until` 값은 남아 있어도 무해합니다.
홈 요약은 `js/kaist-menu.js`의 날짜 판정과 `js/ggongbab-select.js`의 공개 조건을 재사용하며, 꽁밥은 검증된 정적 스냅숏의 마지막 변경 시각을 함께 표시합니다. 홈과 `ggongbab.html` 은 같은 정적 스냅숏(`data/ggongbab/latest.json`)을 읽습니다.

### `ggongbab.html` 와 `lab-ggongbab.html`

두 파일은 같은 렌더러(`js/ggongbab.js`)를 씁니다. 모드를 결정하는 핵심 차이는
`<body data-gg-lab>`이며, HTML에는 `noindex`, 실험 리본, 제목 등의 차이도 있습니다.

- 이 속성이 **있으면**(lab) `?fixture=1`, `?preview=1`, `?debug-layout=1` 를 쓸 수 있습니다.
- 이 속성이 **없으면**(본편) 모드는 항상 `normal` 로 고정됩니다. 쿼리스트링을 붙여도
  fixture 데이터나 `.local/` 파일을 읽지 않고, 진단 패널도 만들어지지 않습니다.

본편을 갱신할 때는 lab 파일을 손으로 베끼지 말고 §8의 승격 절차를 따릅니다.

---

## 2. 데이터 파일

| 경로 | 생성 주체 | 비고 |
|------|-----------|------|
| `data/food-log.json` | 사람이 직접 작성 | 인스타 게시 후 Total 금액을 날짜별로 기입 |
| `data/magazine/` | `scripts/refresh_magazine.py` | GitHub Action |
| `data/kaist-menu/` | `scripts/refresh_kaist_menu.py` | GitHub Action |
| `data/ggongbab/latest.json` | 꽁밥 파이프라인 | 공개 피드(현재·예정). 아래 §3 참고 |
| `data/ggongbab/archive/index.json` | 꽁밥 파이프라인 | 지난 꽁밥 기록: 공개됐다가 끝난 행사, 최근 30일. 첫 export 뒤에 생김 |
| `data/places/latest.json` | 운영자 승인 → `scripts/places/semas.py publish` | 밥약 메이커 식당(lab 전용). 공공데이터 후보는 `inputs/places/`(배포 안 됨) |

음식 카탈로그(`data/foods/`), 공용 라벨·소식·역사(`data/content/`), 캠퍼스 지도(`data/campus/`), 번역(`i18n/`)까지 전체 계약은 [docs/DATA.md](DATA.md)에 있습니다.

생성 JSON은 Action이 lab·main에 **같은 파일만** 푸시합니다. 기능 브랜치를 매일 merge하지 않습니다.

---

## 3. 오늘의 꽁밥 파이프라인

KAIST 학식 메뉴와 공개 조건을 통과한 꽁밥 행사를 한 페이지(`ggongbab.html`)에 모읍니다. 음식 추천(오늘 뭐 먹지)은 이 페이지의 가용 정보와 섞지 않고 `choose.html` 로 연결만 합니다.

- **꽁밥** — 무료 식사·간식·다과가 명시된 교내 행사
- **KAIST 학식** — 공식 학식 JSON (`data/kaist-menu/latest.json`). AI를 쓰지 않습니다.

```
Dooray mailbox  ─┐
KAIST Portal (로컬 resident Chrome + SSO) ─┼─▶ Dooray 수집 프로젝트 ─▶ Collectors
KAIST 공개 공지 (학사공지 · 문화행사)     ─┤
inputs/ggongbab/manual.json            ─┘
        │
        ▼
PII 제거 → 규칙 전처리 → gpt-5.6-luna → 결정적 검증 → 중복 제거
        │
        ▼
Supabase → data/ggongbab/latest.json → 꽁밥 탭

학식: scripts/refresh_kaist_menu.py → data/kaist-menu/YYYY-MM-DD.json · week.json · latest.json → 학식 탭(이번 주)
```

단계별 구현은 `scripts/ggongbab/` 안에 있습니다.

| 모듈 | 역할 |
|------|------|
| `collectors/` | Dooray 업무 프로젝트(메일·Portal marker), KAIST 공개 공지, `inputs/ggongbab/manual.json`. PortalCollector는 클라우드에서 비활성 |
| `prefilter.py` | 규칙 기반 1차 선별. 여기서 걸러진 메일은 모델에 보내지 않는다 |
| `parsers/ai_parser.py` | OpenAI Responses API + Structured Outputs |
| `parsers/ai_errors.py` | 실패를 **로그에 안전한 범주**로 분류 (§6) |
| `pricing.py` | token 사용량 → 예상 비용. 단가가 모여 있는 유일한 곳 |
| `pipeline.py` | 한 항목의 전체 처리와 통계 |
| `dedup.py` | 같은 행사의 중복 등록 제거 |
| `db/` | Supabase(PostgREST) 저장소와 인메모리 저장소 |
| `exporter.py` | 공개 payload 생성 |
| `web/` | 무인 브라우저 에이전트 (§5) |
| `preview.py` | 로컬 미리보기 (§7) |

### 공개 기준

피드에 나가는 행사는 **음식 제공이 본문에 명시된 것**뿐입니다.

- `food.provided` 가 `"true"` 인 것만 카드가 됩니다. `"false"` 와 `"unknown"` 은 나가지 않습니다.
- `needs_review` 가 붙은 행사도 나가지 않습니다.
- 세 값은 **tri-state** 입니다. `"unknown"` 을 `"false"` 로 접으면 안 됩니다. 모르는 것과
  아니라고 적힌 것은 다르고, 후자만 근거가 있습니다.
- 점심·저녁 같은 **시간대 단어는 음식 제공의 근거가 아닙니다.** "중식 제공", "다과 준비"
  처럼 제공을 말하는 표현이 있어야 합니다.

### AI 모델 정책

```
mail (sanitized)
      ↓
gpt-5.6-luna          ← 유일한 기본 모델
      ↓
deterministic validator   ← 진실을 정하는 곳
      ├─ publishable  → 공개 피드
      └─ needs_review → 비공개
```

**production 기본은 `gpt-5.6-luna` 하나입니다.** 자동 fallback은 꺼져 있습니다.

**모델이 사라졌을 때 (2026-12-23 소유자 허락).** OpenAI가 "그런 모델이 없다"(`model_unavailable`)고 답할
때만 예비 모델 `GGONGBAB_AI_BACKUP_MODEL`(기본 `gpt-6-luna`)로 바꿔 같은 글부터 이어서 처리합니다. 아래의
fallback과 달리 두 번째 의견을 묻지 않으므로 평소 비용은 **0** 입니다. 다음 실행은 다시 기본 모델부터 시도해서,
모델이 돌아오면 저절로 되돌아갑니다. 예비 모델도 없으면 그 자리에서 멈추고(exit 22) 아무것도 게시하지 않습니다.
두 경우 모두 Actions 주석(`BBMODEL1 backup|none`)을 남기고, 운영 PC의 `ops_watch.py`가 텔레그램으로 바로
알립니다. 새 모델은 GitHub variable만 바꾸면 적용됩니다. 예비 모델은 세대가 다른 것을 고릅니다.

이 시스템에서 모델이 하는 일은 추론이나 창작이 아니라 **문자 그대로의 구조화 추출**입니다.
날짜·장소·음식 근거·신청 정보를 본문에 적힌 대로 꺼내 오는 것이고, `food`·`date`·`location`·
`registration` 의 최종 판정은 결정적 validator가 합니다. 그래서:

- 애매한 원문은 **더 강한 모델로 추측시키지 않고 `needs_review` 로 남깁니다.** review 항목은
  공개 피드에서 제외되므로 안전성은 그대로입니다. **애매함은 오류가 아닙니다.**
- 호출에 `reasoning={"effort": "none"}` 을 명시합니다. chain-of-thought는 여기서 얻는 것이
  없으면서 output token으로 과금됩니다.

`gpt-5.6-terra` 는 삭제하지 않고 **운영자가 명시적으로 켜는 선택적 fallback**으로 남겨 두었습니다.
필수가 아닙니다. 켜려면 환경변수나 GitHub variable에 모델 이름을 직접 넣어야 하고,
비어 있으면 fallback API 호출은 **0** 입니다.

```powershell
# 비교 실행이 필요할 때만
$env:GGONGBAB_AI_FALLBACK_MODEL = "gpt-5.6-terra"
```

fallback을 켜면 `fallbackAttempted` / `fallbackImproved` / `fallbackSame` / `fallbackWorse`
카운터가 쌓입니다. Terra를 상시 켤지는 이 숫자가 모인 뒤에 정합니다. 지금은 Terra가 실제
공개 정확도를 얼마나 개선하는지에 대한 정량 근거가 없습니다. 재평가 조건은 §6 끝에 있습니다.

### 현재 상태

공개 건수는 수집·승인·만료에 따라 바뀝니다. 이 README에 고정된 현재 건수를 두지 않습니다.
끝난 행사는 브라우저에서 종료 시각에 바로 숨고, 다음 export 에서 빠지며(종료 후 3시간 유예), `validate_content.py` 는
종료 후 6시간이 넘은 행을 거부합니다. 지난 행사를 `latest.json` 에 다시 넣지 않습니다(`docs/GGONGBAB_PAGE.md` 11절).
끝난 행사는 같은 export 가 `data/ggongbab/archive/index.json` 에 따로 씁니다. 같은 공개 자격·같은 종료 규칙·같은 시각을 쓰고,
직전에 공개 파일에 실렸던 행만, 최근 30일만 넣으며, 신청 정보는 뺍니다. Supabase 스키마는 그대로입니다.
main의 공개 화면은 정적 `data/ggongbab/latest.json` 만 읽습니다. 공개 DB projection 동기화(`scripts/sync_public_feed.py`)는
2026-10-13부터 main 의 ggongbab-refresh 에서도 돌지만, 그것을 읽는 브라우저 Realtime은 **Lab-only / main 미반영**이며, 그 운영 기록(2026-09-23)은 lab 브랜치의
`docs/GGONGBAB_PUBLIC_FEED.md` 에 있습니다. 현재 화면 상태는 발행 산출물과 실제 배포 환경에서 확인합니다.

---

## 4. 로컬 준비

```powershell
cd C:\Users\joshu\Babdoduk
pip install -r requirements-ggongbab.txt
copy .env.example .env      # 값을 채운다. .env 는 gitignore 대상
```

`.env` 에 들어가는 값은 `.env.example` 에 이름만 적혀 있습니다.
**토큰·키를 소스에 적지 않습니다.** Dooray 토큰은 `Authorization` 헤더로만 나가고,
Supabase secret key는 서버 전용이라 브라우저로 가지 않습니다.

Windows 콘솔에서 한글이 깨져 보이면 파일이 아니라 코드 페이지 문제입니다.
`chcp 65001` 로 UTF-8을 켜고 다시 실행하세요. **인코딩 변환 코드를 덧붙이지 마세요.**
이중 인코딩이 됩니다.

---

## 5. 메일 수집 에이전트

### 왜 브라우저인가

현재 Gov-Dooray 환경의 personal API token으로는 **메일함을 읽을 수 있는 공개 Mail REST API가
제공되지 않습니다.** 그래서 이미 로그인된 Dooray 웹앱을 브라우저로 띄우고, 그 화면이 스스로
호출하는 **내부 WAPI 응답을 관찰**합니다. 엔드포인트를 추측해서 만들지 않고, `--discover`
단계에서 실제로 오간 요청을 기록해 `.local/dooray-ui.json` 에 계약으로 저장합니다.
계약과 화면이 어긋나면 에이전트는 추측하지 않고 `UI_CHANGED` 로 멈춥니다.

읽음 상태는 **절대 바꾸지 않습니다.** 목록 API와 상세 API 모두 읽음 처리를 일으키지 않는
경로만 사용하고, 읽음 상태 필드를 못 읽으면 본문을 가져오기 전에 중단합니다(fail closed).

### 절차

```powershell
# 1. 상주 Chrome을 띄우고 사람이 한 번 SSO 로그인 (비밀번호는 저장하지 않는다)
python scripts\dooray_web_agent.py --setup --cdp

# 2. 화면이 어떻게 로드되는지 기록해 계약 파일을 만든다
python scripts\dooray_web_agent.py --discover --cdp

# 3. 읽음/미읽음 판별 필드를 실제 응답으로 확인한다
python scripts\dooray_web_agent.py --calibrate --cdp

# 4. 무인 수집 + 파이프라인
python scripts\dooray_web_agent.py --run --since-last-run --run-pipeline --cdp
```

`--setup` 은 사람이 로그인하는 유일한 단계입니다. 그 뒤로는 Windows 작업 스케줄러가
`scripts\run_ggongbab_agent.cmd` 를 돌립니다. 세션이 끊기면 에이전트는 혼자 뚫으려 하지 않고
`AUTH_REQUIRED` 로 끝나므로, 그때만 `--setup` 을 다시 하면 됩니다.

`--cdp` 는 별도 프로필의 상주 Chrome에 `127.0.0.1:9222` 로 붙습니다. Playwright 번들
Chromium이 아니라 설치된 Chrome을 쓰되, **사용자의 기존 Chrome 프로필은 쓰지 않습니다.**
SSO가 에이전트가 제어하지 않는 창에서 끝나 버리는 문제 때문에 이 방식이 필요합니다.

### KAIST Portal 로컬 에이전트

Portal은 GitHub Action에서 SSO 할 수 없으므로 클라우드 collector는 비활성입니다.
동일 공지를 수동으로 다시 열었을 때 `inqCnt`가 달라지는 것이 사용자 관찰로 확인되었습니다.
현재 `/wz/api/board/recents/{pstNo}`의 자동 상세 replay는 계속 금지하며,
`detail_side_effect_reviewed`/`potential_view_side_effect` gate는 유지합니다.

**Lab-only / main 미반영 — LIST 전용 경로:** lab 브랜치에는 사람의 SSO/MFA로 인증된 전용
Chrome에서 세션을 메모리로만 전달받아 정확한 `/wz/api/board/recents` 목록 GET만 조회하는
poller가 있습니다. 로컬 Stage A 후보와 운영 heartbeat만 만들고, 상세 GET·Dooray 업무·AI·공개
행사 발행을 하지 않으며, 세션 만료 시 자동 로그인하지 않고 중단합니다. 실행·복구·한계 문서
(`docs/PORTAL_LIST_POLLER.md`)는 lab 브랜치에만 있습니다.

아래의 상세 관찰·generic calibration 설명은 기존 진단 경로에 대한 기록이며 LIST poller의
실행 절차가 아닙니다. setup 성공은 공지 traffic을 통한 세션 준비 확인이지 replay 계약 검증이
아닙니다.

대체 본문 source를 **수동 클릭의 Network 응답으로만** 관찰하려면:

```powershell
python scripts\portal_web_agent.py --discover-detail-alternatives --cdp
```

이미 로그인한 Portal Chrome에 attach만 합니다. Chrome/탭을 새로 열거나 이동·reload하지 않고,
Portal HTTP 요청·DOM click·endpoint probing도 하지 않습니다. 안내 후 60초 동안 공개 공지 하나를
수동으로 여세요. 기존 known detail의 공개 응답은 클릭 ID 대조 기준으로만 사용하고 후보에서 제외합니다.
같은 탭에서 이 응답 전 15초/후 30초에 관찰된 same-host GET 2xx JSON/HTML만 검토합니다.
JSON의 공지 ID와 본문 필드, HTML의 명시적인 공지 본문 container/JSON script data를 검사합니다.
thumb/image·codes·collegePlan·localization/UI bundle·analytics·조회수/읽음 mutation·POST는 제외합니다.

출력은 카운트, method, path template, resource/response type, body/ID path, ID 일치 여부,
counter field 존재 여부뿐입니다. URL query 값·ID·제목·본문·계정 값은 출력하거나 파일에 저장하지 않습니다.
알 수 없는 path segment/key는 `{segment}`/`{key}`로 가려 값이 이름처럼 섞여 나오는 것을 막습니다.
contract·queue·discovery 파일은 바꾸지 않으며 별도 후보 원문 파일도 만들지 않습니다.
후보가 없으면 `no safe alternative observed`(exit 20)로 끝납니다. counter가 있는 후보만 보인 경우에도
같은 문구를 표시합니다. 후보 관찰은 side-effect-free 증명이나 replay 승인이 아니며,
자동 run/dry-run 상세 조회 차단은 그대로 유지됩니다.

KAIST 운영 경로는 DevTools에서 수동 확인한 schema를 쓰는 `--calibrate-known`입니다.
`--discover`와 generic `--calibrate`는 진단/fallback으로 유지합니다.
`--dry-run`/`--run`은 schema와 부작용 검토를 모두 통과한 contract만 사용합니다.
비밀번호·OTP는 채우지 않고, 엔드포인트를 추측하지 않습니다.

```powershell
python scripts\portal_web_agent.py --setup --cdp
python scripts\portal_web_agent.py --calibrate-known --cdp
```

known calibration은 정확히 `GET /wz/api/board/recents`의 `pageIndex=1,2`만 능동 조회합니다.
`recordCountPerPage=10`과 관찰된 structural query 기본값을 그대로 유지하며 dotted query 이름은
문자 그대로 처리합니다. 계정 식별 query는 전송·저장하지 않습니다. 이를 생략한 상태로 HTTP/JSON/
목록 schema 검증이 실패하면 `LOGIN_ID_RUNTIME_REQUIRED`로 종료하고 값을 추측하거나 요구하지 않습니다.
그 다음 120초 동안 사용자가 검증된 두 목록 페이지에서 서로 다른 공개 공지 두 개를 여는 응답만
수동 관찰합니다. calibration에서 상세 API를 능동 호출하지 않습니다.

목록은 `data`, ID는 `pstNo`, 제목은 `pstTtl`, 날짜는 `regDt`로 고정합니다.
상세는 `GET /wz/api/board/recents/{pstNo}`와 root `pstCn`을 사용합니다.
상세 query의 `boardNo`는 반드시 해당 row의 `boardNo`이고, `boardNos=""`, `menuNo="21"`은 고정입니다.
`publicYn == "Y"`인 목록 항목만 날짜/제목 prefilter 후 상세 후보가 됩니다.
상세에도 공개 여부가 있으면 재검사하며 ID·board 값 불일치는 중단합니다.
원본 row/detail 전체나 작성자·계정 정보는 queue/task payload에 전달하지 않습니다.

`2026.09.20 13:07:30`과 `2026.09.20` 날짜를 KST로 파싱하며 기존 ISO도 지원합니다.
두 페이지의 실제 timestamp가 페이지 내부와 페이지 경계 모두 내림차순일 때만 date cutoff를 활성화합니다.
실행 시 응답의 `page.pageIndex`도 요청과 비교합니다. 기존 최대 20페이지/500건 기본 상한과
`--max-pages`, `--max-items`, `--from`, `--to`는 그대로 유지합니다.

**자동 상세 replay는 차단 상태입니다.** 사용자는 같은 공지를 다시 열었을 때 `inqCnt`가 달라짐을
확인했습니다. 이 구현은 이를 자동 상세 GET으로 재시험하지 않으며, 금지된 endpoint 대신 대체 source만 관찰합니다.
calibration은 counter field 존재 여부만 보고하고, 관찰되지 않더라도 부작용이 없다고 추론하지 않습니다.
현재 known draft는 `potential_view_side_effect=true`, `verified=false`로 저장하고
`CALIBRATION BLOCKED: potential detail view-count side effect requires review`로 종료합니다(exit 20).
`known_schema_verified=true`는 두 상세까지 schema 검증을 통과했다는 뜻일 뿐 replay 승인이 아닙니다.
별도 검토가 끝나기 전에는 run과 dry-run 모두 자동 상세 GET을 막으며, 이번 버전에 우회 CLI는 없습니다.
generic discovery/calibration은 known draft/contract를 덮어쓰거나 대신 승인할 수 없습니다.

프로필·계약·상태는 모두 gitignore된 `.local/portal-*` 에만 있습니다.
기존 body 기반 수집 설계에서는 승인된 후보를 Dooray 수집 프로젝트에
`[BABDODUK_INGEST_V1] source=portal` marker로 등록하고 기존 Dooray collector가
`RawItem(source_type="portal")` 로 읽도록 되어 있습니다. lab 전용 LIST poller의 Stage A 후보도
이 경로에 자동 연결되지 않습니다.
private Portal URL은 공개 JSON에 나가지 않습니다.

아래는 남겨 둔 generic 진단/fallback의 동작입니다. known schema 운영 경로를 대체하지 않습니다.
관찰된 list/detail이 없으면 `PORTAL CALIBRATION FAILED` 로 끝납니다.
setup은 비밀번호 입력창이 없는 화면만으로 성공하지 않으며, 공지 목록 API의 정상 응답을 기다립니다.
setup 성공은 **list-like 응답을 관찰했다는 뜻이며, replay contract 검증 성공이 아닙니다**.
discovery의 60초 동안 목록 첫 페이지와 다음 페이지, 서로 다른 공지 상세 2건을 열어야 합니다.
calibration은 같은 상세 요청 템플릿/본문 경로와 서로 다른 ID의 해시 2개를 확인합니다.
기존 v1 contract는 재사용하지 않으므로 다시 discovery/calibration해야 합니다.

목록 배열과 nested 본문은 관찰된 정확한 JSON 경로만 읽습니다. 관찰로 입증된
page/offset 증가 또는 응답 cursor와 다음 요청의 연결만 pagination에 사용합니다.
빈 페이지·중복만 있는 페이지·검증된 날짜 내림차순 cutoff·최대 페이지/건수에서 멈춥니다.
기간을 지정하면 날짜가 없거나 파싱되지 않는 공지는 제외하며, 날짜 필드가 검증되지 않았으면 중단합니다.
기본 상한은 20페이지/500건입니다. 첫 관찰이 중간 페이지면 그 지점부터 시작하므로 backfill은 첫 페이지부터 관찰하세요.

dry-run은 Dooray writer를 생성하지 않고 queue 파일을 만들거나 변경하지 않습니다.
실제 run에서 task ID가 반환된 공지만 즉시 queue에 기록합니다. queue에는 해시만 저장하며,
변경 공지는 같은 external key의 새 task로 등록하고, 수집 시 최신 내용으로 upsert합니다.
등록 성공 직후 로컬 저장 전에 프로세스가 종료되면 다음 실행에 task가 중복될 수 있지만,
동일 external key로 DB에서 합쳐집니다.

현재 자동 calibration은 동일 Portal host의 관찰된 GET 또는 검증된 JSON/form POST를 지원합니다.
알 수 없는 query 값, 재현할 수 없는 요청, 여러 모호한 목록은 추측하지 않고 중단합니다.
비어 있지 않은 cursor·인증 정보·본문·제목·raw ID는 contract에 저장하지 않습니다.
read/unread/readCount/viewCount 등이 관찰되면 상세 조회를 승인하지 않고 semantics 검토를 요구합니다.
`no-read-state-observed`는 관찰 응답에 해당 필드가 없다는 뜻이며 서버의 모든 부작용을 입증한 것은 아닙니다.
실제 Portal endpoint/path와 동작은 다음 SSO/discovery 단계에서 확인해야 합니다.

discovery는 `Content-Type`과 관계없이 Portal/KAIST 호스트 응답의 JSON 파싱을 시도합니다.
전체 응답, xhr/fetch·document·other, exact host·KAIST host, JSON 파싱, GET·POST,
목록/상세 schema 후보와 재호출 가능한 후보 수를 별도로 출력합니다. 전체 GET/POST 및 resource
카운트는 외부 호스트도 포함하지만 외부 응답 본문은 파싱하지 않습니다. same-host와 KAIST-host
카운트는 겹칠 수 있습니다. production 실행의 strict JSON 검증은 유지합니다.

`*.kaist.ac.kr` 교차 도메인과 document/other의 JSON은 **진단 관찰만** 합니다.
동일 exact Portal host·xhr/fetch 정책을 유지하며 query whitelist를 임의로 확장하지 않습니다.
POST는 JSON/form request body의 scalar를 메모리에서만 검사합니다. multipart/upload는 제외하고,
인증 헤더는 읽지 않습니다. request body 인코딩을 구분하기 위한 Content-Type만 확인합니다.
`replayable detail candidates`는 요청 형식이 맞는 관찰 수이고, 최종 상세 승인에는 여전히
서로 다른 ID 2건과 동일 템플릿/본문 경로 검증이 필요합니다.

`candidate found`와 `replay contract: rejected`를 구분하고, `NO_LIST_CANDIDATE`,
`LIST_SCHEMA_AMBIGUOUS`, `MULTIPLE_LIST_IDENTITIES`, `UNSAFE_REQUEST_SHAPE`,
`CROSS_ORIGIN_LIST`, `PAGINATION_NOT_VERIFIED`, `NO_DETAIL_CANDIDATE`,
`MULTIPLE_DETAIL_SHAPES`, `NOT_ENOUGH_DISTINCT_DETAILS` 등의 고정 사유를 출력합니다.
상세의 host/ID path/body path 문제도 별도 카운트와 사유로 구분됩니다.
pagination parameter와 progression 관찰 여부는 각각 0/1로 출력하며,
pagination parameter가 아예 없는 목록은 `pagination: none`으로 허용합니다.

`.local/portal-discovery-debug.json`은 카운터·사유와 안전한 key/path 이름만 저장합니다.
제목·본문·raw ID·query 값·POST body·쿠키·토큰은 이 파일이나 터미널에 출력하지 않습니다.
일반 `.local/portal-discovery.json`의 검증용 contract와 진단 파일은 둘 다 gitignored입니다.

POST correlation은 요청 URL 또는 body scalar와 상세 응답의 정확히 한 path,
목록의 유일한 ID column/row가 같은 값을 가진 경우만 인정합니다. 서로 다른 ID 2개에서
endpoint·request ID path·response ID path·list ID column이 일치해야 POST replay가 가능합니다.
목록과 상세의 GET/POST는 각각 관찰된 method를 사용하며, nested JSON ID는 검증된 한 path에만
주입합니다. `correlated via URL`/`correlated via POST body` 카운트와 선택된 method/path를 출력합니다.
ID와 무관한 localization 응답이나 codes 목록은 correlation 근거로 선택하지 않습니다.

ID 이외의 고정 POST body field는 기본적으로 저장·재호출하지 않습니다. 운영자가 진단에서
field 이름을 확인하고 승인하려면 discovery에 `--approve-post-field detail:boardId` 또는
`--approve-post-field list:filter.boardId`처럼 대상과 정확한 path를 지정합니다(여러 번 지정 가능).
이 예시는 문법 예시이며 실제 Portal field를 가정하지 않습니다. 승인된 key라도 같은 endpoint의
여러 실제 요청에서 값과 타입이 불변이고 짧은 structural primitive여야 합니다.
credential 형태·sensitive key·중복 key·지원하지 않는 container는 거부합니다.

POST 목록 body의 page/offset/cursor는 선택된 공지 목록의 두 요청에서 확인된 progression만
사용합니다. `bgngDt`/`endDt` 등 날짜 범위 변화는 filter evidence로 분리하고 pagination으로
해석하지 않습니다. 입증된 pagination 시작 값 이외의 고정 field는 위의 승인이 필요합니다.

POST contract의 검증된 body template/default는 `.local/portal-ui.json`에만 저장합니다.
discovery/debug JSON에는 scalar 값을 복사하지 않습니다. discovery가 만든 초안은
`verified=false`이고 `--calibrate --cdp`에서 검증한 뒤에만 실행할 수 있습니다.
승인되지 않았거나 값 검증에 실패한 고정 field는 `POST_STATIC_FIELDS_REQUIRE_APPROVAL_OR_VALIDATION`으로
표시됩니다. 원본 body와 ID 값은 저장하지 않으며 ID 위치에는 `{id}`만 남깁니다.
dry-run의 Portal POST는 검증된 공지 조회에 한정되며 Dooray writer와 queue mutation은 계속 0입니다.

### KAIST 학식

AI를 쓰지 않습니다. 공식 학식 페이지를 파싱합니다.

```powershell
python scripts\refresh_kaist_menu.py
```

이번 주(월–일, KST) 날짜별 파일과 `week.json`, 오늘만 담는 `latest.json` 을 씁니다. 한 주의 첫 실행(또는
`--full-week`)만 7일을 모두 받고, 이후에는 오늘과 남은 날만 받습니다(식당 8곳 × 날짜 수 요청).
실패·빈 응답·페이지 구조 변경은 저장된 날짜 파일을 지우지 않습니다. 오늘 메뉴가 없으면 `latest.json` 을
보존하고 종료 코드 2로 끝납니다. 학식 탭은 고른 날짜와 데이터의 날짜가 같을 때만 그 날의 메뉴로 보여 주며,
오늘 데이터가 아직 없을 때만 “오늘 메뉴 업데이트 중”을 표시합니다. 자세한 내용: `docs/KAIST_MENU.md`.

### 종료 코드

작업 스케줄러가 마지막 결과 코드만 보여 주므로, 실패 이유마다 번호가 다릅니다.

| 코드 | 이름 | 뜻 |
|------|------|-----|
| 0 | `SUCCESS` | 정상 |
| 10 | `AUTH_REQUIRED` | SSO 세션 만료. 사람이 `--setup` 실행 |
| 20 | `UI_CHANGED` | 화면 구조가 계약과 다름. 추측하지 않고 중단 |
| 30 | `PROJECT_NOT_FOUND` | 수집 대상 프로젝트를 정확히 확인하지 못함 |
| 40 | `PIPELINE_FAILED` | 등록은 됐으나 후속 파이프라인 실패 |

### 주요 옵션

| 옵션 | 뜻 |
|------|-----|
| `--from` / `--to` / `--days` / `--since-last-run` | 수집 기간 |
| `--max-mails` | 읽는 행 수 상한 (기본 200) |
| `--max-ai-candidates` | 모델에 보내는 후보 상한 (기본 50). 넘기려면 `--force` |
| `--ai-error-retries N` | 실패 재시도 횟수 0–2 (기본 1). §6 |
| `--read-state` | `all` / `read` / `unread` |
| `--dry-run` | 읽기만 하고 등록·상태 변경 없음 |

---

## 6. AI 실패 처리와 비용

`scripts/ggongbab/parsers/ai_errors.py` 는 모델 호출 실패를 정해진 범주로 바꿉니다.
**SDK 원본 메시지는 로그에 남기지 않습니다.** 오류 본문이 요청을 그대로 인용할 수 있고,
요청에는 메일 본문이 들어 있기 때문입니다. 출력되는 것은 범주 이름과 개수뿐입니다.

```
AI error summary:
  quota_exhausted: 39
```

### 재시도 대상

| 재시도함 | 재시도 안 함 |
|---|---|
| `timeout` · `rate_limit`(짧은 창) · `connection` · `server_error` · `no_parsed_output` | `quota_exhausted` · `auth` · `bad_request` · `refusal` · 스키마 위반 |

`needs_review`·확신도 미달·행사 아님은 **실패가 아니라 답**이라 재시도 대상이 아닙니다.
재시도 횟수는 `--ai-error-retries` 로 0–2 이고, 재시도 전에 창이 리셋될 만큼 기다립니다.

### 한도 소진과 일시적 혼잡 구분

OpenAI는 둘 다 `429 rate_limit_exceeded` 로 돌려줍니다. 구분은 응답 헤더의 대기 시간으로 합니다.
분 단위 창은 기다렸다 다시 보내면 되지만(`rate_limit`), 하루·한 달치 할당량이 떨어진 경우는
기다려서 될 일이 아니므로 `quota_exhausted` 로 분류하고 재시도하지 않습니다.
이 구분이 없으면 39건 실패가 78건 호출로 불어납니다.

### 계정 단위 실패는 즉시 중단

`quota_exhausted` 와 `auth` 는 **한 건이 아니라 계정이 실패한 것**입니다. 남은 후보를 계속
보내도 똑같이 거절당하므로 첫 거절에서 run을 멈춥니다.

```
AI processing stopped early:
  reason: quota_exhausted
  processed: 1
  remaining: 38
```

보내지 않은 38건은 **오류가 아니라 미시도**로 셉니다(`aiSkippedDueToQuota`).
한 번의 계정 실패를 39건의 추출 실패로 부풀리지 않습니다.

### 실제 사용량과 예상 비용

run이 끝나면 모델별 실제 token 사용량과 **예상** 비용을 출력합니다.
숫자 metadata만 쓰며, 비용 계산을 위해 메일 내용을 저장하지 않습니다.

```
AI usage:
  gpt-5.6-luna
    calls: 39
    input tokens: 118234
    output tokens: 28741
    estimated cost: $0.0581

Total estimated API cost:
  $0.0581
  (estimate only, prices as of 2026-09-20; see the OpenAI billing dashboard)
```

단가는 `scripts/ggongbab/pricing.py` 한 곳에 모여 있습니다. 가격은 바뀔 수 있으므로 항상
**estimated** 로 표시하고 기준 날짜를 함께 적습니다. 실제 청구액은 OpenAI billing 대시보드가
기준입니다.

### 월 $5 예산으로 운영하기

**코드에는 $5 hard cap이 없습니다.** 실제 과금과 한도는 OpenAI 쪽에서 정해지는 것이라,
코드가 막는 것처럼 보이게 만드는 것은 거짓 안전장치입니다. 대신 비용이 낮게 유지되는 이유는
이렇습니다.

- **선불 credit과 project/rate limit은 별개입니다.** credit을 충전해도 요청·토큰 한도는
  따로 적용되므로, 한도는 OpenAI 대시보드에서 직접 확인해야 합니다.
- Luna는 추출 작업 기준으로 단가가 낮습니다. 위 예시처럼 39건 수집이 약 $0.06 수준입니다.
- **content hash 캐시** 덕분에 내용이 그대로인 항목은 AI를 다시 부르지 않습니다.
  예약 작업이 매번 전체를 재추출하지 않습니다.
- **규칙 전처리**가 먼저 걸러서, 메일함 전체가 아니라 후보만 모델로 갑니다.
- Terra 자동 fallback이 꺼져 있습니다. Terra는 token당 약 10배라, 후보의 1/5만 fallback을
  타도 Luna 본 run 전체보다 비싸집니다.

고정 월 비용을 약속할 수는 없습니다. 실제 run 비용은 위 terminal summary로 확인하세요.

### Terra를 다시 켤지 판단하는 기준

지금은 자동으로 쓰지 않습니다. 다음을 **모두** 만족할 때만 재평가합니다.

1. 실제 review case가 10~20건 이상 쌓였고
2. 사람이 ground truth를 확인했고
3. Luna가 반복적으로 잘못 추출하고
4. 같은 case에서 Terra가 validator issue를 의미 있게 줄이며
5. 그 개선이 단순 confidence 변화가 아니라 실제 date/food/location **정확도** 개선일 것

이 데이터가 없으면 Terra 자동 fallback을 켜지 않습니다.

---

## 7. 로컬 미리보기 (preview / fixture)

실제 Dooray와 실제 OpenAI를 쓰되 **아무것도 쓰지 않는** 모드입니다.
Dooray 프로젝트 기록 0건, Supabase 기록 0건, `data/ggongbab/latest.json` 수정 0건,
main 수정 0건. 결과는 `.local/ggongbab-preview.json` 에만 남습니다.

```powershell
python scripts\dooray_web_agent.py --preview-feed --from 2026-09-01 --to 2026-09-19 `
  --max-mails 1000 --max-ai-candidates 50 --read-state read --cdp
```

보기:

```powershell
python scripts\check_ggongbab_ui.py --serve     # 127.0.0.1 로만 연다
```

그 뒤 `http://127.0.0.1:8000/lab-ggongbab.html?preview=1`.

미리보기는 **localhost 에서만** 동작합니다. 공개 호스트에서 `?preview=1` 을 열면 `.local/`
요청 자체를 시도하지 않고 안내 문구만 보여 줍니다. 진단 패널도 허용 목록에 있는 숫자
카운터만 렌더링하므로, 로컬 payload에 예상 밖의 필드가 있어도 화면에 나오지 않습니다.

모델을 부르지 않고 레이아웃만 보려면 `?fixture=1` 을 씁니다. 시험용 데이터는
`tests/fixtures/ggongbab-lab.js` 에 있고 배포되지 않으므로 로컬 서버에서만 됩니다. 자세한 내용은
`docs/GGONGBAB_PREVIEW.md`.

> 이 저장소에서 `python -m http.server` 는 쓰지 마세요. 디렉터리 목록과 `.local/` 을 그대로
> 노출합니다. `--serve` 는 둘 다 막고 루프백에만 바인딩합니다.

---

## 8. UI 검증과 본편 승격

```powershell
python scripts\check_ggongbab_ui.py            # fixture + 본편 검사
python scripts\check_ggongbab_ui.py --preview  # preview 데이터까지 포함
python scripts\check_site_ui.py                # 추적되는 모든 공개 HTML의 scrollbar·overflow·nav 검사, 공통 chrome 가디언·시각 기준
```

390 / 430 / 1440 세 뷰포트에서 좌표·가로 스크롤·말줄임·sticky 필터를 확인하고,
본편 `ggongbab.html` 에 대해서는 추가로 다음을 검사합니다.

- `?fixture=1`, `?preview=1`, `?debug-layout=1` 를 붙여도 `normal` 모드일 것
- `.local/` 요청을 **한 번도** 시도하지 않을 것
- `food.provided` 가 `false`·`unknown` 인 행사와 `needs_review` 행사가 카드로 나오지 않을 것
- 진단 토글·실험 리본·`noindex` 가 없을 것

결과 좌표와 스크린샷은 `.local/ui-shots/` 에 남습니다(커밋하지 않음).

**승격 절차** — `lab-ggongbab.html` 을 손으로 베끼지 않습니다. lab 파일에서
`noindex`, 실험 리본(마크업과 CSS), `data-gg-lab`, 실험실 내비 항목을 제거하고 제목을
`오늘의 꽁밥 · 밥도둑 Babdoduk` 로 바꾼 것이 `ggongbab.html` 입니다. 바꾼 뒤에는 반드시
위 검사를 다시 돌립니다.

---

## 9. 테스트

```powershell
python -m pytest tests\ggongbab
```

파이프라인·검증기·중복 제거·에이전트 계약·AI 실패 처리까지 포함합니다.
로그 privacy 검사도 테스트에 있습니다. `scripts/ggongbab/` 의 모든 `print` 를 AST로 훑어
메일 식별자가 출력되지 않는지 확인합니다.

프런트엔드 게이트(네트워크 없이 합성 데이터로 실행):

```powershell
python -m pytest tests -q            # 위 테스트 + tests/test_site_ui.py
python scripts/validate_content.py
python scripts/check_site_ui.py      # --screenshots 로 .local/site-ui-shots/ 에 캡처
python scripts/check_ggongbab_ui.py
```

`check_site_ui.py` 는 추적되는 모든 공개 페이지(lab 12, main 11) × 5개 폭(1920·1440·768·390·360)의 가로 넘침, Windows 스크롤바,
공통 내비·푸터 계약과 함께 다음을 확인합니다: 홈 요약의 날짜·공개 조건, 매거진에 학식 요약이 없는지, 오늘 뭐 먹지의 뽑기 기계(버튼 하나, 결과가 메뉴 이름을 말하는지), 추천기가 `choose.html` 하나뿐이고 옛 `mukbang.html#what` 이 그리로 이동하는지,
매거진이 원문 출처 글만 보여 주는지(빈 갈래·글만 있는 히어로·편집본 실패), 가계부가 공개 페이지에 링크되지 않고 noindex 인지,
홈에 예전 소식 묶음이 없는지, 꽁밥 제보 게시판, 먹방 월드컵, 역사, 이벤트 날짜 구간과 확인 상태·지난 일정 링크와 참여 방법 표시, 가계부 출처 표시,
한·영 양쪽의 랜드마크·이름·터치 크기, 데이터가 모두 실패할 때의 안내.

이 검사들은 결과가 매번 같도록 오프라인이며 웹 폰트를 막습니다. 그래서 실제 폰트에서만 생기는 가로 넘침
(예: 2026-09 영어 필터 칩, 390·360px)은 따로 확인합니다.

```powershell
python scripts/check_real_fonts.py   # 7개 페이지(choose·실험실 전용 food 포함) × 한·영 × 390·360·1440, Google Fonts 만 허용
```

폰트가 실제로 로드된 캡처만 인정합니다. 넘침이나 페이지 오류가 있으면 FAIL(종료 코드 1), 폰트를 못 받았으면 결과를
믿을 수 없으므로 PASS 가 아니라 SKIP(종료 코드 3)입니다. 네트워크가 필요하므로 `pytest` 에는 넣지 않았습니다.

---

## 10. 자동화 (GitHub Actions)

| 워크플로 | 주기 | 하는 일 |
|----------|------|---------|
| `.github/workflows/ggongbab-refresh.yml` | 한국 시간 08~22시 | 수집·파싱·저장 후 `data/ggongbab/` 를 lab·main에 푸시하고, 그다음 Supabase 공개 테이블을 같은 내용으로 동기화(`scripts/sync_public_feed.py`) |
| `.github/workflows/magazine-daily.yml` | 매일 | 매거진·학식 데이터 갱신 |
| `.github/workflows/ui-guardian.yml` | 프론트엔드 변경 push·PR | 공통 내비·푸터 동기화 확인과 시각 기준 비교(읽기 전용, 배포 없음) |

`ggongbab-refresh.yml` 은 YAML 문법 오류로 GitHub에서 실행되지 않다가 2026-09-25 에 고쳐졌고, 수동 `check`·`dry-run`·
`review-report` 실행이 main 에서 통과한 뒤 2026-09-26 에 예약(`*/30 * * * *`, UTC, 항상 `full`)을 다시 켰습니다.
한국 시간 평일 08:07부터 21:37까지 30분마다 예약합니다. 주말에는 08:07과 09:07부터 21:07까지 두 시간마다 예약합니다. 공휴일은 해당 요일을 따릅니다. 매거진·학식
예약(`magazine-daily.yml`)도 같은 이유로 05:47·10:07·10:53·12:23·16:17(KST)로 옮겼고, 매거진은 오늘 호가 아직 없을 때만 만듭니다.
`full` 은 Supabase 쓰기·OpenAI 호출·lab/main 푸시를 합니다. 행사 내용이 같고 `generatedAt` 만 바뀌면 커밋하지 않으므로
새 소식이 없는 실행은 배포를 만들지 않습니다.

cron은 기본 브랜치(main)에서만 돌기 때문에 이 파일들은 main에 있어야 합니다.
두 워크플로는 `babdoduk-content-refresh` concurrency group을 공유해서 동시에 푸시하지 않습니다.
공식 action 은 Node 24 로 도는 `actions/checkout@v7`, `actions/setup-python@v7` 을 씁니다(2026-09 갱신).

`workflow_dispatch` 의 mode 는 다섯 가지입니다. `check`(기본값, 서비스 연결 확인), `dry-run`(수집만 하고
DB·AI·파일 쓰기 없음), `review-report`(리뷰 대기 건수만 로그에 표시)는 발행하지 않고, `export-only` 와 `full` 만
`data/ggongbab/` 을 lab·main 에 푸시할 수 있습니다. 실행 전에 mode 가 쓰는 secret 이 있는지(값이 아니라 있음/없음만)
확인하고, 없으면 실패합니다. `export-only`/`full` 에서 내보낼 것이 없으면(종료 코드 2) 이전 `latest.json` 을
그대로 두고 경고를 남긴 채 성공으로 끝냅니다.

필요한 secret: `DOORAY_API_TOKEN`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `OPENAI_API_KEY`.
`SUPABASE_SERVICE_ROLE_KEY` 는 `SUPABASE_SECRET_KEY` 가 비었을 때만 읽는 legacy 이름입니다.

변수(secret 아님): `GGONGBAB_AI_MODEL`(기본 `gpt-5.6-luna`), `GGONGBAB_AI_BACKUP_MODEL`(기본 `gpt-6-luna`,
기본 모델이 사라졌을 때만), `GGONGBAB_AI_FALLBACK_MODEL`.
마지막 것은 **기본이 비어 있어** cron은 Luna 단독으로 돕니다. 운영자가 GitHub variable을 직접
설정했을 때만 fallback이 켜집니다 (§3).

---

## 11. 브랜치와 배포 — lab 먼저 (필수)

저장소는 하나이고 브랜치로 나눕니다. **폴더를 복사해 프로젝트를 나누지 않습니다.**

| 브랜치 | 용도 | Vercel 프로젝트 |
|--------|------|-----------------|
| `main` | 방문자용 본편 (production) | `babdoduk` → https://www.babdodukms.com |
| `lab` | 스테이징: 본편 기준선 + 의도된 lab 전용 실험 | `babdoduk-lab` → https://babdoduk-lab.vercel.app |

**제품·UI·프런트엔드·문구·내비·반응형 변경은 반드시 lab 을 거쳐 본편에 갑니다**(`AGENTS.md` “Lab-first lifecycle”).

1. 최신 `origin/lab` 에서 작업 브랜치와 worktree 를 만든다.
2. 작업 브랜치를 `lab` 에 통합한다.
3. 그 lab 커밋의 `Vercel – babdoduk-lab` 배포가 성공할 때까지 기다린다.
4. https://babdoduk-lab.vercel.app 에서 한·영, 데스크톱·모바일로 확인한다.
5. 소유자가 lab 에 배포된 결과를 승인한다(로컬 테스트 통과는 승인이 아님).
6. 최신 `origin/main` 에서 release 브랜치를 만들고 **승인된 커밋만** `git cherry-pick -x` 로 옮긴다. lab 전체를 main 에 merge 하지 않는다.
7. 게이트를 다시 돌리고 `main` 에 일반 push → production 확인.
8. **back-sync:** 본편에 들어간 커밋을 곧바로 `lab` 에 다시 합치고 babdoduk-lab 배포를 확인한다. lab 이 본편보다 뒤처진 채로 두지 않는다.

본편이 목적지라는 것만으로 `main` 에서 시작하지 않습니다. “사이트 업데이트”, “production 반영”, “릴리스 준비”, “고쳐서 배포” 는 모두
일반 릴리스입니다. `main` 에서 바로 시작하는 것은 소유자가 명시적으로 lab 우회를 허락한 긴급 hotfix·`main` 에서만 가능한 인프라 복구·저장소
긴급 수정, 그리고 생성 데이터 bot 뿐이며, 그때도 같은 작업 안에서 lab 으로 back-sync 합니다.

lab 이 본편을 따라잡았는지 확인(출력이 없어야 함):

```powershell
git fetch origin --prune
git log --format='%h %an %s' origin/lab..origin/main | Select-String -NotMatch 'babdoduk-content-bot'
```

**배포는 Vercel Git 연동만 씁니다.** push 가 곧 배포이며, production 반영에 Vercel CLI(`vercel --prod`)를 쓰지 않습니다.
`git push --force`, `git reset --hard` 후 main 덮어쓰기, main ref 직접 갱신은 하지 않습니다.

명령과 절차: `docs/DEPLOYMENT_AND_BRANCHES.md`, `.claude/skills/release-babdoduk`. 점검표: `docs/BRANCH_MERGE_CHECKLIST.md`.
끝난 브랜치·worktree·태그 정리: `docs/REPOSITORY_HYGIENE.md`.

---

## 12. 보안 원칙

- 토큰·키를 소스에 하드코딩하지 않습니다. `.env` 와 GitHub secrets로만 다룹니다.
- KAIST 비밀번호를 저장하지 않습니다. 세션 쿠키·브라우저 프로필·스크린샷을 커밋하지 않습니다.
- 메일 원문을 그대로 모델에 보내지 않습니다. 보내기 전에 개인정보를 제거합니다.
- 로그에 메일 제목·메일 id·`external_id`·발신자 주소·본문·요청 payload를 출력하지 않습니다.
  실패는 범주와 개수로만 보고합니다.
- `.local/` 는 전부 gitignore 대상입니다. 계약 파일·미리보기·스크린샷이 여기 모입니다.

---

## 13. 스크립트 요약

| 파일 | 설명 |
|------|------|
| `scripts/dooray_web_agent.py` | 메일 수집 에이전트 (§5) |
| `scripts/portal_web_agent.py` | Portal 로컬 에이전트 (SSO · 관찰 · 수집 큐) |
| `scripts/refresh_ggongbab.py` | 파이프라인 실행·내보내기·검토 리포트 |
| `scripts/check_ggongbab_ui.py` | UI 좌표·보안 검사, 로컬 서버 (§8) |
| `scripts/check_site_ui.py` | 전체 공개 HTML의 로컬 scrollbar·overflow·nav 회귀 검사, 공통 chrome 가디언·시각 기준 (`docs/VISUAL_BASELINES.md`). `--chrome-only` 는 CI `ui-guardian` 이 쓰는 가디언+시각 비교만 실행 |
| `scripts/sync_site_chrome.py` | `shared/nav.html`·`shared/footer.html` 을 모든 페이지에 정적으로 복사하고, 각 페이지의 번역 표를 `i18n/ko.json`·`en.json`(페이지가 쓰는 키 묶음)과 공통 라벨(`data/content/labels.json`), 소식·역사(`data/content/events.json`·`history.json`)로 다시 쓰고 바로 뒤에 `js/site.js`(언어 전환·스크롤·더보기 메뉴)를 붙임. 공통 라벨은 스크립트의 `// @labels:` 블록에도, 소식·역사는 `event.html`·`history.html` 의 행에도 씀. `--check` 는 어긋나면 실패 (CI `ui-guardian`) |
| `scripts/check_real_fonts.py` | 실제 웹 폰트로 공개 페이지 가로 넘침 확인 (네트워크, PASS/FAIL/SKIP) |
| `scripts/validate_content.py` | 생성 JSON 스키마 검증 |
| `scripts/publish_generated.py` | 생성 데이터만 lab·main에 푸시 |
| `scripts/refresh_magazine.py` · `refresh_kaist_menu.py` | 매거진·학식 데이터 |
| `scripts/check_source.py` | 매거진 자료원 검사: 등록 규칙, robots.txt, 피드 한 번 읽기, 갈래별 수율 (네트워크, 아무것도 쓰지 않음) |
| `scripts/run_ggongbab_agent.cmd` | 작업 스케줄러 진입점 |

---

## 14. 문서

| 문서 | 내용 |
|------|------|
| `docs/GGONGBAB_PAGE.md` | 꽁밥 페이지 운영 규칙 |
| `docs/GGONGBAB_PREVIEW.md` | 미리보기·fixture 모드 |
| `AGENTS.md` | 작업 규칙·Git / Multi-Agent Session Protocol |
| `PRD.md` · `DESIGN_SYSTEM.md` · `ARCHITECTURE.md` | 제품 요구·디자인 계약·구현 경계 |
| `docs/DEPLOYMENT_AND_BRANCHES.md` | 배포·브랜치 |
| `docs/BRANCH_MERGE_CHECKLIST.md` | merge 전 점검 |
| `docs/REPOSITORY_HYGIENE.md` | 브랜치·worktree·stash·태그 정리 |
| `docs/VISUAL_BASELINES.md` | 공통 내비·푸터 시각 기준 이미지와 승인 절차 |
| `docs/EVENT_DETAIL_FIELDS.md` | 이벤트 상세 필드 |
| `docs/HOME_CALENDAR.md` | 홈 꽁밥 달력(표시·기본 선택·데이터 규칙, 선착순 공개 계약 대기) |
| `docs/KAIST_MENU.md` | 이번 주 학식 수집·파일·화면 규칙 |
| `docs/INSTAGRAM_SOURCES.md` | 학부 인스타그램 계정 조사: 22개 학과·학생 단체별 계정, API 조회 결과, 미확인·제외 계정(2026-10-29 확인), 공식 API 비교 |
| `docs/INSTAGRAM_RADAR.md` | 인스타 레이더(lab 전용): Business Discovery 수집, 판정, 텔레그램 확인, 두레이 수집함으로 넘기기 |
| `docs/GGONGBAB_TIPS.md` | 꽁밥 제보 게시판: 제보·사진을 받는 함수와 비공개 버킷, 남용 제한, 확인된 제보만 싣는 게시판, 적용 순서 |
| `docs/CARDNEWS.md` | 주간 꽁밥 카드뉴스(lab 전용): 카드 규칙, 그리는 스크립트와 `data/cardnews/`, 시안 페이지, 텔레그램·인스타 다음 단계 |
| `docs/PANEL.md` | 가상 평가단(lab 전용): 디자이너·개발자·문구 담당·창업가·비판자 에이전트, 촬영·평가·게시 순서, `panel.html` |
| `docs/BOBYAK.md` | 밥약 메이커(lab 전용, 2.0 3단계): 뽑기·카드·먹킷리스트·정산 규칙, `data/places/` 계약, 공공데이터 이용 조건, 운영자 승인 절차, 제보 마이그레이션 012(초안) |
| `docs/OPS_AGENT.md` | 운영 자동 점검(lab 전용): 소유자의 텔레그램 메시지를 인스타 레이더의 분류 모델이 운영 상태와 함께 읽고 답한다. 허용된 조치(재시작·메일 다시 읽기)만 실행하고 잠금 해제는 버튼으로 묻는다 |
| `docs/MAGAZINE_DISCOVERY.md` | 매거진 수집·선정·발행 |
| `docs/MAGAZINE_SOURCES.md` | 매거진 자료원 기준: 무엇을 모으고 보여 주는지, 제안·빠지기 |
| `CONTRIBUTING.md` | 기여 안내(자료원 제안, `scripts/check_source.py`) |
| `docs/CAMPUS_FOOD_NEWS.md` | 먹거리 소식(꽁밥과 분리된 뉴스) |
| `docs/PICK.md` | 오늘 뭐 먹지: 메뉴 뽑기(캡슐 기계) |
| `docs/PICK_STATS.md` | 오늘 뭐 먹지: 모두의 취향(👍·다시 뽑기 합계, lab 전용, 마이그레이션 010) |
| `docs/USAGE_STATS.md` | 방문 수(한 시간 단위 페이지 연 횟수, 마이그레이션 018, `api/visit.js`)와 이용 통계 보고서(`scripts/usage_stats.py`) |
| `docs/CAMPUS_MAP.md` | 3D 캠퍼스 지도(홈, 2026-11-05 main): 결정, 단계, 건물 표와 행사 위치 찾기 |
| `docs/PUBLIC_EXPOSURE.md` | 공개 범위와 권리 표시: LICENSE, 데이터 허용 사이트, robots.txt, 공개 칸 |
| `docs/GGONGBAB_DISCOVERY.md` | 꽁밥 레이더·근거·평가 |
| `docs/GGONGBAB_TRIGGER.md` | 저지연 새로고침 트리거(Option A, 미활성) |

lab 브랜치 전용 문서(main 미반영): `GGONGBAB_PUBLIC_FEED.md`(공개 projection),
`GGONGBAB_REALTIME.md`(브라우저 Realtime), `PORTAL_LIST_POLLER.md`(Portal LIST poller),
`GGONGBAB_RESIDENT_OPS.md`(운영 PC 상주 worker, 2026-10-17부터 리눅스), `INSTAGRAM_RADAR.md`(인스타 레이더),
`GGONGBAB_ALERTS.md`(운영 알림), `PORTAL_EASY_LOGIN_ASSIST.md`(간편 로그인 도움), `INSTAGRAM_SOURCES.md`(인스타 계정 목록),
`WORLDCUP_STATS.md`(월드컵 모두의 랭킹), `PICK_STATS.md`(오늘 뭐 먹지 모두의 취향), `OPS_AGENT.md`(운영 자동 점검), `CARDNEWS.md`(주간 꽁밥 카드뉴스), `BOBYAK.md`(밥약 메이커). 해당 기능이 main에 승격될 때 함께 옮깁니다.

## 15. 라이선스

- **권리 고지:** 2026-11-04부터 코드·문서·디자인·글과 사이트가 공개하는 데이터는 모두 권리가 보호됩니다
  (All rights reserved, [LICENSE](../LICENSE)). 그 전 커밋은 MIT 고지로 공개됐습니다. 공개 범위는 `docs/PUBLIC_EXPOSURE.md`.
- **매거진 자료원 등록부** `scripts/discovery/sources.json`: [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)입니다.
  누구나 출처 표시 없이 다시 쓸 수 있습니다.
- **라이선스가 주어지지 않는 것:** 다음은 각 권리자에게 있습니다.
  - 밥도둑 이름과 로고
  - `images/`의 이미지·캐릭터·사진 (예: 카카오 캐릭터)
  - 생성 데이터 `data/`·`research/`. 학식 메뉴는 KAIST의 것이고, 매거진의 제목과 문장은 각 발행처의 것입니다.
    밥도둑은 링크와 한 문장만 싣습니다.
  - 다른 곳에서 가져온 글꼴·라이브러리. 각자의 라이선스를 따릅니다.

기여 조건은 `CONTRIBUTING.md` 에 있습니다(코드·글 기여는 밥도둑에서 쓸 수 있는 이용 허락, 자료원 등록부는 CC0).

# 오늘 뭐 먹지 (메뉴 뽑기)

소유자 결정:
- 2026-11-04: "메뉴 고르기 할때 그거를 우리 월드컵때 했던 뽑기 룰렛 같은거 … 거기서 선정해주는게 어때?", "배달의 민족 앱 or 카이스트 학식에서 학생들이 고르도록 유도", "밥도둑 매거진을 더보기로 넣고, 오늘 뭐 먹지를 위로 올리자."
- 2026-11-05: "일단 이 룰렛은 폐기해줘. … 월드컵 때 썼던 모션 … 그거 쓰려고 하는거거든?", "이거 너무 복잡해. 사람들이 선택하는거 귀찮으니까 룰렛 돌리는거 아니야." 그래서 슬롯 룰렛과 세 단계 선택(어디서 먹을까 → 종류 타일 → 슬롯)을 없애고, 먹방 월드컵의 시작 뽑기 기계(`js/worldcup.js` showGacha)를 버튼 하나로 쓴다.

- 상단 메뉴: Babdoduk + 인스타그램 로고(2026-11-05) | 오늘의 꽁밥 | **오늘 뭐 먹지** | 소식·이벤트 | 더보기(밥도둑 매거진, 역사, 꽁밥 제보, 맛집 지도).
- 페이지: `choose.html`(추천기는 이것 하나). 홈의 "메뉴 뽑기"(2026-11-05까지 "메뉴 고르기(룰렛)")와 꽁밥 페이지의 링크가 여기로 온다. 옛 `mukbang.html#what` 은 여기로 이동하고, 매거진의 그 자리에는 이 페이지로 가는 카드가 있다.

## 흐름 (`js/pick.js`, `css/pick.css`)

1. **Idle view.** The single draw button sits under the original Babdoduk tabletop dispenser. The stage paints the Blender poster first and swaps in a lit WebGL model as soon as it renders.
2. **Draw.** The WebGL model plays Blender's crank, chamber and outlet animation. The web capsule rises from the outlet and its two shells part, revealing the dish photo or an emoji. The result card opens under the button and receives keyboard focus. Pressing the button again during the draw reveals the result immediately. Reduced motion, forced colors and missing Web Animations reveal it directly. A failed model request, missing WebGL or lost graphics context leaves the Blender poster in place. The machine is decorative (`aria-hidden`).
3. **Draw pools.** Cafeteria and campus restaurants retain a combined 70% share. The remaining 30% draws a nearby restaurant dish when that menu file is available. With cafeteria and campus dishes present, their shares are 20% and 50%. If the cafeteria pool is empty, campus restaurants take the full 70%. Available pools cover missing data (`BabdodukPick.draw`).
   - 학식: 오늘 날짜의 `data/kaist-menu/` 에서 본원 식당(건물 번호 E·W·N·S)의 끼니 중 아직 끝나지 않은 것(적힌 시간, 없으면 아침 9:30·점심 13:30·저녁 19:00) 하나. 카드: 🍱 학식 · 끼니, 식당, 메뉴(알레르기 번호와 칼로리 줄은 빼고), 시간·가격·건물, "학식 전체 보기"(`ggongbab.html#menu`).
   - **Nearby restaurant.** Draw a branch uniformly, then one of its listed dishes uniformly. The card shows the original dish and restaurant names, branch address, listed price, and source date. The Naver Map link searches by restaurant name. A disclosure shows other listed dishes from the same branch. The price reflects the dated source and can change before a visit. Nearby restaurant picks do not send taste votes.
   - **Fallback menu idea.** When the nearby menu file cannot supply a dish, use the food dictionary (`data/foods/`) with the existing category, photos and popularity rules. `kindOf` uses the dictionary's dining-mode and cuisine fields. `scripts/sync_site_chrome.py` creates the photo attribution in `js/pick-photos.js` from the World Cup's photo data. The card labels the dish as an idea and provides its photo credit when available.
   - 교내 식당: 소유자가 제공한 키오스크 사진 전사 엑셀의 10개 매장·454개 항목을 `data/foods/campus-kiosk.json`에 보존한다. 단독 음료는 원본에서 제외됐고 음료가 포함된 세트는 그대로 한 메뉴다. 공기밥·소스·토핑·곁들임·디저트 등 단독 식사로 보기 어려운 64개는 보존하되 `drawable: false`로 뽑지 않는다(소유자 2026-11-10). 샌드위치·김밥·미니 덮밥처럼 한 끼로 먹을 수 있는 메뉴는 남긴다. 식당을 먼저 균등하게 고른 뒤 그 식당의 메뉴를 고르므로 메뉴가 많은 매장이 과도하게 나오지 않는다. 촬영 날짜와 현재 영업·판매 여부는 확인되지 않았다. 사진상 품절은 당시 상태이므로 현재 품절로 단정하지 않는다. 카드에는 원본 메뉴명·식당·사진에 적힌 가격(미상은 생략), 매장 확인 안내를 표시한다. 한글 원문을 그대로 유지하며, 영어 화면은 안내를 영어로 표시한다. 이 메뉴의 취향 투표는 수집하지 않는다.
4. **Source.** `data/foods/nearby-menus.json` is a curated subset of 18 restaurants and 40 dishes from the September 30, 2026 file. It covers selected KAIST-area neighborhoods including Eoeun, Gung and Sinseong. To refresh it, download a dated file, choose branches with useful meals in the relevant neighborhoods, preserve exact names, addresses and numeric menu-price pairs, and update `source.asOf` to the file's reference date. The picker reads the static snapshot. [Ministry of the Interior and Safety affordable restaurants file](https://www.data.go.kr/data/3045247/fileData.do).
5. **모두의 취향**(lab 전용, 2026-11-05 방법 A): 메뉴 사전 결과 카드의 "👍 이거 먹을래요"와 👍 없이 누른 "다시 뽑기"를 메뉴별 합계로만 모아 무게(인기도 × 취향)에 반영한다. 자세한 것은 [docs/PICK_STATS.md](PICK_STATS.md).
6. 효과음: 손잡이 틱·캡슐 띵, 기본 꺼짐, 선택은 `localStorage` 의 `babdoduk-pick-sound`.
7. 언어를 바꾸면 버튼과 결과 카드가 그 언어로 다시 쓰인다(초점·스크롤은 그대로).

`js/eat-slot.js`(슬롯 릴)는 이 페이지에서 더 쓰지 않는다. 메뉴 사전 종류 이름(`data/content/labels.json` → `// @labels:` 블록)의 동기화 대상이라 파일은 남아 있고, 정리는 따로 한다.

## Blender source and web assets

The model, materials, studio camera and animation are authored in `scripts/build_pick_machine.py`.
From the repository root, run this command with Blender 4.5 LTS. It writes the editable scene to
`.local/pick-machine.blend` and the deployed model and poster to `images/pick/`.

```bash
blender --background --factory-startup --threads 8 --python-exit-code 1 --python scripts/build_pick_machine.py
```

`js/pick-machine.js` uses the site's vendored Three.js and the exported glTF animation. It draws
frames during the draw or when the stage size changes. The stage runs the capsule and result flow
in `js/pick.js`.

## 검사

- `tests/test_pick.py`: 실제 메뉴 사전으로 배달 종류 분류(종류마다 3개 이상, 메뉴마다 한 종류, 치킨버거는 버거), 영업 중인 본원 끼니, 메뉴 줄 정리, 뽑기 비율(학식 몫, 인기도 가중, 학식·배달 한쪽만 있을 때), `js/pick-photos.js` 가 월드컵 사진 출처와 같고 뽑힐 수 있는 사진 메뉴를 모두 담으며 썸네일이 있음.
- `scripts/check_site_ui.py` `pick_tools` uses a fixed clock, fixture menus and a fixed draw value. It checks cafeteria details, the nearby branch/address/price and keyboard-operated menu disclosure, Korean and English, the photo-backed fallback when the nearby file fails, focus and announcements, motion and quick reveal, the one-button flow, and 360 px overflow. `magazine_tools` checks the magazine's link and the old `#what` route.

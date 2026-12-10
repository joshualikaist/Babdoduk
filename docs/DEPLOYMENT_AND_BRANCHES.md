# 배포·브랜치: 저장소 하나 — `main`(공개) + `lab`(스테이징)

이 프로젝트는 **저장소(폴더)는 하나**만 두고, **브랜치 두 개**로 공개용과 스테이징을 나눕니다.
별도 폴더를 복사해 “프로젝트 두 개”를 만들지 않습니다. 규칙 전문은 `AGENTS.md`(“Lab-first lifecycle”),
절차는 `.claude/skills/release-babdoduk`, merge 전후 점검은 **`BRANCH_MERGE_CHECKLIST.md`** 입니다.
끝난 브랜치·worktree·태그 정리는 **`REPOSITORY_HYGIENE.md`** 를 따릅니다.

---

## 1. 브랜치 역할 (고정)

| 브랜치 | 역할 | Vercel |
|--------|------|--------|
| **`main`** | production. 방문자가 보는 본편 | `babdoduk` → https://www.babdodukms.com |
| **`lab`** | 스테이징 = **본편 기준선 + 의도된 lab 전용 실험**(Realtime·공개 projection·Portal LIST poller·Windows worker 등) | `babdoduk-lab` → https://babdoduk-lab.vercel.app |

`lab` 은 본편의 미리보기입니다. 그래서 **lab 은 본편보다 뒤처지면 안 됩니다.** 본편에 있는 소스 커밋이 lab 에 없으면
babdoduk-lab 은 더 이상 production 을 미리 보여 주지 못합니다(2026-09 에 실제로 일어난 실패: 본편만 갱신되고
lab 의 `mukbang.html` 이 옛 화면에 머물렀음).

---

## 2. 제품 변경의 순서 (lab 먼저 — 필수)

제품·UI·프런트엔드·문구·내비·페이지 디자인·반응형 수정과, 제품 동작에 딸린 문서는 **반드시** 이 순서를 따릅니다.

1. **작업:** 최신 `origin/lab` 에서 `agent/<tool>/<task>` 브랜치와 전용 worktree 를 만든다.
2. **lab 통합:** 작업 브랜치를 `lab` 에 합친다(그 자체로 승인이 필요한 단계).
3. **lab 배포:** 그 `lab` 커밋의 `Vercel – babdoduk-lab` 상태가 성공할 때까지 기다린다.
4. **lab 확인:** https://babdoduk-lab.vercel.app 에서 한·영, 1440·390·360 등으로 화면과 동작을 확인한다.
5. **소유자 승인:** lab 에 배포된 결과를 소유자가 승인한다. 로컬 테스트 통과는 승인이 아니다.
6. **release 후보:** 최신 `origin/main` 에서 release 브랜치를 만들고, 승인된 **정확한 커밋만** `git cherry-pick -x` 로 옮긴다.
   lab 전체를 main 에 merge 하지 않는다. lab 에는 본편에 갈 준비가 안 된 실험도 있다.
7. **본편:** 그 후보에서 게이트를 다시 돌리고, `main` 에 일반 push(강제 push 금지) → production 확인.
8. **back-sync:** 방금 본편에 들어간 커밋을 `lab` 에 다시 합친다(최신 `origin/main` 을 `lab` 에 일반 merge,
   lab 전용 실험은 유지). babdoduk-lab 배포까지 확인해야 릴리스가 끝난 것이다.

**본편이 목적지라는 것만으로 `main` 에서 시작하지 않습니다.** “사이트 업데이트”, “production 반영”, “릴리스 준비”,
“고쳐서 배포” 는 모두 일반 릴리스이며 lab 을 거칩니다. `main` 에서 바로 시작해도 되는 것은 다음뿐이고,
그때도 같은 작업 안에서 `lab` 으로 back-sync 합니다.

- 소유자가 lab 우회를 **명시적으로** 허락한 긴급 production hotfix
- 생성 데이터 bot 발행(`babdoduk-content-bot`, 7절)
- 소유자가 **명시적으로** 허락한 production 인프라 복구(예: `main` 에서만 도는 workflow)
- 소유자가 lab 을 우회하라고 **명시적으로** 말한 저장소 긴급 수정

---

## 3. 명령 (PowerShell 예시)

**작업 시작 — 항상 최신 `origin/lab` 에서:**

```powershell
git fetch origin --prune
git worktree add --no-track -b agent/claude/<task> ..\Babdoduk-wt\<task> origin/lab
```

**lab 이 본편을 따라잡았는지(드리프트) 확인 — 출력이 없어야 한다:**

```powershell
git log --format='%h %an %s' origin/lab..origin/main | Select-String -NotMatch 'babdoduk-content-bot'
```

**lab 통합(승인된 단계):** 최신 `origin/lab` 에서 만든 임시 worktree 에 작업 브랜치를 일반 merge 하고, 게이트를 돌린 뒤
`git push origin HEAD:lab`(일반 push). 그 커밋의 babdoduk-lab 배포가 성공할 때까지 기다린다.

**본편 반영(lab 에서 승인된 뒤):**

```powershell
git fetch origin --prune
git worktree add --no-track -b release/<name> ..\Babdoduk-wt\release-<name> origin/main
git -C ..\Babdoduk-wt\release-<name> cherry-pick -x <승인된 커밋...>   # lab 에 있고 승인된 것만
# 게이트 → release 브랜치 push → 최신 main 위 통합 후보에서 게이트 재실행 → 일반 push → production 확인
```

**back-sync(본편 반영 직후, 필수):**

```powershell
git fetch origin --prune
git worktree add --no-track -b agent/claude/back-sync-<name> ..\Babdoduk-wt\back-sync-<name> origin/lab
git -C ..\Babdoduk-wt\back-sync-<name> merge --no-ff origin/main   # 충돌은 파일별로, lab 전용 실험 유지
# 게이트 → git push origin HEAD:lab (일반 push) → babdoduk-lab 배포 확인 → 드리프트 확인이 비어 있을 것
```

`git merge lab` 을 main 에서 실행하는 “lab 전체 승격”은 기본 절차가 아닙니다. lab 전체 차이를 검토하고 소유자가
그 승격을 따로 승인한 경우에만 고려합니다. `git push --force`, `git reset --hard`, main ref 직접 갱신은 하지 않습니다.

---

## 4. Vercel (프로젝트 두 개로 비교)

이 저장소는 **Vercel 프로젝트를 둘** 둡니다. 브랜치 `main`/`lab`과 짝을 맞춥니다.

| Vercel 프로젝트 | URL | 용도 |
|-----------------|-----|------|
| **`babdoduk`** | https://www.babdodukms.com | **공개(배포)** — `main` 내용 |
| **`babdoduk-lab`** | https://babdoduk-lab.vercel.app | **실험** — `lab`에서 먼저 확인 |

### 배포는 Git 연동으로만 합니다

- **`babdoduk`**: Production Branch = **`main`**
- **`babdoduk-lab`**: Production Branch = **`lab`**
- GitHub 배포 기록 기준(2026-09-23 확인, 2026-09 릴리스에서도 같은 동작)으로 `main` push는 `babdoduk` Production
  배포를, `lab` push는 `babdoduk-lab` Production 배포를 만들고, 두 프로젝트가 서로의 브랜치를 Preview로 빌드합니다.
- 그래서 **검증을 마친 정확한 병합 결과를 `main` 에 일반 push 하는 것이 곧 production 배포**입니다(2절 절차).
  배포 결과는 그 커밋의 `Vercel – babdoduk` 상태로 확인합니다.

```powershell
gh api repos/joshualikaist/Babdoduk/commits/<sha>/status --jq '.statuses[] | [.context, .state, .description] | @tsv'
```

**Vercel CLI로 배포하지 않습니다.** `vercel --prod`(또는 `vercel deploy --prod`)는 검증되지 않은 작업 폴더를
그대로 공개 URL에 올릴 수 있고, Git 기록에 없는 배포를 만듭니다. 이전 판의 “CLI로 올릴 때” 절차는 폐기했습니다.
`.claude/settings.json` 과 `.claude/hooks/git_guard.py` 도 이 명령을 막습니다. Vercel 프로젝트 설정 자체는
이 문서가 바꾸지 않으며, 설정 변경은 소유자가 Vercel 대시보드에서 합니다.

### 무엇이 서빙되는가 (2026-10-12)

- **`.vercelignore`**: 사이트 자원(페이지, `css/`, `js/`, `images/`, `data/`, `manifest.json`)만 배포합니다. 코드·테스트·문서
  (`scripts/`, `tests/`, `docs/`, `*.md`), 사람이 쓰는 입력(`inputs/`), 페이지에 미리 써 넣는 공통 라벨·소식·역사(`data/content/`),
  작업 기록(`research/`), 도구 설정(`.claude/`, `.github/`, `.cursor/`)은 두 프로젝트 모두 배포하지 않습니다.
  그 전에는 production 이 `scripts/`, `.claude/settings.json`, `data/ggongbab/manual.json` 까지 서빙했습니다.
- **`vercel.json`**: 실험 페이지(`lab.html`, `lab-ggongbab.html`, `food.html`, 카드뉴스 `cardnews.html`, 가상 평가단 `panel.html`, 밥약 메이커 `bobyak.html`)와 그 데이터
  (`data/food-log.json`, `data/cardnews/`, `data/panel/`, `data/places/`)는 babdoduk-lab.vercel.app 이 아닌 모든 주소에서 404 입니다(규칙에 남은
  `calendar.ics` 는 2026-11-13 에 지운 파일입니다). 두 브랜치가 같은 파일을 갖고 있어도
  production 은 서빙하지 않으므로, 릴리스·back-sync 때 따로 지우거나 되살릴 파일이 없습니다. 고유 배포 URL
  (`babdoduk-<hash>-….vercel.app`)은 Vercel 로그인 뒤에 있어서, production 쪽 404 는 릴리스 뒤 www.babdodukms.com 에서 확인합니다.

---

### 응답 보안과 파일 보관 (2026-11-13)

`vercel.json`의 응답 설정은 모든 경로(자료·달력 함수·오류 응답 포함)에 파일 형식 추측 금지,
다른 사이트로 넘어갈 때 출처 주소 제한, 같은 사이트에서만 화면 안에 넣기, 쓰지 않는 카메라·마이크·위치·결제·외부 장치 기능 끄기를 적용한다.
페이지에는 추가로 `Content-Security-Policy`를 적용한다. 주소 기준은 같은 사이트이며,
외부 실행 파일은 기존 무결성 검사값이 있는 수파베이스·카카오의 정확한 버전 주소만 허용한다.
구글 글꼴 주소와 글꼴 설정은 바꾸지 않는다. 페이지 안 번역표와 기존 스타일 때문에 `'unsafe-inline'`을 유지하며,
지도 압축 해제에 필요한 `'wasm-unsafe-eval'`과 `blob:` 작업자만 허용한다. 일반 `'unsafe-eval'`은 허용하지 않는다.
매거진 사진은 매일 달라지는 원문 사이트에서 오므로 안전한 연결의 사진(`img-src https:`)을 허용한다.
이 예외로 외부 실행 파일이나 외부 서버 연결이 허용되는 것은 아니다.
자료 서버는 현재 공개 수파베이스 주소와 실험 사이트의 실시간 연결 주소,
카카오 공유 검증 서버만 허용한다. 카카오 공유의 창·앱 연결과 전송 대상도 별도로 명시한다.

파일을 오래 보관하는 범위는 다음과 같다.

| 대상 | 응답 설정 |
|---|---|
| 페이지·자료 파일·내용 표시가 없는 실행 파일과 스타일 | `public, max-age=0, must-revalidate` |
| 내용 표시 `?v=<10자리 16진수>`가 붙은 실행 파일·스타일 | `public, max-age=31536000, immutable` |
| 버전 폴더 `js/vendor/three-0.186.1/` | `public, max-age=31536000, immutable` |
| `/sw.js` | 기존 `no-cache` 유지 |
| 개인 달력 응답 | 함수의 기존 `private, no-store` 유지 |

`python scripts/sync_site_chrome.py`가 실행 파일·스타일 내용의 `sha256` 앞 10자리를 주소에 붙인다.
지도처럼 모듈을 이어 읽는 경우에는 안쪽 모듈부터 계산해 가져오는 모듈과 페이지의 주소도 바꾼다.
`--check`는 빠지거나 낡은 표시를 거부한다. 외부 실행 파일의 무결성 검사와 개인 달력 함수의
`includeFiles`는 그대로이며, 달력 함수가 읽는 파일 이름에는 내용 표시를 붙이지 않는다.

`tests/test_deploy_config.py`가 응답 범위·허용 대상·보관 기간을 검사한다.
`scripts/check_site_ui.py`의 `security-policy` 묶음은 같은 설정을 실제 응답 머리말로 넣어
모든 공개 페이지를 두 언어와 1440·390·360 너비로 열고, 지도 압축 해제까지 확인한다.
실제 계정·자료 서버 요청은 차단하고, 보안 설정 때문에 막힌 요청은 별도로 기록해 하나라도 있으면 실패한다.
금지된 외부 실행 파일을 넣어 기록 장치가 작동하는지도 확인한다.
실험 사이트 배포 뒤에는 휴대폰·컴퓨터에서 로그인·별 저장·알림·메뉴 뽑기·지도·매거진을 다시 확인한다.
문제가 생기면 응답 설정을 넣은 변경만 되돌리고, 검사나 화면 기준 사진은 약화하지 않는다.

설정 근거: [배포 설정 공식 문서](https://vercel.com/docs/project-configuration/vercel-json),
[화면 보안 정책 설명](https://developer.mozilla.org/ko/docs/Web/HTTP/Guides/CSP),
[지도 압축 실행 허용의 범위](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src).

## 5. 다른 호스팅 (참고)

- **GitHub Pages / Netlify** … 게시 브랜치를 **`main`** 으로 두고, 실험은 다른 브랜치 + 프리뷰로 검증하는 패턴이 동일합니다.

---

## 6. 정리

- **한 저장소**, **`main` + `lab`(또는 기존 실험 브랜치)** 로 나눈다.
- **매번:** 실험은 `lab`에서, 공개 반영은 승인된 diff와 보호 영역을 검토한 뒤 진행.
- **파일 단위 복사 폴더 두 개**는 필수 아님 — Git 브랜치와 merge로 동일 목적을 달성한다.

---

## 7. 매일 생성되는 콘텐츠 (매거진 · 학식)

기능 코드와 생성된 JSON은 따로 움직인다.

| 경로 | 시각 (KST) | 브랜치 |
|------|------------|--------|
| `data/magazine/` | 매일 10:07 예약, 예비 10:53·12:23·16:17 (예약 실행은 오늘 호가 아직 없을 때만 만든다). 2026-10-12까지의 10:00 예약은 GitHub 사정으로 몇 시간 늦거나 빠졌다(10-09~11 측정 15:30~16:00, 10-12 15:44) | lab **과** main에 같은 JSON만 푸시 |
| `data/kaist-menu/` | 05:47, 10:07, 10:53, 12:23, 16:17 | 동일 |
| `data/ggongbab/latest.json` | 30분마다 예약, 매시 7분·37분 (실제로는 GitHub 가 하루 6회 안팎, 몇 시간 간격으로만 실행 — 2026-09-28 측정, `docs/GGONGBAB_TRIGGER.md`) | 동일 (`.github/workflows/ggongbab-refresh.yml`, `python scripts/refresh_ggongbab.py`). `manual.json` 은 손으로 쓰는 입력이라 복사 대상이 아니다. 행사 내용이 같고 `generatedAt` 만 바뀌면 커밋하지 않는다. 2026-09-25 YAML 오류 복구, 2026-09-26 예약 재활성화 |

- 워크플로: `.github/workflows/magazine-daily.yml` (concurrency `babdoduk-content-refresh`)
- 생성: `python scripts/refresh_magazine.py`, `python scripts/refresh_kaist_menu.py`
- 검증: `python scripts/validate_content.py` — 실패하면 프로덕션 데이터는 그대로 둔다
- 배포: `python scripts/publish_generated.py` 가 워크트리로 `origin/lab`, `origin/main`에 **허용 경로만** 복사한다. `git merge lab` 을 쓰지 않는다
- YouTube 소스 5개는 2026-10-12부터 꺼져 있다(운영 PC 사이드카가 9/29 이후 입력을 보내지 않음). 화면의 가로 매거진 레일은 제거되었다
- 꽁밥 파이프라인(Dooray → OpenAI → Supabase → JSON)은 `docs/GGONGBAB_PAGE.md` 참고. 과거 메일 일괄 수집은 같은 문서 16절(메일함 backfill, 수동 1회 실행이며 cron 대상이 아님). Secrets: `DOORAY_API_TOKEN`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`(옛 이름 `SUPABASE_SERVICE_ROLE_KEY` 는 fallback), `OPENAI_API_KEY`
- 이 액션은 기능 HTML/JS를 main에 실어 보내지 않는다. 슬롯·학식 UI 같은 코드는 기존처럼 lab에서 시험한 뒤 공개 반영할 때만 `main`에 merge한다

## Release record: 2026-12-11 — retired address

- Production release: `1f37d8d269cb93ea93a360fcd15ec235929d577d`, approved by the owner with “반영해줘.”
- The release promotes the approved address cleanup and overview update from `587227b9`, plus the already-deployed lab host-removal changes from `86739211` and `3ffb2958`. It preserves the latest generated-data publication.
- Active visit, authentication, calendar and push host lists use the current sites. Applied migrations, read-only historical visit totals and negative security fixtures keep the historical address where required.
- The review panel, card-news preview and meal-meeting experiment remain lab-only; none was promoted.
- Production's five local gates and deployed Korean/English smoke checks passed. Required remote checks passed after rerunning the aggregate job: its first attempt could not acquire a runner in five attempts, so it never executed. No check or assertion was relaxed.
- Back-sync merge `6025c9f572739bf77d3234c4a84ba00d3f8df15a` includes the production release and has the same file tree as lab's `6ab2e6fd`. Its five local gates passed. This documentation-only follow-up records the release with a nonempty change for Git integration; it changes no deployed page or runtime code.

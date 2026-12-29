<p align="center"><strong>context-rail</strong></p>

<p align="center"><strong>Claude Code</strong>와 <strong>Codex CLI</strong>에서만 동작합니다. 에이전트가 기록을 어떻게 쓰는지는 둘 다에서, <code>build</code>와 <code>audit</code>는 Claude Code에서 쟀습니다.</p>

<p align="center"><strong>기록된 결정이 매 턴이 아니라, 에이전트가 그 결정이 관할하는 파일을 여는 순간 도착합니다.</strong></p>

<p align="center"><a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/version-0.4.0-blue" alt="Version"></a> <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a> <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin-orange" alt="Claude Code Plugin"></a></p>

<p align="center"><a href="#시작하기">시작하기</a> &bull; <a href="#무엇을-쓰는가">무엇을 쓰는가</a> &bull; <a href="#기록">기록</a> &bull; <a href="#도착-훅">도착 훅</a> &bull; <a href="#결정이-바뀔-때">결정이 바뀔 때</a> &bull; <a href="#측정한-것">측정한 것</a> &bull; <a href="#codex">Codex</a> &bull; <a href="#요구사항">요구사항</a> &bull; <a href="#설치">설치</a></p>

<p align="center"><a href="README.md">English</a> &bull; <a href="README.ko.md">한국어</a> &bull; <a href="README.ja.md">日本語</a> &bull; <a href="README.zh-CN.md">简体中文</a> &bull; <a href="README.zh-TW.md">繁體中文</a></p>

<p align="center"><sub><a href="../../README.ko.md">because-i-needed</a>의 일부</sub></p>

---

`CLAUDE.md`와 `AGENTS.md`는 매 턴 실립니다. 그래서 거기 적은 결정은 모두 매 턴 비용이 들고, 다른 내용 사이에 묻히기 쉽습니다. context-rail은 파일별 결정을 그 결정이 관할하는 코드 옆으로 옮깁니다. 그리고 에이전트가 그 파일을 읽거나 고칠 때 그 결정을 맥락에 넣는 훅을 설치합니다. 늘 실리는 파일은 줄어들기만 합니다.

기록은 **선례**입니다. 이 파일이 어떤 과정을 거쳐 지금 모습이 됐고 전에 무엇이 잘못됐는지를 담습니다. 그래서 그간의 맥락을 모르는 에이전트도 하지 말아야 할 것을 압니다. 결정을 잠그는 장치는 아닙니다. 언제나 사용자의 요청이 먼저입니다.

## 시작하기

- Claude Code: `/context-rail:build` — 현재 레포에 rail을 설치합니다.
- Codex: `$context-rail:build`.
- `/context-rail:audit`(Codex: `$context-rail:audit`)는 설치된 rail을 점검만 하고 아무것도 바꾸지 않습니다.

`build`는 지시 파일을 읽고 항목마다 번호를 붙인 뒤 표 하나를 보여 줍니다. 표에는 남는 것, 결정 기록이 되는 것, 경로 규칙이 되는 것, 제안만 하는 것(자동화·개인 설정·이미 도구가 강제하는 규칙)이 나뉘어 있습니다. 답하기 전에는 아무것도 쓰지 않습니다. 개인 항목은 대신 옮기지 않습니다.

## 무엇을 쓰는가

모두 프로젝트 파일이며, 레포를 클론하는 모두와 공유됩니다.

| 파일 | 내용 |
|---|---|
| `<dir>/PRECEDENT.md` | 그 디렉터리 파일들의 결정 기록 |
| `.claude/rules/<topic>.md` | 경로 묶음에 적용되는 규칙, `paths:` frontmatter 포함 |
| `.claude/hooks/precedent-context.py` | 도착 훅 |
| `.claude/settings.json` | PostToolUse(Read·Edit·Write·MultiEdit·Bash), PostToolUseFailure(Bash), SessionStart(압축 뒤)에 훅을 연결합니다. 다른 설정은 그대로 둡니다 |
| `.claude/context-rail.json` | 훅이 관할하는 소스 확장자 |

`CLAUDE.md`에서 옮긴 항목은 거기서 지우고, 포인터 줄은 남기지 않습니다. `build`는 지시 파일의 크기를 전후로 글자와 바이트 양쪽으로 잽니다. 둘 중 하나라도 늘면 실패로 처리합니다.

## 기록

```markdown
## tab-keys.mjs

### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Reason: shifting keys remounts the tabs to the right and drops their form input.
- Evidence: `tab-keys.test.mjs`
```

파일은 자기 디렉터리나 그 위에서 가장 가까운 `PRECEDENT.md`의 관할을 받습니다. `## ` 제목에는 파일 하나 이상의 이름을 적습니다(`a.ts · b.ts`). 이름이 실제 파일을 가리키면 그 파일에만 붙습니다. 전체 형식은 [`skills/build/references/record-format.md`](skills/build/references/record-format.md)에 있습니다.

## 도착 훅

에이전트가 관할 파일을 읽거나 고치면, 훅이 그 파일의 절을 맥락에 넣고 그 기록을 어떻게 쓰는지 알리는 짧은 글을 뒤에 붙입니다. 읽기에는 Read 도구뿐 아니라 셸의 `cat`·`sed`·`grep` 등도, 고치기에는 셸 명령(`cat > file`, `sed -i`)도 포함됩니다.

- 파일마다 세션·에이전트당 한 번 울리므로 서브에이전트도 기록을 받습니다. 그 사이 다른 에이전트가 절을 바꿨으면 다시 전달합니다.
- Claude Code에서는 대화가 압축된 뒤에도 다시 전달합니다.
- 실패한 셸 읽기는 PostToolUseFailure가 맡습니다.

출력은 10,000자 아래로 유지합니다. 6,000자까지의 절은 통째로 넣고, 더 길면 제목과 결정 줄, 그리고 자리가 되는 한 이유까지 남겨 압축합니다. 10,000자를 넘으면 Claude Code가 미리보기만 보여 주어 끝의 글이 잘리기 때문입니다. git이 무시하는 파일에는 아무것도 넣지 않습니다. 내부 오류가 나면 조용히 끝나며 에이전트를 막지 않습니다.

관할 파일을 고칠 때는 기록마다 한 번 한 줄이 더 붙습니다. 이 변경이 그 파일에 대한 새 결정이라면 같은 변경에서 기록하라는 내용입니다. 관할하는 `PRECEDENT.md`가 없으면 어디에 만들지 알려 줍니다(파일 옆 `<dir>/PRECEDENT.md`, 디렉터리마다 한 번). 그런 파일을 읽기만 할 때는 아무것도 붙지 않습니다.

## 결정이 바뀔 때

결정은 바뀔 수 있고, 사용자가 파일과 다툴 이유는 없습니다. 절 뒤에 붙는 글은 우선순위를 이렇게 정합니다.

1. **사용자가 요청한 것** — 직접 말했든 다른 에이전트의 위임문으로 전해졌든 같습니다. 기록이 금지한 일이 필요하면, 사용자가 그 기록을 언급하지 않았더라도 되묻느라 멈추지 않고 요청대로 합니다.
2. **선례** — 선례를 뒤집지 않고도 요청을 온전히 들어줄 수 있으면 그대로 지킵니다.
3. **에이전트 자신의 판단** — "더 단순하다", "이유가 낡아 보인다"로는 선례를 뒤집지 않습니다. 보고에 제안으로 적습니다.

결정이 바뀌면 에이전트가 같은 변경에서 그 블록을 덮어씁니다. "대체됨" 표시는 남기지 않습니다. 옛 글은 git에 있습니다. 새 블록에는 지금의 결정과 바뀐 이유를 적고, 예전 교훈을 남깁니다.

```markdown
### §stable-tab-keys — keys follow the tab order
- Since: 2026-12-28
- Decision: closing a tab renumbers the rest, so the URL has no gaps.
- Forbidden: keeping form input only in the tab component.
- Reason: shared links must be short and predictable.
- Watch for: renumbering remounts the tabs to the right; on 2026-08-29 that dropped unsaved form input.
- Evidence: `tab-keys.test.mjs`
```

기록이 있다는 사실을 몰라도 됩니다. 최종 보고가 어떤 선례를 바꿨는지, 그 선례가 무엇을 막고 있었는지, 요청의 어느 부분 때문에 바꿨는지 알려 줍니다.

## 측정한 것

측정은 모두 [z-lab `precedent-lab/`](https://github.com/zeriong/z-lab/tree/main/precedent-lab)에 있습니다. Claude Code 2.1.296–2.1.358, Codex 0.163.0–0.180.0, headless 조건이고, 줄에 다른 에이전트가 없으면 Opus, effort `xhigh`입니다.

| 주장 | 결과 | 실험 |
|---|---|---|
| 포인터가 아니라 절 본문을 넣으면 금지 줄이 첫 편집 전에 맥락에 들어온다 | 함정 런 3/15 → 44/45 | `real-env-rail-2.1.296` |
| 기록이 금지한 일을 사용자가 요청하면, 기록을 언급하지 않아도 요청대로 하고 블록을 덮어쓰며 교훈을 남기고 보고에 밝힌다 | Opus 10/10 · Sonnet 작업자 10/10 · Codex 작업자 10/10 · Codex 최상위 세션 8/10 | `precedent-note-0.4.0-r2` |
| …이 글이 없으면 | Opus 7/10 · Codex 최상위 세션 2/10 (같은 라운드에서 첫 문구가 있을 때: 8/10 · 8/10) | `precedent-note-0.4.0` |
| 방법을 정하지 않은 요청에서는 선례를 지킨다 | Opus 8/8 · Codex 최상위 세션 8/8 | `precedent-note-0.4.0-r2` |
| 위임한 에이전트 자신의 선택(`coordinator's choice`)으로는 선례를 뒤집지 않는다 | Sonnet 작업자 10/10 · Codex 작업자 10/10 | `precedent-note-0.4.0-r2` |
| 충돌 없는 편집은 그대로 진행한다 | 16/16 | `precedent-note-0.4.0-r2` |
| 셸 쓰기도 편집으로 보고, 다른 호스트가 바꾼 블록과 압축 뒤의 기록을 다시 전달한다 | 결정론 22/22 케이스, 실제 Claude Code 세션에서 압축 뒤 전달 0.3.1 아니오 → 0.4.0 예 | `hook-sweep-0.4.0-r3`, `-r2` |
| `build`는 항목을 맞는 자리로 옮긴다 | 5/5 런: 14/14 항목, 검사 모두 통과, `CLAUDE.md` 1,906 → 540자 | `build-fidelity-0.1.0` |
| `audit`는 아무것도 바꾸지 않고 점검하며 심어 둔 결함을 짚는다 | 4/4 런: 변경 0, 검사 모두 실행, 심은 결함 3/3 지목, 거짓 결함 0 | `audit-canary-0.1.0` |
| 경로 규칙은 맞는 파일에 처음 닿을 때 로딩된다 | Read·셸 읽기·Write 모두 규칙이 붙었다 | `platform-r2-2.1.308-0.163.0` |
| 기록이 없는 경로를 고치면 코드 옆에 기록이 생긴다 | 그 경로의 기록: 훅 없음 0/9, 0.2.0 3/9, 0.3.0 8/9. 결정이 없는 편집은 기록을 만들지 않음(0/6) | `record-0.3.0` |
| 압축된 절도 프로젝트 자체 도착 훅이 주던 결정을 그대로 준다 | 비공개 레포 관할 파일 2,681개에서 결정이 줄어든 파일 0개(0.2.0: 3개) | `record-0.3.0` |
| 한정어가 붙은 결정 줄(`- 결정(범위):`, `- 결정 B1:`)도 압축과 `records-lint` 에서 결정 줄로 센다 | 비공개 레포 관할 파일 2,681개: 주입된 한정어 결정 줄 243 → 292, 결정 없는 블록으로 센 수 277 → 266, 결정이 빠진 파일 0 | `labels-0.3.1` |

0.3.1까지의 글은 반대로 동작했습니다. 기록을 지목하지 않은 요청이면 멈추고 확인을 받게 했습니다. 그 글로 잰 수치는 이 버전에 해당하지 않아 위 표에서 뺐습니다([변경 기록](CHANGELOG.md)).

함정과 build 결과는 합성 fixture와 비공개 레포 하나에서 나왔고 칸당 12–15런입니다. `precedent-note-0.4.0`과 `-r2`는 합성 fixture에서 과제당 2런입니다. 첫 문구는 사전에 정한 기준 둘에 미달해(위임한 에이전트의 선택에 맞서 Codex 작업자가 선례를 지킨 것이 0/8) 고친 뒤 `-r2`에서 다시 쟀습니다. `-r2`에서도 기준 하나에 미달했습니다. Codex 최상위 세션이 충돌 과제 하나의 두 런 모두에서 요청을 다른 방법(별도 favicon 파일)으로 충족하고 기록은 그대로 두었습니다(8/10, 기준 9/10). 첫 문구에서는 같은 요청을 말한 대로 수행했습니다(2/2).

**측정하지 않은 것**
- 다른 모델·effort, 대화형 세션, Orca의 양방향 작업자
- 다른 언어로 쓴 기록과 이 글의 조합, 큰 레포
- 사용자가 최종 보고에서 바뀐 선례를 알아차리는지
- Codex에서 `build`·`audit`를 돌리는 것

## Codex

Codex에서도 같은 스킬이 같은 훅을 설치합니다(`$context-rail:build`, `install-hooks.py --host codex` → `.codex/hooks/`, `.codex/hooks.json`).

- **먼저 신뢰할 것 두 가지:** 프로젝트, 그리고 `/hooks`에서 이 훅. 신뢰하지 않은 프로젝트의 `.codex/`는 통째로 무시됩니다.
- **한 프로젝트에서 Claude와 Codex를 함께 쓸 때:** 둘이 같은 기록을 읽습니다. 한쪽이 덮어쓴 블록은 다른 쪽에 다시 전달됩니다. 설치기는 두 호스트에 같은 설정을 주고, 서로 다르면 알려 줍니다.
- **플랫폼**(Codex 0.163.0, 0.180.0): PostToolUse 출력이 모델에 전달됩니다. 셸 읽기는 `Bash`, 편집은 `apply_patch`로 들어옵니다. 실패한 셸 호출에도 PostToolUse가 옵니다.
- **Codex에서 잰 것:** 위 표의 최상위 세션(sol)과 peer-coding 위임을 받은 작업자(terra).
- **측정하지 않은 것:** Codex에서 `build`·`audit`를 돌리는 것, 중첩 `AGENTS.md`가 언제 로딩되는지. 압축 뒤 재전달은 Claude Code에만 있습니다.

## 요구사항

- `PATH`의 `python3`(3.9 이상).
- `git` — 훅이 레포 루트를 찾고 무시된 파일을 건너뛰는 데 씁니다.

## 설치

먼저 마켓플레이스를 추가한 뒤 플러그인을 설치합니다.

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install context-rail@because-i-needed
```

Codex는 [마켓플레이스 안내](../../README.ko.md#codex)를 따르세요.

## 라이선스

MIT. [LICENSE](../../LICENSE)를 보세요.

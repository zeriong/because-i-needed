<p align="center"><strong>context-rail</strong></p>

<p align="center">僅適用於 <strong>Claude Code</strong> 和 <strong>Codex CLI</strong>。代理如何使用紀錄在兩者上都測量過；<code>build</code> 和 <code>audit</code> 在 Claude Code 上測量。</p>

<p align="center"><strong>已記錄的決定不是每一輪都載入，而是在代理打開它所管轄的檔案時送達。</strong></p>

<p align="center"><a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/version-0.4.0-blue" alt="Version"></a> <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a> <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin-orange" alt="Claude Code Plugin"></a></p>

<p align="center"><a href="#開始">開始</a> &bull; <a href="#寫入的內容">寫入的內容</a> &bull; <a href="#紀錄">紀錄</a> &bull; <a href="#到達鉤子">到達鉤子</a> &bull; <a href="#當決定改變時">當決定改變時</a> &bull; <a href="#測量了什麼">測量了什麼</a> &bull; <a href="#codex">Codex</a> &bull; <a href="#需求">需求</a> &bull; <a href="#安裝">安裝</a></p>

<p align="center"><a href="README.md">English</a> &bull; <a href="README.ko.md">한국어</a> &bull; <a href="README.ja.md">日本語</a> &bull; <a href="README.zh-CN.md">简体中文</a> &bull; <a href="README.zh-TW.md">繁體中文</a></p>

<p align="center"><sub><a href="../../README.zh-TW.md">because-i-needed</a> 的一部分</sub></p>

---

`CLAUDE.md` 和 `AGENTS.md` 每一輪都會載入，所以寫在裡面的每條決定每一輪都要付出成本，也容易被其他內容淹沒。context-rail 把針對特定檔案的決定移到它所管轄的程式碼旁邊，並安裝一個鉤子：當代理讀取或編輯該檔案時，把這條決定放進上下文。始終載入的檔案只會變小。

紀錄是**先例**：它說明這個檔案怎樣變成現在的樣子，以及以前出過什麼問題。不了解來龍去脈的代理也能知道不該做什麼。它不是鎖：你的要求始終優先。

## 開始

- Claude Code：`/context-rail:build` —— 在目前的儲存庫設定 rail。
- Codex：`$context-rail:build`。
- `/context-rail:audit`（Codex：`$context-rail:audit`）只檢查既有的 rail，不做任何修改。

`build` 讀取你的指令檔案，為每一項編號，並給出一張表。表中分為：

- 保留的項
- 變成決定紀錄的項
- 變成路徑規則的項
- 只提出建議的項（自動化、個人設定、工具已經強制的規則）

在你回答之前不會寫入任何內容。個人項不會替你移動。

## 寫入的內容

全部是專案檔案，與每個複製該儲存庫的人共享：

| 檔案 | 內容 |
|---|---|
| `<dir>/PRECEDENT.md` | 該目錄中檔案的決定紀錄 |
| `.claude/rules/<topic>.md` | 作用於一組路徑的規則，帶 `paths:` frontmatter |
| `.claude/hooks/precedent-context.py` | 到達鉤子 |
| `.claude/settings.json` | 把鉤子接到 PostToolUse（Read、Edit、Write、MultiEdit、Bash）、PostToolUseFailure（Bash）和 SessionStart（壓縮之後）；其他設定保持不變 |
| `.claude/context-rail.json` | 鉤子管轄的原始檔副檔名 |

從 `CLAUDE.md` 移出的項會從原處刪除，不新增指標行。`build` 在前後分別以字元數和位元組數測量指令檔案，任一項增加即判為失敗。

## 紀錄

```markdown
## tab-keys.mjs

### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Reason: shifting keys remounts the tabs to the right and drops their form input.
- Evidence: `tab-keys.test.mjs`
```

檔案由其所在目錄或上層目錄中最近的 `PRECEDENT.md` 管轄。`## ` 標題寫一個或多個檔名（`a.ts · b.ts`）；若名稱指向一個真實檔案，則只附加到該檔案。完整格式見 [`skills/build/references/record-format.md`](skills/build/references/record-format.md)。

## 到達鉤子

當代理讀取或編輯受管檔案時，鉤子會把該檔案的章節放進上下文，後面附上一段說明如何使用這些紀錄的短文。讀取包括 Read 工具，也包括 shell 中的 `cat`、`sed`、`grep` 等；編輯也包括 shell 指令（`cat > file`、`sed -i`）。

- 每個檔案在每個工作階段、每個代理中只觸發一次，所以子代理也會收到紀錄。如果期間有另一個代理改寫了該章節，會再次送達。
- 在 Claude Code 上，對話壓縮之後也會再次送達。
- 失敗的 shell 讀取由 PostToolUseFailure 處理。

輸出保持在 10,000 字元以下。不超過 6,000 字元的章節整段注入；更長的章節壓縮為標題和決定行，放得下時也保留理由。超過 10,000 字元時，Claude Code 只顯示預覽，末尾的短文會被截掉。被 git 忽略的檔案不會收到任何內容。內部出錯時靜默退出，絕不阻塞代理。

編輯受管檔案時，每條紀錄還會多一行提示：如果這次改動對該檔案作出了新決定，就在同一次改動中記錄下來。如果沒有 `PRECEDENT.md` 管轄該檔案，這一行會說明應在哪裡建立（檔案旁的 `<dir>/PRECEDENT.md`，每個目錄一次）。只是讀取這樣的檔案則什麼都沒有。

## 當決定改變時

決定會改變，你不必和一個檔案爭論。每個章節後面的短文給出了優先順序：

1. **你的要求** —— 無論是直接提出，還是透過另一個代理的分派說明轉達。如果它需要做紀錄所禁止的事，代理會照做，不會停下來詢問，即使你從未提到那條紀錄。
2. **先例。** 如果不推翻先例也能完整滿足你的要求，就保留先例。
3. **代理自己的選擇。** 「更簡單」或「理由看起來過時了」不足以推翻先例；它會作為建議寫進報告。

決定改變時，代理在同一次改動中覆蓋原來的區塊。不會留下「已被取代」的標記；舊文字在 git 中。新的區塊寫明現在的決定和改變的原因，並保留以前的教訓：

```markdown
### §stable-tab-keys — keys follow the tab order
- Since: 2026-12-28
- Decision: closing a tab renumbers the rest, so the URL has no gaps.
- Forbidden: keeping form input only in the tab component.
- Reason: shared links must be short and predictable.
- Watch for: renumbering remounts the tabs to the right; on 2026-08-29 that dropped unsaved form input.
- Evidence: `tab-keys.test.mjs`
```

你不需要知道有這條紀錄：最終報告會說明替換了哪條先例、它原本防止了什麼，以及你的要求中哪一部分需要這樣做。

## 測量了什麼

所有測量都在 [z-lab `precedent-lab/`](https://github.com/zeriong/z-lab/tree/main/precedent-lab)。條件為 Claude Code 2.1.296–2.1.358 和 Codex 0.163.0–0.180.0、headless；除非該行寫明其他代理，否則為 Opus、effort `xhigh`。

| 結論 | 結果 | 實驗 |
|---|---|---|
| 注入章節正文而不是指標，禁止行會在第一次編輯前進入上下文 | 陷阱執行 3/15 → 44/45 | `real-env-rail-2.1.296` |
| 使用者要求做紀錄所禁止的事時，即使沒有提到紀錄，也會照做、覆蓋原區塊、保留教訓並在報告中說明 | Opus 10/10 · Sonnet 工作者 10/10 · Codex 工作者 10/10 · Codex 頂層工作階段 8/10 | `precedent-note-0.4.0-r2` |
| ……沒有這段短文時 | Opus 7/10 · Codex 頂層工作階段 2/10 (同一輪中使用第一版短文時: 8/10 · 8/10) | `precedent-note-0.4.0` |
| 要求沒有限定做法時，保留先例 | Opus 8/8 · Codex 頂層工作階段 8/8 | `precedent-note-0.4.0-r2` |
| 分派任務的代理自己的選擇（`coordinator's choice`）不會推翻先例 | Sonnet 工作者 10/10 · Codex 工作者 10/10 | `precedent-note-0.4.0-r2` |
| 無衝突的編輯照常進行 | 16/16 | `precedent-note-0.4.0-r2` |
| shell 寫入也算編輯；另一個宿主改寫的區塊和壓縮後的紀錄會再次送達 | 確定性案例 22/22；真實 Claude Code 工作階段中壓縮後送達：0.3.1 否 → 0.4.0 是 | `hook-sweep-0.4.0-r3`, `-r2` |
| `build` 把各項移到正確位置 | 5/5 次執行：14/14 項、全部檢查通過、`CLAUDE.md` 1,906 → 540 字元 | `build-fidelity-0.1.0` |
| `audit` 在不做任何修改的情況下檢查，並指出預先植入的缺陷 | 4/4 次執行：零修改、全部檢查都執行、植入缺陷 3/3 被指出、誤報 0 | `audit-canary-0.1.0` |
| 路徑規則在首次接觸相符的檔案時載入 | Read、shell 讀取、Write 都附上了規則 | `platform-r2-2.1.308-0.163.0` |
| 編輯沒有紀錄的路徑，會在程式碼旁邊留下紀錄 | 這些路徑的紀錄：無鉤子 0/9，0.2.0 3/9，0.3.0 8/9；不產生決定的編輯沒有建立紀錄（0/6） | `record-0.3.0` |
| 壓縮後的節仍給出專案自身到達鉤子給出的決定 | 私有倉庫 2,681 個受管檔案中，決定變少的檔案 0 個（0.2.0：3 個） | `record-0.3.0` |
| 帶限定語的決定行（`- 決定(範圍):`、`- 決定 B1:`）在壓縮和 `records-lint` 中也算作決定行 | 私有倉庫 2,681 個受管檔案：注入的帶限定語決定行 243 → 292，被算作沒有決定的區塊 277 → 266，決定缺失的檔案 0 個 | `labels-0.3.1` |

0.3.1 及更早版本的短文作用相反：對沒有點名紀錄的請求，它讓代理停下來請求確認。用那段文字測得的數字不適用於這個版本，因此已從上表移除（見[變更紀錄](CHANGELOG.md)）。

陷阱和 build 的結果來自合成 fixture 和一個私有儲存庫，每格 12–15 次執行。`precedent-note-0.4.0` 和 `-r2` 使用合成 fixture，每個任務 2 次執行。第一版短文有兩項沒有達到事先定下的標準（Codex 工作者保留先例 0/8），修改後在 `-r2` 中重新測量。`-r2` 仍有一項未達標：在其中一個衝突任務的兩次執行中，Codex 頂層工作階段都用另一種辦法（單獨的 favicon 檔案）滿足了要求，紀錄保持不變（8/10，標準 9/10）。使用第一版短文時，它按要求完成了同一任務（2/2）。

**未測量**
- 其他模型或 effort、互動式工作階段、Orca 的雙向工作者
- 用其他語言寫的紀錄與這段短文的組合、大型儲存庫
- 使用者是否會在最終報告中注意到被替換的先例
- 在 Codex 上執行 `build` 和 `audit`

## Codex

在 Codex 上，同樣的技能會安裝同樣的鉤子（`$context-rail:build`、`install-hooks.py --host codex` → `.codex/hooks/`、`.codex/hooks.json`）。

- **先信任兩樣東西：** 專案，以及 `/hooks` 中的這個鉤子。未受信任的專案，其 `.codex/` 會被整個忽略。
- **在同一個專案中同時使用 Claude 和 Codex：** 兩者讀取相同的紀錄。一方覆蓋的區塊會再次送達另一方。安裝程式會給兩個宿主相同的設定，不一致時會提示。
- **平台**（Codex 0.163.0、0.180.0）：PostToolUse 輸出會送達模型。shell 讀取以 `Bash` 到達，編輯以 `apply_patch` 到達。失敗的 shell 呼叫仍會觸發 PostToolUse。
- **在 Codex 上測量的：** 上表中的頂層工作階段（sol），以及接到 peer-coding 分派說明的工作者（terra）。
- **未測量：** 在 Codex 上執行 `build` 和 `audit`、巢狀的 `AGENTS.md` 何時載入。壓縮後的再次送達僅限 Claude Code。

## 需求

- `PATH` 上的 `python3`（3.9 或更新）。
- `git` —— 鉤子用它找到儲存庫根目錄並略過被忽略的檔案。

## 安裝

先新增市集，再安裝外掛：

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install context-rail@because-i-needed
```

Codex 請依照[市集說明](../../README.zh-TW.md#codex)操作。

## 授權

MIT。見 [LICENSE](../../LICENSE)。

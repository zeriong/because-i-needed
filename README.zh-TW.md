<p align="center">
  <strong>because-i-needed</strong>
</p>

<p align="center">僅適用於 <strong>Claude Code</strong> 和 <strong>Codex CLI</strong>。</p>

<p align="center">
  <strong>因為需要才自己做的 Claude Code 與 Codex 外掛——專案 harness、實測驅動的 UI、Claude × Codex 協作編排與自主目標執行、所有模式的儀表板、用量閘門，以及隨檔案送達的決定紀錄。</strong>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a>
  <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin%20Marketplace-orange" alt="Claude Code Plugin Marketplace"></a>
</p>

<p align="center">
  <a href="README.md">English</a> &bull;
  <a href="README.ko.md">한국어</a> &bull;
  <a href="README.ja.md">日本語</a> &bull;
  <a href="README.zh-CN.md">简体中文</a> &bull;
  <a href="README.zh-TW.md">繁體中文</a>
</p>

---

本儲存庫是一個 Claude Code 與 Codex **外掛市集**，收錄七個彼此獨立的外掛。只要安裝你需要的即可。

## Codex

這7個外掛也支援 Codex CLI 0.158.0 及以上版本。選擇需要的外掛安裝：

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash -s -- --host codex --only harness,ux-ui,peer-coding,free-hands,dashboard,budget,context-rail
```

也可以直接使用 CLI：

```bash
codex plugin marketplace add https://github.com/zeriong/because-i-needed.git
codex plugin add harness@because-i-needed
codex plugin add ux-ui@because-i-needed
codex plugin add peer-coding@because-i-needed
codex plugin add free-hands@because-i-needed
codex plugin add dashboard@because-i-needed
codex plugin add budget@because-i-needed
codex plugin add context-rail@because-i-needed
```

在新的 Codex 工作階段中呼叫 `$harness:build`、`$ux-ui:build`、`$ux-ui:build-mobile`、`$peer-coding:run` 或 `$free-hands:run`。使用 `$peer-coding:mode on` 開啟自動協作，使用 `$peer-coding:audit` 檢查上下文，使用 `$dashboard:audit` 查看所有模式，使用 `$budget:mode 80` 在用量門檻處停止，使用 `$context-rail:build` 設定決定紀錄。在依賴自動路由、UI 提交閘門、free-hands 強制執行和 budget 閘門之前，請透過 `/hooks` 審核並信任已安裝的掛鉤。

安裝器預設使用 Claude Code；`--host codex` 選擇 Codex。Codex 僅支援使用者範圍：省略 `--scope` 或使用 `--scope user`，project/local 範圍會被拒絕。兩個宿主共用技能、腳本和工作流程，每個外掛另附 Codex 清單。Codex 使用自己的提問工具和獨立代理。產生的 harness 使用 `.codex/hooks.json`、`.codex/hooks/`、`.codex/scripts/review-gate.sh`、`.codex/scripts/latest-model.py` 和 `.agents/skills/`，保留現有 Claude 檔案。UI 實測仍需要對應的瀏覽器或行動工具。詳情參閱各外掛的 Codex 章節。

各外掛的 Codex 章節提供設定方式。可分別指定撰寫者與審查者的模型及推理強度；未設定的角色會執行目前工作階段所屬系列的最新模型，但 ux-ui 的藝術總監使用最新的 Terra，推理強度為 `medium`。harness 可產生 Claude、Codex 或雙方設定。CXC 保留原有跨供應商路由。仍需滿足瀏覽器、裝置條件及掛鉤信任要求。

## 外掛

### [harness](plugins/harness) · `v1.4.0`

**以事實分析而非範本，打造專屬於專案的 Claude Code 或 Codex harness。** 它會讀取儲存庫實際的分層與關注點分離，推導出每條都引用你程式碼中 `file:line` 的規則，並產生 `project-rules`、具確定性的 `review-gate.sh`、`UserPromptSubmit` hook，以及 `harness-engineering` 技能。

- **適用時機：** 在尚未設定 harness 的專案上開始使用 Claude Code 或 Codex，或專案結構變動大到舊設定已不再適用時。
- **進入點：** `/harness:build`，或 *「build harness」*

[閱讀 harness 繁體中文 README →](plugins/harness/README.zh-TW.md)

### [ux-ui](plugins/ux-ui) · `v1.6.0`

**以真實渲染的實測結果打造 Web 與行動 UI。** 它會擷取真實的螢幕截圖（Web 用 chrome-devtools；React Native / Flutter / iOS / Android 則用行動裝置 MCP 或 CLI 快照 harness），讓藝術總監代理評論這些實測快照，反覆迭代直到 UI 既正確又優雅，並在暫存的 diff 本身取得 APPROVED 之前，阻擋 UI 的 `git commit`。

- **適用時機：** 建立或修改任何元件、頁面或畫面，並希望在實際渲染上驗證、而不是憑想像時。
- **進入點：** `/ux-ui:build`（Web）· `/ux-ui:build-mobile`（行動裝置），或直接請它打造 UI
- **注意：** 安裝後會一併註冊 `PreToolUse` 提交閘門 hook（在每次 `Bash` 呼叫前執行，只阻擋 UI 提交）以及四個 MCP 伺服器。

[閱讀 ux-ui 繁體中文 README →](plugins/ux-ui/README.zh-TW.md)

### [peer-coding](plugins/peer-coding) · `v1.3.0`

**Claude × Codex 同儕編排。** 主代理負責規劃並做出每個關卡的決定，把工作分派給快速的 Claude 工作者或批次處理的 Codex 工作者，工作者的模型與推理強度由你選擇（Claude Code 的 `/config` 或 `/peer-coding:mode`），兩個廠商互相審查對方的工作——包括主代理自己的計畫。反駁只有一輪，裁定依據的是證據而不是角色。稽核功能確保兩個廠商從相同的專案指示出發。非官方社群外掛。

- **適用時機：** 同時使用 Claude Code 與 Codex，並希望功能的每個階段都經過另一個廠商審查時。
- **進入點：** `/peer-coding:run`，或以 `/peer-coding:mode on` 開啟後，實作類請求都會走這個流程
- **注意：** 安裝後會註冊一個 `UserPromptSubmit` hook（在每則提示時執行，模式關閉時不輸出任何內容）。

[閱讀 peer-coding 繁體中文 README →](plugins/peer-coding/README.zh-TW.md)

### [free-hands](plugins/free-hands) · `v0.8.0`

**將有限目標的清單逐項完成，不提問、不停止。** 遇到原本需要使用者決定的問題時，由五角色討論面板提供建議，主代理依據證據做決定。

- **適用時機：** 想交付範圍明確的目標，並記錄決定、在中斷後繼續處理時。
- **進入點：** `/free-hands:run <目標>`（Claude Code）· `$free-hands:run <目標>`（Codex），也可在提示中寫「free-hands」以先收到一次開始確認
- **預計完成時間：** hook 在代理上下文之外啟動的獨立 Haiku 估算器為清單每一項給出估計；hook 把每一項的實際用時記入專案的 `.free-hands/timings.jsonl`，[dashboard](plugins/dashboard) 顯示依實測的模型係數與該專案自身紀錄校正後的預計完成時間。
- **注意：** hook 會在每次提示、工作階段開始、工具呼叫、提問、shell 指令和停止時執行；清單新增項目時，還會用你的帳戶在背景啟動一個簡短的 Haiku 工作階段來估計（budget 外掛看不到它，可用 `FREE_HANDS_ESTIMATOR=off` 關閉）。沒有啟用中的目標時保持安靜，只有提示中出現「free-hands」時會送出一次開始問題。有未完成項目時，Stop 最多讓目前回合延續40次；目標啟用期間，輔助 hook 會拒絕清單中合併到預設分支、遠端刪除、部署或發布的 shell 指令（見外掛 README）。兩者都只在啟動這次執行的工作階段中生效，不影響同一儲存庫中的其他工作階段。

[閱讀 free-hands 繁體中文 README →](plugins/free-hands/README.zh-TW.md)

### [dashboard](plugins/dashboard) · `v0.4.0`

**用一行看到你開啟的每個 because-i-needed 模式。** 在 Claude Code 上，提示上方的一行會顯示每個已啟用的 because-i-needed 外掛所宣告的開關——peer-coding 的模式、free-hands 的目標、budget 的門檻，以及之後新增的任何開關——並附上設定它的層級。在 Codex 上則以命令呈現同樣的內容。

- **適用時機：** 你在專案或全域層級保持開啟某些模式，並希望不必詢問就能看到它們時。
- **進入點：** 在 Claude Code 上自動顯示；`/dashboard:audit` · `$dashboard:audit` 查看各層級
- **注意：** 在 Claude Code 上，它會加入一個外掛 hooks 模組，在工作階段開始時、每個回合之後以及用量額度變動時執行 `python3`；沒有任何外掛宣告開關時，它不會繪製任何內容。

[閱讀 dashboard 繁體中文 README →](plugins/dashboard/README.zh-TW.md)

### [budget](plugins/budget) · `v0.2.0`

**在你選定的用量額度比例處停下每個執行中的工作階段，由你決定是否繼續。** 超過門檻後，每個工作階段的下一次工具呼叫都會等待一個問題——「지정한 n%에 도달했습니다, 작업을 이어서 진행하시겠어요?」——在 Claude Code 上以自己的對話框呈現（五小時額度），在 Codex 上則作為代理的最後一則訊息（7 天額度）。

- **適用時機：** 多個工作階段中的代理可能在你察看之前就用完你的額度時。
- **進入點：** `/budget:mode 80` · `$budget:mode 80`；`off` 關閉
- **注意：** 在 Claude Code 上，它會加入一個檢查每次工具呼叫的外掛 hooks 模組；在 Codex 上則是 `PreToolUse` 與 `UserPromptSubmit` hook。低於門檻時，它們讓一切通過。

[閱讀 budget 繁體中文 README →](plugins/budget/README.zh-TW.md)

### [context-rail](plugins/context-rail) · `v0.4.0`

**已記錄的決定不是每一輪都載入，而是在代理打開它所管轄的檔案時送達。** 它把針對特定檔案的決定從 `CLAUDE.md`/`AGENTS.md` 移到程式碼旁的 `PRECEDENT.md` 紀錄中，並安裝一個專案 hook：當代理讀取或編輯該檔案時注入這些決定。它們作為先例送達：說明程式碼怎樣變成現在的樣子，以及以前出過什麼問題。你的要求始終優先；決定改變時，代理會覆蓋原紀錄，並告訴你替換了哪一條。

- **適用時機：** 指令檔案因針對特定檔案的決定而不斷膨脹，或不了解來龍去脈的代理重複你已經付過代價的錯誤時。
- **進入點：** `/context-rail:build` · `$context-rail:build`；檢查用 `/context-rail:audit` · `$context-rail:audit`
- **注意：** 外掛本身不新增 hook；`build` 在你確認後把 hook 和設定寫入專案。`build` 和 `audit` 只在 Claude Code 上測量過；代理如何使用紀錄則在兩個宿主上都測量過。

[閱讀 context-rail 繁體中文 README →](plugins/context-rail/README.zh-TW.md)

## 已退役的外掛

### plan-smith — 於 2026-09-30 退役（最後版本 1.8.0）

在 z-lab 中，plan-smith 1.6.0 的管線（Claude Code，一項任務）在同一模型負責規劃與實作時整體上增加了成本。僅規劃階段就使用完整基礎規劃與實作鏈 token 數的約 1.65 倍（Fable 5.1，已完成）和至少 2.41 倍（Opus 5.5，中止）；基礎計畫已在首次嘗試時完成。每個數值都是對應模型的一次執行結果。節省只在近似管線中測量過；真實管線中的較弱實作者影響與計畫品質均未測量。[測量結果](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/real-skill-tco-1.6.0)與[退役決定](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/analyze)請見連結。最後的原始碼（1.8.0）仍保留在本儲存庫的 git 歷史中；截至 1.4.2 的版本位於[zeriong/plan-smith](https://github.com/zeriong/plan-smith)。

移除已安裝副本：

- Claude Code：`claude plugin uninstall plan-smith@bin`（若安裝於 project 或 local 範圍，請加上 `--scope project` 或 `--scope local`。） <!-- legacy-id -->
- Codex：`codex plugin remove plan-smith@bin` <!-- legacy-id -->

## 安裝

安裝腳本會列出外掛，並只安裝你選取的：

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash
```

↑/↓（或 j/k）移動，空白鍵切換選取，`a` 全選，Enter 安裝，`q` 離開——一開始全部都是選取狀態。選項：`--all`、`--only a,b`、`--list`、`--dry-run`、`--scope user|project|local`；透過管線執行時，把它們放在 `bash -s --` 之後（例如 `… | bash -s -- --only harness`）。它執行的就是下面這些 `claude plugin` 命令。

或者自行新增市集，再安裝你想要的外掛：

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install harness@because-i-needed
claude plugin install ux-ui@because-i-needed
claude plugin install peer-coding@because-i-needed
claude plugin install free-hands@because-i-needed
claude plugin install dashboard@because-i-needed
claude plugin install budget@because-i-needed
claude plugin install context-rail@because-i-needed
```

或在 Claude Code 中：`/plugin` → Marketplaces → Add Marketplace → `https://github.com/zeriong/because-i-needed.git`，然後從清單中安裝。

或直接寫入 `~/.claude/settings.json`：

```json
{
  "extraKnownMarketplaces": {
    "because-i-needed": {
      "source": { "source": "git", "url": "https://github.com/zeriong/because-i-needed.git" }
    }
  },
  "enabledPlugins": {
    "harness@because-i-needed": true,
    "ux-ui@because-i-needed": true,
    "peer-coding@because-i-needed": true,
    "free-hands@because-i-needed": true,
    "dashboard@because-i-needed": true,
    "budget@because-i-needed": true,
    "context-rail@because-i-needed": true
  }
}
```

### 以前以 `bin` 安裝過？

外掛市集已從 `bin` 更名為 `because-i-needed`，外掛名稱和指令不變。請先解除安裝，再依上文重新安裝：

```bash
# Claude Code — 移除市集時也會解除安裝其中的外掛
claude plugin marketplace remove bin
# Codex — 先移除已安裝的每個外掛，否則舊副本會繼續載入
codex plugin remove harness@bin
codex plugin remove ux-ui@bin
codex plugin remove claude-x-codex@bin
codex plugin marketplace remove bin
```

綁定舊 ID（`<plugin>@bin`）的設定不會遷移。

### 以前安裝過 claude-x-codex？

外掛現已從 `claude-x-codex` 更名為 `peer-coding`（1.0.0）：Claude Code 會保留以 `claude-` 開頭的外掛名稱。命令從 `/claude-x-codex:…` 改為 `/peer-coding:…`（Codex 使用 `$peer-coding:…`）。請更新市集、解除安裝舊外掛，然後依照上文安裝 `peer-coding`：

```bash
claude plugin marketplace update because-i-needed
claude plugin uninstall claude-x-codex@because-i-needed
# Codex
codex plugin marketplace upgrade
codex plugin remove claude-x-codex@because-i-needed
```

模式旗標（`.claude-x-codex/mode`、`~/.config/claude-x-codex/mode`）和 `CXC_*` 變數仍使用原名稱，因此既有設定仍會套用。若專案的 `.claude/settings.json` 中有 `claude-x-codex@because-i-needed`，請改為 `peer-coding@because-i-needed`。`.claude-x-codex/<feature>/` 中進行中的工作可用 `/peer-coding:run` 繼續。

## 命名規則

每個命令都讀作 **對象 : 動作** —— `/<外掛>:<技能>`。

- **外掛 = 對象** —— 它處理什麼（`harness`、`ux-ui`）。
- **技能 = 動詞** —— 從同一套共用詞彙中選取，同一個動詞在所有外掛中含義相同。
- 外掛維持獨立：你只安裝需要的外掛，一個外掛的 hook 或 MCP 伺服器不會跟著另一個外掛一起裝上。

| 動詞 | 含義 |
|---|---|
| `build` | 在專案中產生產出物（harness、UI 等） |
| `forge` | 把對話脈絡提煉成文件（如計畫） |
| `run` | 執行任務 |
| `mode` | 開啟或關閉某種行為 |
| `audit` | 唯讀檢查 |
| `review` | 審查結果 |

目前沒有使用 `forge` 或 `review` 的外掛。

## 儲存庫結構

```
because-i-needed/
├── .claude-plugin/marketplace.json   # 列出七個外掛
├── install.sh                        # 互動式安裝腳本（--host claude|codex）
└── plugins/
    ├── harness/                      # 技能
    ├── ux-ui/                        # 2 個技能 + 2 個代理 + 提交閘門 hook + 4 個 MCP
    ├── peer-coding/                  # 3 個技能 + 提示 hook + 3 個腳本
    ├── free-hands/                   # 1 個技能 + 5 個代理 + 4 個 hooks + 4 個腳本
    ├── dashboard/                    # 1 個技能 + hooks 模組 + 1 個腳本
    ├── budget/                       # 1 個技能 + hooks 模組 + 2 個 Codex hooks + 2 個腳本
    └── context-rail/                 # 2 個技能 + 專案 hook 資產 + 3 個腳本
```

每個外掛資料夾都是自給自足的：它的 README、manifest，以及所有隨附的內容，都放在 `plugins/<name>/` 之下。

## 語言政策

- 本儲存庫中的每一份 README——包括本文件與各外掛的 README——都提供**五種語言**：`README.md`（英文，原始版本）、`README.ko.md`（한국어）、`README.ja.md`（日本語）、`README.zh-CN.md`（简体中文）、`README.zh-TW.md`（繁體中文）。
- 修改 README 時，要在同一個提交中同步更新全部五種語言。新外掛從第一個提交起就要具備五種語言。
- 只有 README 需要翻譯。其他所有檔案——`CLAUDE.md`、`SKILL.md`、`references/*.md`、`agents/*.md`、`CHANGELOG.md`、hook 訊息——都以英文撰寫。必須與使用者輸入相符的觸發詞保留原語言。

## 授權

MIT。詳見 [LICENSE](LICENSE)。

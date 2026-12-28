<p align="center"><strong>context-rail</strong></p>

<p align="center"><strong>Claude Code</strong> と <strong>Codex CLI</strong> でのみ動作します。エージェントが記録をどう使うかは両方で、<code>build</code> と <code>audit</code> は Claude Code で測定しました。</p>

<p align="center"><strong>記録された決定は毎ターンではなく、エージェントがその決定の対象ファイルを開いた瞬間に届きます。</strong></p>

<p align="center"><a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/version-0.4.0-blue" alt="Version"></a> <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a> <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin-orange" alt="Claude Code Plugin"></a></p>

<p align="center"><a href="#開始">開始</a> &bull; <a href="#書き込むもの">書き込むもの</a> &bull; <a href="#記録">記録</a> &bull; <a href="#到着フック">到着フック</a> &bull; <a href="#決定が変わるとき">決定が変わるとき</a> &bull; <a href="#測定したこと">測定したこと</a> &bull; <a href="#codex">Codex</a> &bull; <a href="#必要条件">必要条件</a> &bull; <a href="#インストール">インストール</a></p>

<p align="center"><a href="README.md">English</a> &bull; <a href="README.ko.md">한국어</a> &bull; <a href="README.ja.md">日本語</a> &bull; <a href="README.zh-CN.md">简体中文</a> &bull; <a href="README.zh-TW.md">繁體中文</a></p>

<p align="center"><sub><a href="../../README.ja.md">because-i-needed</a> の一部</sub></p>

---

`CLAUDE.md` と `AGENTS.md` は毎ターン読み込まれます。そこに書いた決定はすべて毎ターンのコストになり、ほかの内容に埋もれがちです。context-rail はファイルごとの決定を、その決定が対象とするコードの隣へ移します。さらに、エージェントがそのファイルを読む・編集するときにその決定をコンテキストへ入れるフックを入れます。常に読み込まれるファイルは縮むだけです。

記録は**先例**です。このファイルがどのような経緯で今の形になり、以前に何が失敗したかを残します。経緯を知らないエージェントでも、してはいけないことが分かります。決定を固定するものではありません。常にユーザーの依頼が優先します。

## 開始

- Claude Code: `/context-rail:build` — 現在のリポジトリに rail を設定します。
- Codex: `$context-rail:build`。
- `/context-rail:audit`(Codex: `$context-rail:audit`)は既存の rail を点検するだけで、何も変更しません。

`build` は指示ファイルを読み、項目ごとに番号を付けて表を一つ示します。表は次のように分かれています。

- 残すもの
- 決定記録にするもの
- パス単位のルールにするもの
- 提案だけするもの(自動化、個人設定、ツールがすでに強制しているルール)

回答するまで何も書き込みません。個人の項目を代わりに移すことはありません。

## 書き込むもの

すべてプロジェクトファイルで、リポジトリをクローンする全員と共有されます。

| ファイル | 内容 |
|---|---|
| `<dir>/PRECEDENT.md` | そのディレクトリのファイルの決定記録 |
| `.claude/rules/<topic>.md` | パスの集合に適用するルール(`paths:` frontmatter 付き) |
| `.claude/hooks/precedent-context.py` | 到着フック |
| `.claude/settings.json` | PostToolUse(Read・Edit・Write・MultiEdit・Bash)、PostToolUseFailure(Bash)、SessionStart(圧縮の後)にフックを接続します。ほかの設定はそのまま残します |
| `.claude/context-rail.json` | フックが対象とするソース拡張子 |

`CLAUDE.md` から移した項目はそこから削除し、ポインター行は追加しません。`build` は指示ファイルの大きさを前後で文字数とバイト数の両方で測り、どちらかが増えたら失敗とします。

## 記録

```markdown
## tab-keys.mjs

### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Reason: shifting keys remounts the tabs to the right and drops their form input.
- Evidence: `tab-keys.test.mjs`
```

ファイルは、自分のディレクトリかその上にある最も近い `PRECEDENT.md` の対象になります。`## ` 見出しには一つ以上のファイル名を書きます(`a.ts · b.ts`)。名前が実在するファイルを指す場合は、そのファイルにだけ付きます。完全な形式は [`skills/build/references/record-format.md`](skills/build/references/record-format.md) にあります。

## 到着フック

エージェントが対象のファイルを読むか編集すると、フックがそのファイルの節をコンテキストに入れ、記録の使い方を伝える短い文を後ろに付けます。読み込みには Read ツールのほかシェルの `cat`・`sed`・`grep` なども、編集にはシェルコマンド(`cat > file`、`sed -i`)も含みます。

- ファイルごとにセッション・エージェントあたり一度だけ動くので、サブエージェントにも記録が届きます。その間に別のエージェントが節を書き換えていれば、もう一度届けます。
- Claude Code では、会話が圧縮された後にも届け直します。
- 失敗したシェル読み込みは PostToolUseFailure が受け持ちます。

出力は 10,000 文字未満に保ちます。6,000 文字までの節はそのまま入れ、それより長い節は見出しと決定の行、収まる限り理由も残して圧縮します。10,000 文字を超えると Claude Code はプレビューしか見せず、末尾の文が切れるためです。git が無視するファイルには何も入れません。内部エラーのときは静かに終わり、エージェントを止めません。

対象のファイルを編集すると、記録ごとに一度、もう一行付きます。この変更がそのファイルについての新しい決定なら、同じ変更の中で記録するようにという内容です。対象とする `PRECEDENT.md` がなければ、どこに作るかを伝えます(ファイルの隣の `<dir>/PRECEDENT.md`、ディレクトリごとに一度)。そのようなファイルを読むだけなら何も付きません。

## 決定が変わるとき

決定は変わるものです。ユーザーがファイルと言い争う必要はありません。節の後ろの文は、優先順位を次のように定めます。

1. **ユーザーが頼んだこと** — 直接でも、別のエージェントの依頼文を通じてでも同じです。記録が禁じていることが必要なら、ユーザーがその記録に触れていなくても、確認のために止まらず頼まれたとおりにします。
2. **先例** — 先例を覆さずに依頼を完全に満たせるなら、そのまま守ります。
3. **エージェント自身の判断** — 「もっと単純だ」「理由が古そうだ」では先例を覆しません。報告に提案として書きます。

決定が変わると、エージェントは同じ変更の中でそのブロックを上書きします。「置き換え済み」の印は残しません。古い文は git にあります。新しいブロックには今の決定と変わった理由を書き、以前の教訓を残します。

```markdown
### §stable-tab-keys — keys follow the tab order
- Since: 2026-12-28
- Decision: closing a tab renumbers the rest, so the URL has no gaps.
- Forbidden: keeping form input only in the tab component.
- Reason: shared links must be short and predictable.
- Watch for: renumbering remounts the tabs to the right; on 2026-08-29 that dropped unsaved form input.
- Evidence: `tab-keys.test.mjs`
```

記録があることを知らなくてもかまいません。最終報告が、どの先例を置き換えたか、それが何を防いでいたか、依頼のどの部分がそれを求めたかを伝えます。

## 測定したこと

測定はすべて [z-lab `precedent-lab/`](https://github.com/zeriong/z-lab/tree/main/precedent-lab) にあります。条件は Claude Code 2.1.296–2.1.358 と Codex 0.163.0–0.180.0、headless で、行にほかのエージェントが書かれていなければ Opus、effort `xhigh` です。

| 主張 | 結果 | 実験 |
|---|---|---|
| ポインターではなく節の本文を入れると、禁止の行が最初の編集の前にコンテキストに入る | 罠のラン 3/15 → 44/45 | `real-env-rail-2.1.296` |
| 記録が禁じていることをユーザーが頼むと、記録に触れていなくても頼まれたとおりに行い、ブロックを上書きして教訓を残し、報告に書く | Opus 10/10 · Sonnet 作業者 10/10 · Codex 作業者 10/10 · Codex 最上位セッション 8/10 | `precedent-note-0.4.0-r2` |
| …この文がない場合 | Opus 7/10 · Codex 最上位セッション 2/10 (同じラウンドで最初の文面があるとき: 8/10 · 8/10) | `precedent-note-0.4.0` |
| やり方を決めていない依頼では先例を守る | Opus 8/8 · Codex 最上位セッション 8/8 | `precedent-note-0.4.0-r2` |
| 依頼を出したエージェント自身の選択(`coordinator's choice`)では先例を覆さない | Sonnet 作業者 10/10 · Codex 作業者 10/10 | `precedent-note-0.4.0-r2` |
| 衝突のない編集はそのまま進める | 16/16 | `precedent-note-0.4.0-r2` |
| シェルでの書き込みも編集とみなし、別のホストが書き換えたブロックと圧縮後の記録を届け直す | 決定論的なケース 22/22、実際の Claude Code セッションで圧縮後の配信 0.3.1 なし → 0.4.0 あり | `hook-sweep-0.4.0-r3`, `-r2` |
| `build` は項目を正しい場所へ移す | 5/5 ラン: 14/14 項目、検査すべて通過、`CLAUDE.md` 1,906 → 540 文字 | `build-fidelity-0.1.0` |
| `audit` は何も変更せずに点検し、仕込んだ不具合を指摘する | 4/4 ラン: 変更 0、検査をすべて実行、仕込んだ不具合 3/3 を指摘、誤検出 0 | `audit-canary-0.1.0` |
| パス単位のルールは、一致するファイルに初めて触れたときに読み込まれる | Read・シェル読み込み・Write のいずれでもルールが付いた | `platform-r2-2.1.308-0.163.0` |
| 記録のないパスを編集すると、コードの隣に記録ができる | そのパスの記録: フックなし 0/9、0.2.0 3/9、0.3.0 8/9。決定のない編集は記録を作らなかった(0/6) | `record-0.3.0` |
| 圧縮された節も、プロジェクト自身の到着フックが渡していた決定をそのまま渡す | 非公開リポジトリの管轄ファイル 2,681 件で、決定が減ったファイル 0 件(0.2.0: 3 件) | `record-0.3.0` |
| 限定語つきの決定行(`- 決定(範囲):`、`- 決定 B1:`)も、圧縮と `records-lint` で決定行として数える | 非公開リポジトリの管轄ファイル 2,681 件: 注入された限定語つき決定行 243 → 292、決定のないブロックと数えた数 277 → 266、決定が抜けたファイル 0 件 | `labels-0.3.1` |

0.3.1 までの文は逆に働きました。記録を名指ししない依頼では止まって確認を求めていました。その文で測った数値はこのバージョンには当てはまらないため、上の表から外しました([変更履歴](CHANGELOG.md))。

罠と build の結果は合成 fixture と非公開リポジトリ一つから得たもので、セルあたり 12–15 ランです。`precedent-note-0.4.0` と `-r2` は合成 fixture で課題あたり 2 ランです。最初の文面は事前に決めた基準の二つに届かず(Codex の作業者が先例を守ったのは 0/8)、直してから `-r2` で測り直しました。`-r2` でも基準の一つに届きませんでした。Codex の最上位セッションが、衝突する課題の一つの 2 ランとも、依頼を別の方法(別の favicon ファイル)で満たし、記録はそのまま残しました(8/10、基準 9/10)。最初の文面では同じ依頼を頼まれたとおりに行っていました(2/2)。

**測定していないこと**
- ほかのモデル・effort、対話型セッション、Orca の双方向ワーカー
- ほかの言語で書いた記録とこの文の組み合わせ、大きなリポジトリ
- ユーザーが最終報告で置き換えられた先例に気づくかどうか
- Codex で `build`・`audit` を動かすこと

## Codex

Codex でも同じスキルが同じフックをインストールします(`$context-rail:build`、`install-hooks.py --host codex` → `.codex/hooks/`、`.codex/hooks.json`)。

- **先に信頼するもの二つ:** プロジェクトと、`/hooks` でのこのフック。信頼していないプロジェクトの `.codex/` は丸ごと無視されます。
- **一つのプロジェクトで Claude と Codex を併用するとき:** 両方が同じ記録を読みます。片方が上書きしたブロックは、もう片方に届け直します。インストーラーは両方のホストに同じ設定を与え、食い違いがあれば知らせます。
- **プラットフォーム**(Codex 0.163.0、0.180.0): PostToolUse の出力がモデルに届きます。シェルの読み込みは `Bash`、編集は `apply_patch` として届きます。失敗したシェル呼び出しでも PostToolUse が発火します。
- **Codex で測ったもの:** 上の表のトップレベルのセッション(sol)と、peer-coding の依頼を受けたワーカー(terra)。
- **測定していないこと:** Codex で `build`・`audit` を動かすこと、入れ子の `AGENTS.md` がいつ読み込まれるか。圧縮後の再配信は Claude Code だけです。

## 必要条件

- `PATH` 上の `python3`(3.9 以上)。
- `git` — フックがリポジトリのルートを見つけ、無視されたファイルを飛ばすのに使います。

## インストール

まずマーケットプレイスを追加し、次にプラグインをインストールします。

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install context-rail@because-i-needed
```

Codex は [マーケットプレイスの手順](../../README.ja.md#codex) に従ってください。

## ライセンス

MIT。[LICENSE](../../LICENSE) を参照してください。

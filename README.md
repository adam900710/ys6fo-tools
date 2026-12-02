# ys6fo-tools

**English** · [日本語](#日本語) · [简体中文](#简体中文)

Tools and notes for the Falcom Ys engine archives (`.na` / `.ni` / `.nu`) used by
*Ys: The Oath in Felghana* (Steam, app 207320). The same engine is shared with
*Ys VI* and *Ys Origin*.

This repository contains **no game data**. You need your own copy of the game.

---

## English

### 1. Getting Japanese text (the language switch)

The Steam release of *Ys: The Oath in Felghana* has no official Japanese text, and Steam does
not offer Japanese for it, but the Japanese data is still shipped. In `release/` there are two
archive sets:

| Name | Size | Contents |
|---|---|---|
| `data.na/.ni/.nu` (+ `data.no`) | ~910 MB, 13,383 entries | Full game data, Japanese text |
| `data_us.na/.ni/.nu` | ~25 MB, 1,785 entries | Optional English layer: English text, voice IDs and UI textures |

**Move `data_us.na`, `data_us.ni` and `data_us.nu` out of `release/`** (for example into a
backup folder). Do not rename anything else. The game then starts in Japanese: Japanese text,
Japanese menu images, and Japanese menu help lines.
Steam's "Verify integrity of game files" brings the files back.

Why this works (found by disassembling `ysf_win.exe`):

- At startup the exe asks Steam for the game language (`GetCurrentGameLanguage`) and compares it
  with `japanese`. It treats anything else as English mode.
- It then tries to open `release\data_us.na`. If that file does not exist, English mode is switched
  off again, and the overlay is not mounted (a missing `data_us.*` is not an error).
- The exe contains both an English and a Japanese table of menu help strings (for example
  "Alter the game's settings." and `システムの設定を行います。`) and picks one by that flag.

An older trick swaps the names of the two sets so that the big set is called `data_us.*`. That
gives Japanese data too, but `data_us.na` still exists, so the exe stays in English mode and some
text coming from the exe (such as the help line at the bottom of the Option screen) stays English.
If you used it, undo the swap first.

### 2. The speaker-name problem

With the overlay gone, the text is Japanese, but the very first speaker label still reads
**`Dogi`** instead of **`ドギ`**.

Cause: scripts refer to speakers only by cast ID (for example `C210_Move1`), and the engine
reads the display name from `MISC/CASTINFO.DAT`. In the Japanese base data, the record
`CAST_C210` (Dogi) already contains the English string `Dogi`. It is the only plain-ASCII
name in that table, so removing the overlay cannot fix it: the Japanese data itself has the
English name.

### 3. Fixing it with the script

Requires Python 3 only (standard library, no dependencies). The tool never edits files in
place: it writes a patched copy of the `.ni`/`.na` pair, with one `CASTINFO.DAT` entry changed
(4 bytes of text). All other entries and offsets stay identical.

```sh
# Run on the BIG (~910 MB) pair, data.*
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data.ni  patched/data  CAST_C210  ドギ

# Back up, then copy the two patched files over the originals
cp release/data.ni release/data.ni.orig
cp release/data.na release/data.na.orig
cp patched/data.ni patched/data.na release/
```

The output prefix (`patched/data`) must have the same base name as the pair it replaces.
Start a new game and check the opening speaker label.

Other commands:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # header / consistency check
python3 -I ys6fo_tool.py list     release/data.ni            # list entries
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # extract (reads sibling .na)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # dump XSO script text to UTF-8
```

### 4. Restoring the BGM type button (audio track selection)

The Steam version can switch the background-music arrangement (Oath / PC-88 / X68K / Custom). On
the Option screen this is a button between "標準に戻す" and "タイトル画面に戻る". With `data_us.*`
removed, the button is invisible but still clickable (a glow appears where it should be), and it
cycles the BGM when clicked. The logic is in the exe; only the button art is missing. It lives in
the overlay's `MENU/OPBTN.DDS`, not in the Japanese data.

The `bgm-button` command copies the four "BGM Type" button images from the overlay texture into
the Japanese texture. The Japanese labels on the rest of the screen stay untouched. You need the
overlay files you moved away (`data_us.ni` and `data_us.na`); the tool only reads them.

```sh
# Run on the current release/data.* (it may already contain the step 3 fix).
# backup/ is wherever you moved data_us.* to.
mkdir patched2
python3 -I ys6fo_tool.py bgm-button  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

Notes:

- The new buttons keep their English labels ("BGM Type: Oath", "BGM Type: PC-88", ...), because
  no Japanese artwork exists for them.
- The new texture is larger than the old one, so it is appended to the end of `data.na` (about
  0.4 MB bigger) and only that entry's index record changes. Nothing else moves.
- The command refuses to run if the buttons are already present.
- The "Voice Volume" button from the overlay texture is not restored, because the Japanese Option
  screen does not use it.

### Format notes

- `.ni` – index: 16-byte header (`NNI\0`, entry count, name-table size, 0), then 16-byte entries
  (id, size, offset, name offset) and the name table. Entries and names are lightly encrypted
  (the same scheme as the old PC releases).
- `.na` – concatenated data. Names ending in `.Z` are stored as `CRC32, size, zlib stream`.
- `.nu` – one 20-byte record per index entry: entry id plus a Windows `SYSTEMTIME` timestamp.
- `.xso` – script files (`XSR\0`): bytecode words plus a string table (Shift-JIS).

### Known issues / not done

- Only Dogi's cast name has been checked and fixed. Other English leftovers may exist.
- The tool cannot (yet) rebuild archives from scratch or convert edited text back to `.xso`.
- Tested only on Linux with the Steam version as of December 2026.

### Credits and license

The archive and XSO handling is a Python port of **ysext** 0.1.3b and **xsoext** 0.1.1b by
Luigi Auriemma (<https://aluigi.altervista.org/papers.htm>), licensed under GPLv2. This project is
therefore also under **GPL-2.0-or-later** (see `LICENSE`).

This is an unofficial fan tool, not affiliated with Nihon Falcom or the Steam release's publisher.
Use at your own risk and keep backups.

---

## 日本語

### 1. 日本語テキストにする方法(言語切り替え)

Steam 版『イースフェルガナの誓い』には公式の日本語テキストがなく、Steam 側にも日本語の選択肢は
ありませんが、日本語データ自体は同梱されています。`release/` には 2 組のアーカイブがあります。

| 名前 | サイズ | 内容 |
|---|---|---|
| `data.na/.ni/.nu`(+ `data.no`) | 約 910 MB・13,383 エントリ | ゲーム本体のデータ(日本語テキスト) |
| `data_us.na/.ni/.nu` | 約 25 MB・1,785 エントリ | 任意の英語レイヤー(英語テキスト、ボイス ID、UI テクスチャ) |

**`data_us.na`・`data_us.ni`・`data_us.nu` を `release/` の外へ移動**してください(バックアップ用
フォルダなど)。ほかのファイルの名前は変えません。これでゲームは日本語で起動し、テキスト・
メニュー画像・メニューのヘルプ文がすべて日本語になります。
Steam の「ゲームファイルの整合性を確認」で元に戻せます。

仕組み(`ysf_win.exe` を逆アセンブルして確認):

- 起動時に exe が Steam からゲームの言語(`GetCurrentGameLanguage`)を取得し、`japanese` と比較します。
  それ以外は英語モードとして扱います。
- 続いて `release\data_us.na` を開こうとします。ファイルが無ければ英語モードは再び解除され、
  オーバーレイもマウントされません(`data_us.*` が無くてもエラーにはなりません)。
- exe にはメニューのヘルプ文が英語版と日本語版の両方(例:"Alter the game's settings." と
  `システムの設定を行います。`)入っており、このフラグで切り替わります。

古い方法として、2 組の名前を入れ替えて大きい方を `data_us.*` にするやり方もあります。これでも
データは日本語になりますが、`data_us.na` が存在するため exe は英語モードのままで、exe 由来の
テキスト(オプション画面下部のヘルプ文など)が英語のまま残ります。この方法を使った場合は、
先に入れ替えを元に戻してください。

### 2. 話者名の問題

オーバーレイを外すとテキストは日本語になりますが、冒頭の話者名が **`ドギ`** ではなく
**`Dogi`** のままです。

原因:スクリプトは話者をキャスト ID(例:`C210_Move1`)でしか参照せず、表示名は
`MISC/CASTINFO.DAT` から読み込まれます。日本語の元データでも `CAST_C210`(ドギ)のレコードに
英語の文字列 `Dogi` が入っています(このテーブルで唯一の ASCII 名です)。日本語データ自体が
英語名なので、オーバーレイを外しても直りません。

### 3. スクリプトでの修正方法

Python 3 のみ必要です(標準ライブラリのみ)。このツールはファイルを直接上書きせず、
`CASTINFO.DAT` の 1 エントリ(テキスト 4 バイト)だけを書き換えた `.ni`/`.na` のコピーを出力します。
他のエントリとオフセットは変わりません。

```sh
# 大きい方(約 910 MB)の組 data.* に対して実行
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data.ni  patched/data  CAST_C210  ドギ

# バックアップしてから、修正済み 2 ファイルを上書き
cp release/data.ni release/data.ni.orig
cp release/data.na release/data.na.orig
cp patched/data.ni patched/data.na release/
```

出力プレフィックス(`patched/data`)は置き換える組と同じ名前にしてください。
新規ゲームを開始し、冒頭の話者名を確認してください。

その他のコマンド:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # ヘッダ/整合性チェック
python3 -I ys6fo_tool.py list     release/data.ni            # エントリ一覧
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # 展開(同名の .na を読む)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # XSO のテキストを UTF-8 で出力
```

### 4. BGM タイプ切り替えボタンの復元(音源選択)

Steam 版では BGM のアレンジ(Oath / PC-88 / X68K / Custom)を切り替えられます。オプション画面の
「標準に戻す」と「タイトル画面に戻る」の間にあるボタンがそれです。`data_us.*` を外すとボタンの
絵が表示されませんが、クリックはでき(本来の位置に光が出ます)、BGM が切り替わります。処理は
exe 側にあり、無いのはボタンの画像だけです。画像は日本語データではなく、オーバーレイの
`MENU/OPBTN.DDS` にあります。

`bgm-button` コマンドは、オーバーレイのテクスチャから 4 種類の「BGM Type」ボタン画像を日本語の
テクスチャへコピーします。画面のほかの日本語ラベルは変わりません。移動しておいたオーバーレイの
ファイル(`data_us.ni` と `data_us.na`)が必要です。ツールはそれらを読み取るだけです。

```sh
# 現在の release/data.* に対して実行(手順 3 の修正済みでも可)。
# backup/ は data_us.* を移動した先のフォルダ。
mkdir patched2
python3 -I ys6fo_tool.py bgm-button  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

注意:

- 追加されるボタンのラベルは英語のまま("BGM Type: Oath"、"BGM Type: PC-88" など)です。
  日本語版の画像は存在しません。
- 新しいテクスチャは元より大きいため、`data.na` の末尾に追記され(約 0.4 MB 増)、変わるのは
  そのエントリのインデックスだけです。ほかは移動しません。
- ボタンがすでに入っている場合、コマンドは実行を拒否します。
- オーバーレイのテクスチャにある「Voice Volume」ボタンは復元しません(日本語のオプション画面では
  使われないため)。

### 既知の問題・未対応

- 確認・修正したのはドギのキャスト名のみです。ほかにも英語の残りがある可能性があります。
- アーカイブの再構築や、編集したテキストの `.xso` への書き戻しは未実装です。
- 2026 年 12 月時点の Steam 版を Linux でのみ検証しています。

### クレジットとライセンス

アーカイブと XSO の処理は、Luigi Auriemma 氏の **ysext** 0.1.3b と **xsoext** 0.1.1b
(<https://aluigi.altervista.org/papers.htm>、GPLv2)の Python 移植です。そのため本プロジェクトも
**GPL-2.0-or-later** です(`LICENSE` 参照)。

非公式のファンツールであり、日本ファルコム等とは無関係です。自己責任で、バックアップを取ってご利用ください。

---

## 简体中文

### 1. 显示日文文本(语言切换)

《伊苏:菲尔盖纳的誓约》Steam 版没有官方日文文本,Steam 里也没有日语选项,但游戏里其实带有
日文数据。`release/` 目录下有两组归档:

| 名称 | 大小 | 内容 |
|---|---|---|
| `data.na/.ni/.nu`(+ `data.no`) | 约 910 MB,13,383 个条目 | 完整的游戏数据(日文文本) |
| `data_us.na/.ni/.nu` | 约 25 MB,1,785 个条目 | 可选的英文层:英文文本、语音 ID 和界面贴图 |

**把 `data_us.na`、`data_us.ni`、`data_us.nu` 移出 `release/` 目录**(例如放进备份文件夹),
其他文件不用改名。游戏随后会以日文启动:文本、菜单图片和菜单帮助提示行都是日文。
Steam 的“验证游戏文件完整性”可以把它们恢复回来。

原理(通过反汇编 `ysf_win.exe` 得到):

- 启动时 exe 会向 Steam 查询游戏语言(`GetCurrentGameLanguage`),并与 `japanese` 比较,
  不是日语就按英文模式处理。
- 随后它会尝试打开 `release\data_us.na`。如果该文件不存在,英文模式会被重新关闭,
  覆盖层也不会被挂载(缺少 `data_us.*` 不会报错)。
- exe 内置了英文和日文两套菜单帮助文字(例如 "Alter the game's settings." 和
  `システムの設定を行います。`),由这个标志位选择。

旧的做法是把两组文件的名字互换,让大的一组叫 `data_us.*`。这样数据虽然是日文,但
`data_us.na` 仍然存在,exe 依然处于英文模式,来自 exe 的文字(比如选项界面底部的帮助行)
仍是英文。如果用过这个办法,请先把改名还原。

### 2. 说话人名字问题

去掉覆盖层之后文本已是日文,但开场第一个说话人名字仍然显示为 **`Dogi`**,而不是 **`ドギ`**。

原因:脚本只通过角色 ID(例如 `C210_Move1`)引用说话人,显示的名字是从
`MISC/CASTINFO.DAT` 读取的。在日文原始数据里,`CAST_C210`(ドギ)这条记录本身就写着英文
`Dogi`(这是该表里唯一的纯 ASCII 名字)。日文数据本身就是英文名,所以去掉覆盖层也无法解决。

### 3. 用脚本修复

只需要 Python 3(仅标准库,无依赖)。该工具不会原地修改文件,而是输出一份修改后的
`.ni`/`.na` 副本,只改动 `CASTINFO.DAT` 的一个条目(4 个字节的文本),其余条目和偏移保持不变。

```sh
# 对大的那一组(约 910 MB)data.* 执行
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data.ni  patched/data  CAST_C210  ドギ

# 先备份,再用修复后的两个文件覆盖
cp release/data.ni release/data.ni.orig
cp release/data.na release/data.na.orig
cp patched/data.ni patched/data.na release/
```

输出前缀(`patched/data`)必须与要替换的那一组同名。然后开始新游戏,检查开场的说话人名字。

其他命令:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # 检查文件头/一致性
python3 -I ys6fo_tool.py list     release/data.ni            # 列出条目
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # 解包(读取同名 .na)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # 将 XSO 脚本文本导出为 UTF-8
```

### 4. 恢复 BGM 类型按钮(音轨选择)

Steam 版可以切换背景音乐的编曲(Oath / PC-88 / X68K / Custom)。在选项界面里,它是位于
“標準に戻す”和“タイトル画面に戻る”之间的按钮。移除 `data_us.*` 之后,这个按钮看不见,但仍然可以
点击(原位置会出现发光效果),点击后会切换 BGM。逻辑在 exe 里,缺的只是按钮的图片。图片
不在日文数据里,而在覆盖层的 `MENU/OPBTN.DDS` 中。

`bgm-button` 命令会把覆盖层贴图中的四个“BGM Type”按钮图像复制到日文贴图里,界面上其余的
日文标签保持不变。需要用到你之前移走的覆盖层文件(`data_us.ni` 和 `data_us.na`),工具只会读取它们。

```sh
# 对当前的 release/data.* 执行(其中可以已经包含第 3 步的修复)。
# backup/ 指你存放 data_us.* 的文件夹。
mkdir patched2
python3 -I ys6fo_tool.py bgm-button  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

注意:

- 新增按钮的标签仍是英文("BGM Type: Oath"、"BGM Type: PC-88" 等),因为没有对应的日文美术资源。
- 新贴图比原来的大,所以会追加到 `data.na` 末尾(约增大 0.4 MB),只有该条目的索引记录会改变,
  其他内容都不会移动。
- 如果按钮已经存在,命令会拒绝执行。
- 覆盖层贴图里的 “Voice Volume” 按钮没有恢复,因为日文选项界面不使用它。

### 已知问题 / 未完成

- 只检查并修复了ドギ的角色名,可能还有其他残留的英文。
- 暂不支持从零重建归档,也不支持把编辑后的文本写回 `.xso`。
- 仅在 Linux 上、针对 2026 年 12 月的 Steam 版测试过。

### 致谢与许可证

归档和 XSO 的处理是 Luigi Auriemma 的 **ysext** 0.1.3b 与 **xsoext** 0.1.1b
(<https://aluigi.altervista.org/papers.htm>,GPLv2)的 Python 移植版,因此本项目同样采用
**GPL-2.0-or-later**(见 `LICENSE`)。

这是非官方的爱好者工具,与日本 Falcom 及发行方无关。风险自负,请务必备份。

# ys6fo-tools

**English** · [日本語](#日本語) · [简体中文](#简体中文)

Tools and notes for the Falcom Ys engine archives (`.na` / `.ni` / `.nu`) used by
*Ys: The Oath in Felghana* (Steam, app 207320). The same engine is shared with
*Ys VI* and *Ys Origin*.

This repository contains **no game data**. You need your own copy of the game.

---

## English

### 1. The known language-switch trick

The Steam release of *Ys: The Oath in Felghana* has no official Japanese text, but the
Japanese data is still shipped. In `release/` there are two archive sets:

| Original name | Size | Contents |
|---|---|---|
| `data.na/.ni/.nu` (+ `data.no`) | ~910 MB, 13,383 entries | Full game data, Japanese text |
| `data_us.na/.ni/.nu` | ~25 MB, 1,785 entries | English layer: English text, voice IDs and UI textures |

To get Japanese text, **swap the names** of the two sets (`.na`, `.ni` and `.nu` files),
so that the big set is called `data_us.*` and the small set is called `data.*`.
Keep a backup of the originals first. Steam's "Verify integrity of game files" restores them.

### 2. The speaker-name problem

After the swap, the text is Japanese, but the very first speaker label still reads **`Dogi`**
instead of **`ドギ`**.

Cause: scripts refer to speakers only by cast ID (for example `C210_Move1`), and the engine
reads the display name from `MISC/CASTINFO.DAT`. In the Japanese base data, the record
`CAST_C210` (Dogi) already contains the English string `Dogi`. It is the only plain-ASCII
name in that table. So no rename trick can fix it, because the Japanese data itself has the
English name.

### 3. Fixing it with the script

Requires Python 3 only (standard library, no dependencies). The tool never edits files in
place: it writes a patched copy of the `.ni`/`.na` pair, with one `CASTINFO.DAT` entry changed
(4 bytes of text). All other entries and offsets stay identical.

```sh
# Run on the BIG (~910 MB) pair. After the swap above that is data_us.*
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data_us.ni  patched/data_us  CAST_C210  ドギ

# Back up, then copy the two patched files over the originals
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp patched/data_us.ni patched/data_us.na release/
```

The output prefix (`patched/data_us`) must have the same base name as the pair it replaces.
Start a new game and check the opening speaker label.

Other commands:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # header / consistency check
python3 -I ys6fo_tool.py list     release/data.ni            # list entries
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # extract (reads sibling .na)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # dump XSO script text to UTF-8
```

### Format notes

- `.ni` – index: 16-byte header (`NNI\0`, entry count, name-table size, 0), then 16-byte entries
  (id, size, offset, name offset) and the name table. Entries and names are lightly encrypted
  (the same scheme as the old PC releases).
- `.na` – concatenated data. Names ending in `.Z` are stored as `CRC32, size, zlib stream`.
- `.nu` – one 20-byte record per index entry: entry id plus a Windows `SYSTEMTIME` timestamp.
- `.xso` – script files (`XSR\0`): bytecode words plus a string table (Shift-JIS).

### Known issues / not done

- **Achievements** are reported not to work with the swapped setup. The 33 achievement names and
  the Steam/Galaxy calls live in the executable, not in the data files, and the scripts contain no
  achievement hooks in either set. The real cause is unknown.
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

### 1. 既知の言語切り替え方法

Steam 版『イースフェルガナの誓い』には公式の日本語テキストがありませんが、日本語データ自体は
同梱されています。`release/` には 2 組のアーカイブがあります。

| 元のファイル名 | サイズ | 内容 |
|---|---|---|
| `data.na/.ni/.nu`(+ `data.no`) | 約 910 MB・13,383 エントリ | ゲーム本体のデータ(日本語テキスト) |
| `data_us.na/.ni/.nu` | 約 25 MB・1,785 エントリ | 英語レイヤー(英語テキスト、ボイス ID、UI テクスチャ) |

2 組の名前(`.na`・`.ni`・`.nu`)を**入れ替え**て、大きい方を `data_us.*`、小さい方を
`data.*` にすると日本語テキストになります。必ず先に元ファイルをバックアップしてください。
Steam の「ゲームファイルの整合性を確認」で元に戻せます。

### 2. 話者名の問題

入れ替え後、テキストは日本語になりますが、冒頭の話者名が **`ドギ`** ではなく **`Dogi`** のままです。

原因:スクリプトは話者をキャスト ID(例:`C210_Move1`)でしか参照せず、表示名は
`MISC/CASTINFO.DAT` から読み込まれます。日本語の元データでも `CAST_C210`(ドギ)のレコードに
英語の文字列 `Dogi` が入っています(このテーブルで唯一の ASCII 名です)。日本語データ自体が
英語名なので、ファイル名の入れ替えでは直りません。

### 3. スクリプトでの修正方法

Python 3 のみ必要です(標準ライブラリのみ)。このツールはファイルを直接上書きせず、
`CASTINFO.DAT` の 1 エントリ(テキスト 4 バイト)だけを書き換えた `.ni`/`.na` のコピーを出力します。
他のエントリとオフセットは変わりません。

```sh
# 大きい方(約 910 MB)の組に対して実行。上記の入れ替え後は data_us.*
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data_us.ni  patched/data_us  CAST_C210  ドギ

# バックアップしてから、修正済み 2 ファイルを上書き
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp patched/data_us.ni patched/data_us.na release/
```

出力プレフィックス(`patched/data_us`)は置き換える組と同じ名前にしてください。
新規ゲームを開始し、冒頭の話者名を確認してください。

その他のコマンド:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # ヘッダ/整合性チェック
python3 -I ys6fo_tool.py list     release/data.ni            # エントリ一覧
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # 展開(同名の .na を読む)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # XSO のテキストを UTF-8 で出力
```

### 既知の問題・未対応

- スワップ後の構成では**実績**が機能しないという報告があります。33 個の実績名と
  Steam/Galaxy の呼び出しは実行ファイル内にあり、どちらのデータにもスクリプト側の実績処理は
  見つかりませんでした。原因は不明です。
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

### 1. 已知的语言切换方法

《伊苏:菲尔盖纳的誓约》Steam 版没有官方日文文本,但游戏里其实带有日文数据。`release/`
目录下有两组归档:

| 原始文件名 | 大小 | 内容 |
|---|---|---|
| `data.na/.ni/.nu`(+ `data.no`) | 约 910 MB,13,383 个条目 | 完整的游戏数据(日文文本) |
| `data_us.na/.ni/.nu` | 约 25 MB,1,785 个条目 | 英文层:英文文本、语音 ID 和界面贴图 |

把两组文件(`.na`、`.ni`、`.nu`)的名字**互换**,让大的一组叫 `data_us.*`、小的一组叫
`data.*`,即可显示日文。请先备份原文件;Steam 的“验证游戏文件完整性”可以恢复它们。

### 2. 说话人名字问题

互换之后文本已是日文,但开场第一个说话人名字仍然显示为 **`Dogi`**,而不是 **`ドギ`**。

原因:脚本只通过角色 ID(例如 `C210_Move1`)引用说话人,显示的名字是从
`MISC/CASTINFO.DAT` 读取的。在日文原始数据里,`CAST_C210`(ドギ)这条记录本身就写着英文
`Dogi`(这是该表里唯一的纯 ASCII 名字)。日文数据本身就是英文名,所以靠改文件名无法解决。

### 3. 用脚本修复

只需要 Python 3(仅标准库,无依赖)。该工具不会原地修改文件,而是输出一份修改后的
`.ni`/`.na` 副本,只改动 `CASTINFO.DAT` 的一个条目(4 个字节的文本),其余条目和偏移保持不变。

```sh
# 对大的那一组(约 910 MB)执行。按上面互换之后,它叫 data_us.*
mkdir patched
python3 -I ys6fo_tool.py patch-cast  release/data_us.ni  patched/data_us  CAST_C210  ドギ

# 先备份,再用修复后的两个文件覆盖
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp patched/data_us.ni patched/data_us.na release/
```

输出前缀(`patched/data_us`)必须与要替换的那一组同名。然后开始新游戏,检查开场的说话人名字。

其他命令:

```sh
python3 -I ys6fo_tool.py info     release/data.ni            # 检查文件头/一致性
python3 -I ys6fo_tool.py list     release/data.ni            # 列出条目
python3 -I ys6fo_tool.py extract  release/data.ni out '*.xso'  # 解包(读取同名 .na)
python3 -I ys6fo_tool.py xso2txt  out texts.txt              # 将 XSO 脚本文本导出为 UTF-8
```

### 已知问题 / 未完成

- 有反馈称互换后的配置下**成就**无法触发。33 个成就名称和 Steam/Galaxy 调用都在可执行文件里,
  两组数据中的脚本都没有成就相关的挂钩,真正原因未知。
- 只检查并修复了ドギ的角色名,可能还有其他残留的英文。
- 暂不支持从零重建归档,也不支持把编辑后的文本写回 `.xso`。
- 仅在 Linux 上、针对 2026 年 12 月的 Steam 版测试过。

### 致谢与许可证

归档和 XSO 的处理是 Luigi Auriemma 的 **ysext** 0.1.3b 与 **xsoext** 0.1.1b
(<https://aluigi.altervista.org/papers.htm>,GPLv2)的 Python 移植版,因此本项目同样采用
**GPL-2.0-or-later**(见 `LICENSE`)。

这是非官方的爱好者工具,与日本 Falcom 及发行方无关。风险自负,请务必备份。

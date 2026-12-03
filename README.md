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

### 4. Restoring the missing Option-screen buttons (BGM type and voice volume)

With `data_us.*` removed, two controls on the Option screen lose their artwork but keep working,
because their logic is in the exe and only the button images are missing. The images live in the
overlay's `MENU/OPBTN.DDS`, not in the Japanese data:

- the **BGM type** button between "標準に戻す" and "タイトル画面に戻る" (a glow, no button). Clicking
  it cycles the background-music arrangement: Oath / PC-88 / X68K / Custom;
- the **voice volume** slider (third slider, below "効果音のボリューム") without its label.

The voice slider is not useless in Japanese mode. The exe plays some English voice lines by itself,
independent of the scripts (the shop greeting, for example, and some boss lines), from the files in
`release/vo/`. They follow this slider and the `PlayVoice` / `VoiceVolume` keys in the `[audio]`
section of `ysf_win.ini`. To mute them, drag the slider to the minimum.

The `option-buttons` command copies the "Voice Volume" and the four "BGM Type" button images from
the overlay texture into the Japanese texture. The Japanese labels on the rest of the screen stay
untouched. You need the overlay files you moved away (`data_us.ni` and `data_us.na`); the tool only
reads them.

```sh
# Run on the current release/data.* (it may already contain the step 3 fix).
# backup/ is wherever you moved data_us.* to.
mkdir patched2
python3 -I ys6fo_tool.py option-buttons  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

Notes:

- The new buttons keep their English labels ("Voice Volume", "BGM Type: Oath", ...), because no
  Japanese artwork exists for them.
- The new texture is larger than the old one, so it is appended to the end of `data.na` (about
  0.44 MB bigger) and only that entry's index record changes. Nothing else moves.
- The command only adds what is missing, so it also works on data that already has the BGM Type
  buttons. It refuses to run if both are already present.

### 5. Ys VI (Steam): Japanese text

The Steam release of *Ys VI: The Ark of Napishtim* ships the Japanese game data (`data.*`, identical
to the DLsite release) plus an English overlay, `data_us.*`. The overlay holds the English text and
art **and** the Steam additions (achievements, the save-point warp, boss hooks, new images). Unlike
Felghana, the game does not start without `data_us.*`, so the trick from section 1 does not work.
Instead, `ys6-japanize` writes a new `data_us.*` that keeps the Steam additions but shows the
Japanese text and art again.

```sh
mkdir patched3
python3 -I ys6fo_tool.py ys6-japanize  release  patched3/data_us

# back up, then copy the three new files over the originals
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp release/data_us.nu release/data_us.nu.orig
cp patched3/data_us.ni patched3/data_us.na patched3/data_us.nu release/
```

The output prefix must be named `data_us`. The command never modifies the game folder.

Two more things are needed for the Japanese text to display correctly (tested with Proton on Linux;
I have not tried Windows):

1. **Move the Latin font away.** If `release/im04.dt` and `release/im04.fot` are present, the exe draws
   its text with its own Latin font ("Felghana") and reads the Japanese bytes one at a time as Latin
   characters, which shows up as garbage like `Ç¤µ½Ì`. Move both files out of `release/` (for example
   into a backup folder). The exe then falls back to MS PGothic with the Shift-JIS character set and
   the Japanese text displays. Steam's "Verify integrity of game files" brings the two files back.
2. **Set the hero's name.** The scripts write the hero's name as placeholders (`\x1` for the first
   name, `\x3` for the family name), and the exe fills them from `PlayerName` in `ys6_win.ini`, which
   holds `Adol Christin`, so the Japanese lines would say "Adol". With the game closed, change that
   line in the `[game]` section to `PlayerName="アドル クリスティン"`, with an ASCII space between the
   two parts. The file must contain **CP932** bytes, not UTF-8. Do not use `アドル＝クリスティン`: the exe
   turns it back into `Adol Christin`. Under Proton the file is at
   `compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini`:

   ```sh
   python3 - <<'EOF'
   import os
   p = os.path.expanduser("~/.local/share/Steam/steamapps/compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini")
   b = open(p, "rb").read()
   open(p + ".bak", "wb").write(b)
   open(p, "wb").write(b.replace(b'PlayerName="Adol Christin"', 'PlayerName="アドル クリスティン"'.encode("cp932")))
   EOF
   ```

- **Static mapping.** The work is done by `ys6_japanize_map.json`, made for one specific Steam build
  (the last Ys VI update on Steam is from April 2018). Entries that are only translation are replaced
  by the Japanese ones; for the 122 scripts that carry Steam additions, the overlay's code is kept and
  every text reference is re-pointed to its Japanese line.
- **Checksums.** The command refuses to run unless the SHA-256 of the three base indexes and the three
  overlay files match the ones the map was made for. It also checks the CRC32 of every entry it uses.
- **Provenance.** The map was generated by an LLM (Claude) comparing the Japanese and English scripts,
  with human review. It holds only entry names, code positions, string indices and checksums, no game
  text. It has not been proven correct for every line, so please report any English or misplaced line.
- **Limits.** The exe still runs in English mode while `data_us.*` exists, so a few messages built
  into the exe stay English (for example the file-error messages). The localization credits images
  are kept as they are.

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

### 4. オプション画面で欠けているボタンの復元(BGM タイプと音声ボリューム)

`data_us.*` を外すと、オプション画面の 2 つの項目は絵が表示されなくなりますが、機能は残ります。
処理は exe 側にあり、無いのはボタン画像だけだからです。画像は日本語データではなく、
オーバーレイの `MENU/OPBTN.DDS` にあります。

- 「標準に戻す」と「タイトル画面に戻る」の間の **BGM タイプ**ボタン(光だけでボタンが無い状態)。
  クリックすると BGM のアレンジが Oath / PC-88 / X68K / Custom と切り替わります。
- 「効果音のボリューム」の下の 3 本目のスライダー(**音声ボリューム**)。ラベルが表示されません。

音声スライダーは日本語モードでも無意味ではありません。exe は、スクリプトとは無関係に、いくつかの
英語ボイスを自分で再生します(たとえばショップのあいさつや、一部のボスの台詞)。ファイルは
`release/vo/` にあり、このスライダーと `ysf_win.ini` の `[audio]` セクションの `PlayVoice` /
`VoiceVolume` に従います。消したい場合はスライダーを最小にしてください。

`option-buttons` コマンドは、オーバーレイのテクスチャから「Voice Volume」と 4 種類の
「BGM Type」ボタン画像を日本語のテクスチャへコピーします。画面のほかの日本語ラベルは変わりません。
移動しておいたオーバーレイのファイル(`data_us.ni` と `data_us.na`)が必要です。ツールは読み取るだけです。

```sh
# 現在の release/data.* に対して実行(手順 3 の修正済みでも可)。
# backup/ は data_us.* を移動した先のフォルダ。
mkdir patched2
python3 -I ys6fo_tool.py option-buttons  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

注意:

- 追加されるボタンのラベルは英語のまま("Voice Volume"、"BGM Type: Oath" など)です。
  日本語版の画像は存在しません。
- 新しいテクスチャは元より大きいため、`data.na` の末尾に追記され(約 0.44 MB 増)、変わるのは
  そのエントリのインデックスだけです。ほかは移動しません。
- このコマンドは足りない分だけを追加するので、BGM Type ボタンが入っているデータにも使えます。
  両方がすでに入っている場合は実行を拒否します。

### 5. Ys VI(Steam):日本語テキスト

Steam 版『イース VI ナピシュテムの匣』には、日本語のゲームデータ(`data.*`。DLsite 版と同一)と、
英語オーバーレイ `data_us.*` が入っています。オーバーレイには英語のテキストと画像に加えて、
Steam 版での追加要素(実績、セーブポイントへのワープ、ボス処理、新規画像)が含まれます。
フェルガナと違い、`data_us.*` が無いとゲームが起動しないため、手順 1 の方法は使えません。
代わりに `ys6-japanize` が、Steam 版の追加要素はそのままに、日本語のテキストと画像に戻した
新しい `data_us.*` を作ります。

```sh
mkdir patched3
python3 -I ys6fo_tool.py ys6-japanize  release  patched3/data_us

# バックアップしてから、新しい 3 ファイルを上書き
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp release/data_us.nu release/data_us.nu.orig
cp patched3/data_us.ni patched3/data_us.na patched3/data_us.nu release/
```

出力プレフィックスは `data_us` にしてください。このコマンドはゲームのフォルダを変更しません。

日本語テキストを正しく表示するには、さらに次の 2 つが必要です(Linux の Proton で確認。Windows は未確認):

1. **ラテン文字フォントを退避する。** `release/im04.dt` と `release/im04.fot` があると、exe は独自の
   ラテン文字フォント(「Felghana」)でテキストを描画し、日本語のバイト列を 1 バイトずつラテン文字として
   読むため、`Ç¤µ½Ì` のような文字化けになります。この 2 ファイルを `release/` の外(バックアップ用
   フォルダなど)へ移動してください。すると exe は MS PGothic(Shift-JIS 文字セット)にフォールバックし、
   日本語が表示されます。
   Steam の「ゲームファイルの整合性を確認」で 2 ファイルは元に戻ります。
2. **主人公の名前を設定する。** スクリプトでは主人公の名前がプレースホルダ(名は `\x1`、姓は `\x3`)で
   書かれており、exe が `ys6_win.ini` の `PlayerName` から埋めます。初期値は `Adol Christin` なので、
   日本語の台詞が「Adol」になってしまいます。ゲームを終了した状態で、`[game]` セクションのその行を
   `PlayerName="アドル クリスティン"`(2 つの部分の間は半角スペース)に変更してください。ファイルは
   UTF-8 ではなく **CP932** のバイト列である必要があります。`アドル＝クリスティン` は使わないでください
   (exe が `Adol Christin` に戻してしまいます)。Proton では次の場所にあります:
   `compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini`

   ```sh
   python3 - <<'EOF'
   import os
   p = os.path.expanduser("~/.local/share/Steam/steamapps/compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini")
   b = open(p, "rb").read()
   open(p + ".bak", "wb").write(b)
   open(p, "wb").write(b.replace(b'PlayerName="Adol Christin"', 'PlayerName="アドル クリスティン"'.encode("cp932")))
   EOF
   ```

- **静的マッピング。** 処理は `ys6_japanize_map.json` が行います。特定の Steam ビルド向けに作られています
  (Ys VI の Steam 最終アップデートは 2018 年 4 月)。翻訳だけの違いのエントリは日本語版に置き換え、
  Steam の追加要素を含む 122 本のスクリプトは、オーバーレイのコードを残したまま、すべての
  テキスト参照を対応する日本語の行へ付け替えます。
- **チェックサム。** 元データの 3 つのインデックスとオーバーレイの 3 ファイルの SHA-256 が、マッピング作成時の
  ものと一致しない場合、コマンドは実行を拒否します。使用する各エントリの CRC32 も確認します。
- **出自。** マッピングは LLM(Claude)が日本語版と英語版のスクリプトを比較して生成し、人間が確認しました。
  エントリ名、コード上の位置、文字列の番号、チェックサムだけで、ゲームのテキストは含みません。
  すべての行の正しさが証明されているわけではないので、英語のまま残る行や位置のずれた行があれば
  報告してください。
- **制限。** `data_us.*` がある間、exe は英語モードのままなので、exe 内蔵のメッセージの一部
  (ファイルエラーの表示など)は英語のままです。ローカライズ担当のクレジット画像もそのまま残しています。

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

### 4. 恢复选项界面缺失的按钮(BGM 类型与语音音量)

移除 `data_us.*` 之后,选项界面上有两个控件会失去图片但仍然可用,因为它们的逻辑在 exe 里,
缺的只是按钮图片。图片不在日文数据里,而在覆盖层的 `MENU/OPBTN.DDS` 中:

- 位于“標準に戻す”和“タイトル画面に戻る”之间的 **BGM 类型**按钮(只有一团光,没有按钮)。
  点击它会在 Oath / PC-88 / X68K / Custom 之间切换背景音乐的编曲;
- “効果音のボリューム”下面第三个滑块(**语音音量**),没有标签。

日文模式下这个语音滑块并不是没用的。exe 会不经过脚本、自己播放一些英文语音(例如商店的招呼语,
以及部分 Boss 的台词),文件在 `release/vo/` 里。它们受这个滑块以及 `ysf_win.ini` 的
`[audio]` 段里的 `PlayVoice` / `VoiceVolume` 控制。想静音的话,把滑块拖到最小即可。

`option-buttons` 命令会把覆盖层贴图中的“Voice Volume”和四个“BGM Type”按钮图像复制到日文贴图里,
界面上其余的日文标签保持不变。需要用到你之前移走的覆盖层文件(`data_us.ni` 和 `data_us.na`),
工具只会读取它们。

```sh
# 对当前的 release/data.* 执行(其中可以已经包含第 3 步的修复)。
# backup/ 指你存放 data_us.* 的文件夹。
mkdir patched2
python3 -I ys6fo_tool.py option-buttons  release/data.ni  backup/data_us.ni  patched2/data

cp release/data.ni release/data.ni.orig2
cp release/data.na release/data.na.orig2
cp patched2/data.ni patched2/data.na release/
```

注意:

- 新增按钮的标签仍是英文("Voice Volume"、"BGM Type: Oath" 等),因为没有对应的日文美术资源。
- 新贴图比原来的大,所以会追加到 `data.na` 末尾(约增大 0.44 MB),只有该条目的索引记录会改变,
  其他内容都不会移动。
- 该命令只会补上缺少的部分,所以也可以用在已经有 BGM Type 按钮的数据上。如果两者都已存在,
  命令会拒绝执行。

### 5. Ys VI(Steam):日文文本

《伊苏 VI 纳比斯汀的方舟》Steam 版带有日文游戏数据(`data.*`,与 DLsite 版相同)和一个英文覆盖层
`data_us.*`。覆盖层里除了英文文本和图片,还有 Steam 版新增的内容(成就、存档点传送、Boss 相关处理、
新图片)。与菲尔盖纳不同,没有 `data_us.*` 游戏无法启动,所以第 1 节的方法在这里行不通。
`ys6-japanize` 会生成一份新的 `data_us.*`:保留 Steam 版的新增内容,但文本和图片恢复为日文。

```sh
mkdir patched3
python3 -I ys6fo_tool.py ys6-japanize  release  patched3/data_us

# 先备份,再用新的三个文件覆盖原文件
cp release/data_us.ni release/data_us.ni.orig
cp release/data_us.na release/data_us.na.orig
cp release/data_us.nu release/data_us.nu.orig
cp patched3/data_us.ni patched3/data_us.na patched3/data_us.nu release/
```

输出前缀必须叫 `data_us`。该命令不会修改游戏文件夹。

要让日文文本正确显示,还需要做两件事(在 Linux 的 Proton 下测试过,未试过 Windows):

1. **移走拉丁字体。** 如果 `release/im04.dt` 和 `release/im04.fot` 存在,exe 会用自带的拉丁字体
   ("Felghana")绘制文字,并把日文字节逐个当作拉丁字符读取,显示为 `Ç¤µ½Ì` 之类的乱码。
   请把这两个文件移出 `release/`(例如放进备份文件夹)。这样 exe 会退回到 MS PGothic(Shift-JIS
   字符集),日文就能正常显示。
   Steam 的“验证游戏文件完整性”会把这两个文件恢复回来。
2. **设置主角的名字。** 脚本里主角的名字写成占位符(名用 `\x1`,姓用 `\x3`),exe 从 `ys6_win.ini`
   的 `PlayerName` 读取并填入,默认值是 `Adol Christin`,所以日文台词里会出现“Adol”。
   在游戏关闭的状态下,把 `[game]` 段里的这一行改成 `PlayerName="アドル クリスティン"`(两部分之间用
   半角空格)。文件必须是 **CP932** 字节,而不是 UTF-8。不要使用 `アドル＝クリスティン`:exe 会把它
   改回 `Adol Christin`。在 Proton 下该文件位于
   `compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini`:

   ```sh
   python3 - <<'EOF'
   import os
   p = os.path.expanduser("~/.local/share/Steam/steamapps/compatdata/312540/pfx/drive_c/users/steamuser/Saved Games/FALCOM/ys6_win/ys6_win.ini")
   b = open(p, "rb").read()
   open(p + ".bak", "wb").write(b)
   open(p, "wb").write(b.replace(b'PlayerName="Adol Christin"', 'PlayerName="アドル クリスティン"'.encode("cp932")))
   EOF
   ```

- **静态映射。** 实际工作由 `ys6_japanize_map.json` 完成,它是为某一个特定的 Steam 版本制作的
  (Ys VI 在 Steam 上的最后一次更新是 2018 年 4 月)。只是翻译差异的条目直接换成日文版;
  对于带有 Steam 新增内容的 122 个脚本,保留覆盖层的代码,并把每一处文本引用改为指向对应的日文行。
- **校验和。** 只有当三个基础索引和三个覆盖层文件的 SHA-256 与制作映射时的一致,命令才会运行,
  否则拒绝执行。它还会检查所用每个条目的 CRC32。
- **来源。** 该映射由 LLM(Claude)对比日文版和英文版脚本生成,并经过人工确认。其中只有条目名、
  代码位置、字符串编号和校验和,不含游戏文本。它没有被证明对每一行都正确,
  如果发现仍是英文或位置不对的行,请反馈。
- **限制。** 只要存在 `data_us.*`,exe 就仍处于英文模式,所以 exe 内置的少量提示(例如文件错误
  提示)仍是英文;本地化制作人员的字幕图片原样保留。

### 已知问题 / 未完成

- 只检查并修复了ドギ的角色名,可能还有其他残留的英文。
- 暂不支持从零重建归档,也不支持把编辑后的文本写回 `.xso`。
- 仅在 Linux 上、针对 2026 年 12 月的 Steam 版测试过。

### 致谢与许可证

归档和 XSO 的处理是 Luigi Auriemma 的 **ysext** 0.1.3b 与 **xsoext** 0.1.1b
(<https://aluigi.altervista.org/papers.htm>,GPLv2)的 Python 移植版,因此本项目同样采用
**GPL-2.0-or-later**(见 `LICENSE`)。

这是非官方的爱好者工具,与日本 Falcom 及发行方无关。风险自负,请务必备份。

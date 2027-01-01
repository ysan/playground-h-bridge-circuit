# hardware: 回路図と基板 (KiCad)

KiCad で作る回路図と基板です。KiCad の環境 (ホストの KiCad と、コンテナの `kicad-cli`)、作業の流れ、`make` のコマンドを、ここにまとめています。

回路図、フットプリントの確認、基板の配置と配線 (アートワーク) など、KiCad の作業は全般を Claude Code に頼んで進めました。回路図や基板のファイルを Python のスクリプトで書き換え、`kicad-cli` の ERC、DRC と、PDF や画像にしたものを見て確かめる、というやり方です。どういう回路にするか、部品を何にするかを決めること、KiCad の GUI で見て確かめること、部品の向きなどの手直しは、自分で行っています。ブレッドボードとオシロで回路の動きを確かめるところ (`docs/`) が、このリポジトリの中心で、基板はその結果を形にしたものです。

| 基板 | 状態 | 説明 |
|---|---|---|
| [v1](h-bridge-v1/README.md) (100 x 80mm) | 製造して組み立て、正転・逆転を確認済み | 足つきの部品が中心。回路の説明もここ |
| [v2](h-bridge-v2/README.md) (65 x 55mm) | JLCPCB に注文済み (動作は未確認) | v1 と同じ回路を、表面実装の部品で小さくまとめ直したもの |

| ディレクトリ・ファイル | 中身 |
|---|---|
| `h-bridge-v1/`、`h-bridge-v2/` | 基板ごとのフォルダ。中の作りは同じ (下の表) |
| `Makefile` | コンテナの `kicad-cli` で、チェックや出力を行う。v1 と v2 で共通 |
| `netlist_summary.py` | ネットリストを、ネットごとの1行の一覧にする (`make netlist` から使う) |
| `tools/` | v1 と v2 で共通の道具。`sch_blocks.py`: 回路図のファイルを項目ごとに分けて直す、`inspect_pcb.py`: 基板の部品の一覧、`dsn_prefer_top.py`: 自動配線に、裏の層をなるべく使わせない |
| `out/` | 出力 (`make` で作る)。git には入れない |

基板ごとのフォルダの中:

| ファイル | 中身 |
|---|---|
| `README.md` | その基板の説明 |
| `h-bridge-v1.kicad_*` など | KiCad のプロジェクト、回路図、基板 |
| `h-bridge.pretty/` | 専用のフットプリント (KiCad の標準のライブラリにないもの)。`fp-lib-table` で、ライブラリの名前 `h-bridge` として読み込む |
| `bom.csv` | 部品表 (`make bom` で作る) |
| `images/` | README の画像 |
| `tools/` | その基板だけで使う道具 |

## KiCad の環境

| | どこで | 使うもの |
|---|---|---|
| GUI | ホスト | KiCad 10.0.8 (Flatpak) |
| CLI | コンテナ | `kicad-cli` (Docker イメージ `kicad/kicad:10.0.8`) |
| 自動配線 | コンテナ | Freerouting v2.6.0 (Docker イメージ `eclipse-temurin:25-jre` の Java で動かす) |
| ガーバーの確認 | コンテナ | gerbv (Docker イメージ `debian:stable-slim` に、`make gerber-check` のたびに入れる) |

```sh
# ホストに KiCad (GUI) を入れる
flatpak install flathub org.kicad.KiCad

# kicad-cli のコンテナのイメージを取ってくる (数 GB)
docker pull kicad/kicad:10.0.8

# 自動配線をするときだけ: Freerouting の本体と、Java のコンテナのイメージ
mkdir -p /tmp/freerouting
curl -L -o /tmp/freerouting/freerouting.jar \
  https://github.com/freerouting/freerouting/releases/download/v2.6.0/freerouting-2.6.0.jar
docker pull eclipse-temurin:25-jre
```

KiCad (GUI) で、このリポジトリのプロジェクト (例は v1) を開くには、リポジトリの一番上で次のようにします。アプリのメニューから起動して、「ファイル」→「プロジェクトを開く」で `.kicad_pro` を選んでも同じです。

```sh
flatpak run org.kicad.KiCad hardware/h-bridge-v1/h-bridge-v1.kicad_pro
```

- `flatpak update` をすると、KiCad も新しい版に上がります。版をそろえておくために、`flatpak mask org.kicad.KiCad` で固定しておきます (外すときは `flatpak mask --remove org.kicad.KiCad`)。
- Flatpak の KiCad は、部品の 3D モデル (`org.kicad.KiCad.Library.Packages3D`、約 3.4GB) も一緒に入ります。基板の 3D 表示を使わないなら、`flatpak uninstall org.kicad.KiCad.Library.Packages3D` で消せます。回路図と基板の作業には要りません。
- ホストとコンテナの KiCad は、**同じ版にそろえます**。KiCad のファイルの形式は版で変わり、新しい版で保存したファイルは、古い版では開けません。コンテナのタグは、`10.0` のような短い形ではなく、`10.0.8` と版まで書きます (短い形だと、後で中身が別の版に変わることがあるため)。
- GUI をコンテナで動かすと、画面の受け渡しが面倒で、操作も重くなるので、GUI はホストで使います。出力はコンテナで行い、誰がいつ出しても、同じ版の KiCad で同じ結果になるようにします。
- コンテナは、使うときだけ `docker run --rm` で起動し、終わったら消える使い方です (`make` やスクリプトの中で起動します)。
- スクリプトで基板のファイルを書き換えるときは、KiCad の基板エディタを保存して閉じておきます。開いたままだと、保存したときにスクリプトの変更を上書きしてしまいます (開いているあいだは `~h-bridge-v1.kicad_pcb.lck` ができる)。

## 作業の流れ (GUI と CLI の分担)

v1 を作ったときの流れです。v2 は、配置と配線もスクリプトで作りました ([v2 の手順](h-bridge-v2/README.md#ファイルを作り直す手順))。

| 順番 | 作業 | 行ったこと |
|---|---|---|
| 1 | 回路図 (`.kicad_sch`) を作る | Python のスクリプトで書き出した (スクリプトは残っていない)。小さな直しは `tools/sch_blocks.py` か GUI |
| 2 | 回路図のチェック (ERC)、つながりの確認、PDF | CLI: `make erc`、`make netlist`、`make pdf` (下の「回路図を作って確かめる流れ」) |
| 3 | フットプリントの確認と割り当て | データシートの外形図とくらべた ([v1 の README](h-bridge-v1/README.md#部品の形-フットプリント)) |
| 4 | 基板に部品を置く | 下書きを `h-bridge-v1/tools/place_draft.py` で入れ、GUI で直した |
| 5 | 配線する | Power の線をスクリプトで引き、残りを Freerouting ([v1 の README](h-bridge-v1/README.md#配線と裏の-gnd)) |
| 6 | 基板のチェック (DRC) | CLI: `make drc` (`--schematic-parity` で回路図との食い違いも見る) |
| 7 | ガーバー、ドリル、部品表を出す | CLI: `make gerber`、`make bom` |
| 8 | ガーバーを見て確かめる | CLI: `make gerber-check` (gerbv で絵にする)。最後に、注文の画面のプレビューで、工場が表と裏を正しく読んだかを見る |

## make のコマンド

`hardware/` で実行します。

| コマンド | すること | 出力 |
|---|---|---|
| `make upgrade` | 回路図のファイルを、KiCad の最新の形式に上げる | (回路図のファイルを書き換える) |
| `make erc` | 回路図のチェック (ERC)。違反があると、エラーで止まる | `out/h-bridge-v1-erc.rpt` |
| `make netlist` | ネットリストを出し、ネットごとの一覧にする | `out/h-bridge-v1.net`、`out/h-bridge-v1-nets.txt` |
| `make pdf` | 回路図を PDF にする | `out/h-bridge-v1-sch.pdf` |
| `make drc` | 基板のチェック (DRC と、回路図との食い違い)。ベタを塗り直してから調べる | `out/h-bridge-v1-drc.rpt` |
| `make gerber` | DRC のあと、ガーバー (7 層) とドリル (PTH、NPTH) を出し、zip にまとめる | `out/gerber/`、`out/h-bridge-v1-gerber.zip` |
| `make gerber-check` | ガーバーを、KiCad とは別の道具 (gerbv) で絵にする | `out/gerbv/top.png`、`out/gerbv/bottom.png` |
| `make bom` | 部品表。値とフットプリントが同じ部品を 1 行にまとめる | `h-bridge-v1/bom.csv` (git に入れる) |
| `make jlc PROJECT=h-bridge-v2` | JLCPCB に組み立ててもらうときの部品表と、部品の位置。回路図の `LCSC` の欄に番号がある部品だけが入る | `out/h-bridge-v2-jlc-bom.csv`、`out/h-bridge-v2-jlc-cpl.csv` |
| `make images` | v1 の README の画像に番号の印を付けて作る (`h-bridge-v1/tools/board_images.py`。ホストの ImageMagick と Pillow を使う) | `h-bridge-v1/images/*.png` |
| `make clean` | `out/` を消す | |

- プロジェクトは `make erc PROJECT=h-bridge-v2` のように選びます (既定は `h-bridge-v1`)。出力のファイル名も、プロジェクトの名前に変わります。
- コンテナのイメージは、`Makefile` の `KICAD_IMAGE` で決めています (既定は `kicad/kicad:10.0.8`)。

`out/h-bridge-v1-nets.txt` は、次のような一覧です。ネットの名前、つながっているピンの数、部品のピン (括弧の中はピンの名前) の順です。

```
+12V           17  C10.1 C13.1 C14.1 C3.1 C4.1 C5.1 C6.1 C7.1 C8.1 D1.2(A) D2.2(A) J1.1(Pin_1) Q1.2(D) Q3.2(D) U2.1(VCC) U3.1(VCC) U4.3(VI)
/HIN_A          3  R5.1 U1.2(PA4) U2.2(HIN)
/VS_A           7  C1.2 J2.2(Pin_2) Q1.3(S) Q2.2(D) R3.2 TP4.1(1) U2.6(VS)
```

## 回路図を作って確かめる流れ

v1 の回路図は、次の順で作りました。回路図を変えたときも、2〜5 をくり返して確かめます。

| 順番 | やること | コマンド | 確かめること |
|---|---|---|---|
| 1 | 回路図 (`.kicad_sch`) を書く | (テキストのファイルを書く、または GUI で編集する) | |
| 2 | ファイルの形式を、KiCad の最新に上げる | `make upgrade` | テキストで書いたときや、古い形式のときに使う |
| 3 | 回路図のチェック | `make erc` | 違反が 0 か |
| 4 | つながりを確かめる | `make netlist` | `out/h-bridge-v1-nets.txt` のネットごとの部品とピンが、設計の資料の接続表と合っているか。ERC は、つなぎ忘れなどは見つけるが、「つなぐ相手を間違えた」は見つけられないので、ここで確かめる |
| 5 | 見た目を確かめる | `make pdf` | 部品の番号や値、ラベルが、ほかの絵に重なっていないか |

PDF は、ふつうの PDF ビューアで開けます (`xdg-open out/h-bridge-v1-sch.pdf`)。

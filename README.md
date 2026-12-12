# playground-h-bridge-circuit

DCモーター用のHブリッジ回路を自作し、ATtiny1604 (tinyAVR 0-series) で制御しながら学ぶためのリポジトリです。
回路・ファームウェア・解説資料を段階的にまとめています。

回路の組み立てと測定は、自分の手で行っています。ファームウェアと資料は、Claude Code と対話しながら作りました。
オシロスコープで見た波形を一緒に読み解き、学びの記録として残しています。
AI との対話で作った説明には、誤りが含まれる可能性があります。部品の定格などは、データシートで確かめてください。

![ボリュームでデューティを変えたときの、中点 (黄) と HO (水色) の波形](docs/images/02/3-3-pot-mode.gif)

ボリュームを回して、PWM のデューティを変えたときの、ハーフブリッジの中点 (黄) と HO (水色) の波形です。モーターの速さも一緒に変わります ([02](docs/02-half-bridge-test.md) の 3-3、`v` コマンド)。

> 状態: 作成中。以下のロードマップに沿って順次追加します。

## ロードマップ

| # | テーマ | 回路 | ファームウェア | 資料 |
|---|--------|------|----------------|------|
| 00 | 開発環境の確認 (LED点滅、UART、メモリ配置、オシロ) | - | [firmware/00-blink](firmware/00-blink)、[firmware/00-uart](firmware/00-uart) | [docs/00-setup.md](docs/00-setup.md)、[docs/00-uart.md](docs/00-uart.md)、[docs/00-memory-map.md](docs/00-memory-map.md)、[docs/00-oscilloscope.md](docs/00-oscilloscope.md) |
| 01 | Hブリッジの基礎と、PWM・ADC の練習 (PA3 の LED のフェード、ボリュームの読み取り) | - | [firmware/01-pwm-led](firmware/01-pwm-led)、[firmware/01-pwm-led-intr](firmware/01-pwm-led-intr)、[firmware/01-adc-pot](firmware/01-adc-pot) | [docs/01-h-bridge-basics.md](docs/01-h-bridge-basics.md) |
| 02 | ハーフブリッジ (IRS2003 + 2SK4017)。モーターを一方向に回す | 段階 3 (モーター) まで確認済み | [firmware/02-half-bridge](firmware/02-half-bridge) (段階 3 まで動作確認) | [docs/02-half-bridge.md](docs/02-half-bridge.md)、[docs/02-half-bridge-firmware.md](docs/02-half-bridge-firmware.md) (ファームウェアの作り)、[docs/02-half-bridge-test.md](docs/02-half-bridge-test.md) (動作確認) |
| 03 | Hブリッジ (ハーフブリッジ2組) と、モーターの正転・逆転・ブレーキ | モーターを A と B の間につないで、正転・逆転・ブレーキを確認済み | [firmware/03-h-bridge](firmware/03-h-bridge) | [docs/03-h-bridge.md](docs/03-h-bridge.md)、[docs/03-h-bridge-test.md](docs/03-h-bridge-test.md) (動作確認) |
| 04 | PWMによる速度制御 (TCA0)。Sign-Magnitude と Lock-Antiphase の比較 | - | 未着手 | 未着手 |
| 05 | 電流検出・エンコーダによるフィードバック制御 (PID)。速度制御から位置制御へ (エンコーダ付きのモーターを別に用意する予定) | 未着手 | 未着手 | 未着手 |

回路構成の順序は予定であり、進めながら変更する可能性があります。

540 や 775 のような大きなモーターは、このハーフブリッジ (2SK4017、ブレッドボード) では電流が足りません。MOSFET の強化、基板化、電流保護 (05) の後の発展として扱う予定です。

## 使用部品

| 部品 | 型番 | 用途 |
|---|---|---|
| マイコン | ATtiny1604 (SOIC-14、変換基板に実装) | 制御 |
| ハーフブリッジゲートドライバ | IRS2003S (SOIC-8、変換基板を使用) | MOSFETの駆動。02 で1個、03 で2個 |
| Nch パワーMOSFET | 2SK4017(Q) (60V 5A、4V駆動) | スイッチ。02 で2個、03 で4個 |
| ショットキーバリアダイオード | SBM245L (45V 2A) | ブートストラップ (D_boot) |
| USBシリアル変換 | FT232RQ モジュール | UPDI書き込み、UART (printf) |
| 電源 | 安定化電源 (30V 12A) | モーター電源・ゲート電源 (12V で使用) |
| オシロスコープ | RIGOL DS1102Z-E (2チャンネル) | 波形の確認 ([docs/00-oscilloscope.md](docs/00-oscilloscope.md)) |
| モーター | 25GA-370 (12V、200RPM の減速ギア付き。エンコーダなし) | 02 の段階 3 から使用 |

IRS2003 は Infineon が新規設計に推奨していない品種で、2SK4017 も生産終了扱いの情報があります。
学習用として使っていますが、新規に作る場合は後継品 (IRS2007 など) の検討を勧めます。

## ディレクトリ構成

```
docker/     ビルド・書き込み用のDockerfile
firmware/   ATtiny1604のファームウェア (テーマごとにディレクトリ)
  common.mk   共通のビルド設定
  common/     共通の部品 (UART など)
docs/       解説資料
hardware/   回路図・基板データ (KiCad。[hardware/README.md](hardware/README.md))
tools/      資料の図の生成と、オシロの画面の取り込みのスクリプト
```

## 使用環境

- マイコン: ATtiny1604 (UPDIで書き込み)
- 書き込み: SerialUPDI (USB-シリアル変換 + ダイオード + 470Ω)。avrdudeを使用
- ビルド: avr-gcc / avr-libc (2.1以降が必要)。Dockerイメージで用意しています

セットアップの詳細は [docs/00-setup.md](docs/00-setup.md) を参照してください。

### 回路図と基板 (KiCad)

`hardware/` に、KiCad で回路図と基板を作ります。今は 03 の Hブリッジ (ハーフブリッジ2組と ATtiny1604) の回路図の下書きがあり、後からエンコーダや電流のセンサーを足していきます。

| | どこで | 使うもの |
|---|---|---|
| GUI | ホスト | KiCad 10.0.8 (Flatpak) |
| CLI | コンテナ | `kicad-cli` (Docker イメージ `kicad/kicad:10.0.8`) |

```sh
# ホストに KiCad (GUI) を入れる
flatpak install flathub org.kicad.KiCad

# kicad-cli のコンテナのイメージを取ってくる (数 GB)
docker pull kicad/kicad:10.0.8
```

KiCad (GUI) で、このリポジトリのプロジェクトを開くには、次のようにします。アプリのメニューから起動して、「ファイル」→「プロジェクトを開く」で `.kicad_pro` を選んでも同じです。

```sh
flatpak run org.kicad.KiCad hardware/h-bridge/h-bridge.kicad_pro
```

- `flatpak update` をすると、KiCad も新しい版に上がります。版をそろえておくために、`flatpak mask org.kicad.KiCad` で固定しておきます (外すときは `flatpak mask --remove org.kicad.KiCad`)。
- Flatpak の KiCad は、部品の 3D モデル (`org.kicad.KiCad.Library.Packages3D`、約 3.4GB) も一緒に入ります。基板の 3D 表示を使わないなら、`flatpak uninstall org.kicad.KiCad.Library.Packages3D` で消せます。回路図と基板の作業には要りません。

- ホストとコンテナの KiCad は、**同じ版にそろえます**。KiCad のファイルの形式は版で変わり、新しい版で保存したファイルは、古い版では開けません。コンテナのタグは、`10.0` のような短い形ではなく、`10.0.8` と版まで書きます (短い形だと、後で中身が別の版に変わることがあるため)。
- GUI をコンテナで動かすと、画面の受け渡しが面倒で、操作も重くなるので、GUI はホストで使います。出力はコンテナで行い、誰がいつ出しても、同じ版の KiCad で同じ結果になるようにします。

作業の流れと、それぞれを GUI と CLI のどちらで行うかは、次のとおりです。

| 順番 | 作業 | GUI / CLI |
|---|---|---|
| 1 | 回路図 (`.kicad_sch`) を作る | ― (テキストのファイルを直接書く) |
| 2 | 回路図のチェック (ERC) | CLI: `kicad-cli sch erc` |
| 3 | 回路図を PDF にして、見た目を確かめる | CLI: `kicad-cli sch export pdf` |
| 4 | 回路図の見た目を整える | GUI (回路図エディタ) |
| 5 | 部品の形 (フットプリント) の確認と割り当て | GUI (回路図エディタ) |
| 6 | 基板に部品を置き、配線する | GUI (基板エディタ) |
| 7 | 基板のチェック (DRC) | CLI: `kicad-cli pcb drc` |
| 8 | ガーバー、ドリル、部品表を出す | CLI: `kicad-cli pcb export gerbers`、`export drill`、`sch export bom` |
| 9 | ガーバーを見て確かめる | GUI (ガーバービューア) |

回路図のファイルは、テキストで直接書くので、つながりは正しくても、見やすい配置になるとは限りません。配線の線より、同じ名前どうしがつながる「ネットラベル」を多く使い、4 で見た目を整えます。基板の配置と配線 (6) は、GUI で行います。

CLI の作業は、`hardware/` で `make` を使います (`make erc`、`make netlist`、`make pdf` など)。`make` の中で、コンテナの `kicad-cli` を動かします。コマンドの一覧と、回路図を作って確かめる流れは、[hardware/README.md](hardware/README.md) にあります。

## クイックスタート

```sh
docker build -t avr-builder --build-arg UID=$(id -u) --build-arg GID=$(id -g) docker/

docker run -dit --name avr-builder-dev \
  -v $(pwd)/firmware:/home/builder/firmware:Z \
  -v /dev:/host-dev \
  --device-cgroup-rule='c 188:* rmw' \
  --group-add $(getent group dialout | cut -d: -f3) \
  --restart unless-stopped \
  avr-builder

# 常駐したコンテナに入る
docker exec -it avr-builder-dev bash
# コンテナ内で
cd firmware/00-blink
make
make flash PORT=/host-dev/ttyUSB0
```

コンテナに入らずに、ホストから直接実行することもできます。

```sh
docker exec avr-builder-dev make -C firmware/00-blink flash PORT=/host-dev/ttyUSB0
```

ホストの `/dev` を `/host-dev` として見せているので、起動後にUSBアダプタを抜き差ししても使えます。
`:Z` はSELinux用の指定で、SELinuxのない環境では無視されます。
詳細は [docs/00-setup.md](docs/00-setup.md) を参照してください。

## 注意

モーターや電源を扱う回路です。通電前の配線確認、電源の電流制限、
上下アームの同時ON (シュートスルー) の防止に注意してください。
本リポジトリの内容は学習目的であり、動作や安全性は保証しません。

## ライセンス

[MIT License](LICENSE)。コード、資料、回路図のすべてに適用します。

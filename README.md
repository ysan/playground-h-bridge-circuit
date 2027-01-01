# playground-h-bridge-circuit

DCモーター用のHブリッジ回路を自作し、ATtiny1604 (tinyAVR 0-series) で制御しながら学ぶためのリポジトリです。
回路・ファームウェア・解説資料を段階的にまとめています。

回路の組み立てと測定は、自分の手で行っています。ファームウェアと資料は、Claude Code と対話しながら作りました。
オシロスコープで見た波形を一緒に読み解き、学びの記録として残しています。
AI との対話で作った説明には、誤りが含まれる可能性があります。部品の定格などは、データシートで確かめてください。

| ブレッドボード | 基板 |
|---|---|
| ![ブレッドボードに組んだ Hブリッジ](docs/images/photos/breadboard.jpg) | ![組み立てた基板と 370 モーター](docs/images/photos/board-assembled.jpg) |
| Hブリッジの最終形 ([03](docs/03-h-bridge.md)) | 同じ回路を基板にしたもの ([v1](hardware/h-bridge-v1/README.md)) |

![PWM のデューティを変えてモーターの速度を制御しているときの波形](docs/images/02/3-3-pot-mode.gif)

PWM のデューティを可変にして、モーターの速度を制御しているときの波形です ([02](docs/02-half-bridge-test.md) の 3-3)。黄: 中点、水色: HO

> 状態: 作成中。以下のロードマップに沿って順次追加します。

## ロードマップ

| # | テーマ | 回路 | ファームウェア | 資料 |
|---|--------|------|----------------|------|
| 00 | 開発環境の確認 (LED点滅、UART、メモリ配置、オシロ) | - | [firmware/00-blink](firmware/00-blink)、[firmware/00-uart](firmware/00-uart) | [docs/00-setup.md](docs/00-setup.md)、[docs/00-uart.md](docs/00-uart.md)、[docs/00-memory-map.md](docs/00-memory-map.md)、[docs/00-oscilloscope.md](docs/00-oscilloscope.md) |
| 01 | Hブリッジの基礎と、PWM・ADC の練習 (PA3 の LED のフェード、ボリュームの読み取り) | - | [firmware/01-pwm-led](firmware/01-pwm-led)、[firmware/01-pwm-led-intr](firmware/01-pwm-led-intr)、[firmware/01-adc-pot](firmware/01-adc-pot) | [docs/01-h-bridge-basics.md](docs/01-h-bridge-basics.md) |
| 02 | ハーフブリッジ (IRS2003 + 2SK4017)。モーターを一方向に回す | 段階 3 (モーター) まで確認済み | [firmware/02-half-bridge](firmware/02-half-bridge) (段階 3 まで動作確認) | [docs/02-half-bridge.md](docs/02-half-bridge.md)、[docs/02-half-bridge-firmware.md](docs/02-half-bridge-firmware.md) (ファームウェアの作り)、[docs/02-half-bridge-test.md](docs/02-half-bridge-test.md) (動作確認) |
| 03 | Hブリッジ (ハーフブリッジ2組) と、モーターの正転・逆転・ブレーキ、PWM による速度制御 (Sign-Magnitude) | モーターを A と B の間につないで、正転・逆転・ブレーキを確認済み。基板 ([v1](hardware/h-bridge-v1/README.md)) でも正転・逆転を確認済み | [firmware/03-h-bridge](firmware/03-h-bridge) | [docs/03-h-bridge.md](docs/03-h-bridge.md)、[docs/03-h-bridge-test.md](docs/03-h-bridge-test.md) (動作確認) |
| 04 | 電流検出・エンコーダによるフィードバック制御 (PID)。速度制御から位置制御へ (エンコーダ付きの JGB37-520 を使う予定) | 未着手 | 未着手 | 未着手 |

回路構成の順序は予定であり、進めながら変更する可能性があります。

540 や 775 のような大きなモーターは、このハーフブリッジ (2SK4017) では電流が足りません。MOSFET の強化と電流保護 (04) の後の発展として扱う予定です。

## 使用部品

| 部品 | 型番 | 用途 |
|---|---|---|
| マイコン | ATtiny1604 (SOIC-14。ブレッドボードでは変換基板に実装) | 制御 |
| ハーフブリッジゲートドライバ | IRS2003S (SOIC-8。ブレッドボードでは変換基板に実装) | MOSFETの駆動。02 で1個、03 で2個 |
| Nch パワーMOSFET | 2SK4017(Q) (60V 5A、4V駆動) | スイッチ。02 で2個、03 で4個 |
| ショットキーバリアダイオード | SBM245L (45V 2A) | ブートストラップ (D_boot) |
| USBシリアル変換 | FT232RQ モジュール | UPDI書き込み、UART (printf) |
| 電源 | 安定化電源 (30V 12A) | モーター電源・ゲート電源 (12V で使用) |
| オシロスコープ | RIGOL DS1102Z-E (2チャンネル) | 波形の確認 ([docs/00-oscilloscope.md](docs/00-oscilloscope.md)) |
| モーター | JGA25-370 (12V、200RPM の減速ギア付き。エンコーダなし) | 02 の段階 3 から使用 |
| モーター | JGB37-520 (12V、333RPM の減速ギア付き。エンコーダ付き) | 03 の動作確認の 3-3 から使用 |

IRS2003 は Infineon が新規設計に推奨していない品種で、2SK4017 も生産終了扱いの情報があります。
学習用として使っていますが、新規に作る場合は後継品 (IRS2007 など) の検討を勧めます。

## ディレクトリ構成

```
docker/     ビルド・書き込み用のDockerfile
firmware/   ATtiny1604のファームウェア (テーマごとにディレクトリ)
  common.mk   共通のビルド設定
  common/     共通の部品 (UART など)
docs/       解説資料
hardware/   回路図・基板データ (KiCad。説明は hardware/README.md)
tools/      資料の図の生成と、オシロの画面の取り込みのスクリプト
```

## 使用環境

- マイコン: ATtiny1604 (UPDIで書き込み)
- 書き込み: SerialUPDI (USB-シリアル変換 + ダイオード + 470Ω)。avrdudeを使用
- ビルド: avr-gcc / avr-libc (2.1以降が必要)。Dockerイメージで用意しています

セットアップの詳細は [docs/00-setup.md](docs/00-setup.md) を参照してください。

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

## 回路図と基板 (KiCad)

`hardware/` に、KiCad で 03 の Hブリッジ (ハーフブリッジ2組と ATtiny1604) の回路図と基板を作り、JLCPCB で製造しました。GUI はホストの KiCad 10.0.8 (Flatpak)、チェックや出力はコンテナの `kicad-cli` で行います。KiCad の作業 (回路図、基板の配置と配線 (アートワーク) など) は、全般を Claude Code に頼んで進めました。環境の作り方、作業の流れ、`make` のコマンドは、[hardware/README.md](hardware/README.md) にまとめています。

<img src="docs/images/photos/board-bare.jpg" width="480" alt="JLCPCB から届いた v1 の基板 (部品を付ける前)">

JLCPCB から届いた v1 の基板です (部品を付ける前)。

同じ回路を表面実装の部品で小さくまとめ直した v2 (65 x 55mm) も設計し、JLCPCB に注文しました (2027-01-01。届くのを待っています)。基板ごとの説明は [v1](hardware/h-bridge-v1/README.md)、[v2](hardware/h-bridge-v2/README.md) にあります。

## 注意

モーターや電源を扱う回路です。通電前の配線確認、電源の電流制限、
上下アームの同時ON (シュートスルー) の防止に注意してください。
本リポジトリの内容は学習目的であり、動作や安全性は保証しません。

## ライセンス

[MIT License](LICENSE)。コード、資料、回路図のすべてに適用します。

# 00. 開発環境のセットアップ

## 必要なもの

- ATtiny1604 (14pin) とブレッドボード等
- UPDI書き込み手段: SerialUPDI (USB-シリアル変換アダプタ + ダイオード + 470Ω。下記参照)
- Docker (または Podman)

## ATtiny1604 のピン配置 (SOIC-14)

上から見た図で、左上の `*` が1番ピンです。

```
                    ATtiny1604
                +------\_/------+
             VCC  1 |*          | 14  GND
 SS  WO4     PA4  2 |           | 13  PA3  WO3  SCK
     WO5     PA5  3 |           | 12  PA2       MISO
             PA6  4 |           | 11  PA1       MOSI
             PA7  5 |           | 10  PA0       UPDI
 RXD         PB3  6 |           |  9  PB0  WO0  SCL
 TXD WO2     PB2  7 |           |  8  PB1  WO1  SDA
                +---------------+
```

- `WO0`〜`WO5` は TCA0 の波形出力 (PWM) です。`WO3`〜`WO5` は TCA0 の分割モードでのみ出力されます。
- `SS`/`SCK`/`MISO`/`MOSI` は SPI、`SDA`/`SCL` は I2C (TWI)、`RXD`/`TXD` は USART0 の既定のピンです。
- PA2 には TCA0 の出力がありません。

参考: [Arduino フォーラムのピン配置図](https://europe1.discourse-cdn.com/arduino/optimized/4X/2/3/1/231ff543f32f67bfcaad4b65606ae69ff396c59e_2_690x243.png)。
TCA0 の出力ピンは [Microchip: TCA Pin Positions](https://onlinedocs.microchip.com/oxy/GUID-ACE76F82-8072-410B-AFA7-16B2BF7B4CBA-en-US-8/GUID-9E1155F0-F789-41FC-B240-9CAE98BBDC61.html) で確認しました。

### このリポジトリでのピンの使い方

| ピン | 用途 | 使うサンプル |
|---|---|---|
| PA0 (10番) | UPDI (書き込み) | 全て |
| PA2 (12番)、PA3 (13番) | LED。02 と 03 では動作中の目印 (PA2) と状態表示 (PA3) に使う | 00、01、02、03 |
| PA4 (2番) | IRS2003 の HIN (TCA0 WO4)。03 では A の組 | 02、03 |
| PA5 (3番) | IRS2003 の /LIN (TCA0 WO5)。03 では A の組 | 02、03 |
| PB0 (9番) | 2組目の IRS2003 (B) の HIN (TCA0 WO0) | 03 |
| PB1 (8番) | 2組目の IRS2003 (B) の /LIN (TCA0 WO1) | 03 |
| PA6 (4番) | ADC (AIN6)。ボリュームのワイパー (01 は半固定 10kΩ の TSR-3386T、02 は B カーブ 2kΩ) | 01-adc-pot、02・03 (`v` コマンド) |
| PB2 (7番)、PB3 (6番) | UART (USART0 の TXD、RXD)。デバッグ用の printf ([00-uart.md](00-uart.md)) | 00-uart、以降 |

## ビルド環境

tinyAVR 0/1/2 シリーズは avr-libc 2.1 以降が必要です。
Debian bookworm のパッケージでは古いため、`docker/Dockerfile` では trixie を使っています。

```sh
docker build -t avr-builder --build-arg UID=$(id -u) --build-arg GID=$(id -g) docker/
docker run -dit --name avr-builder-dev \
  -v $(pwd)/firmware:/home/builder/firmware:Z \
  -v /dev:/host-dev \
  --device-cgroup-rule='c 188:* rmw' \
  --group-add $(getent group dialout | cut -d: -f3) \
  --restart unless-stopped \
  avr-builder
```

コンテナは常駐させ、必要なときに `docker exec` で入ります。

```sh
docker exec -it avr-builder-dev bash                   # コンテナに入る
docker exec avr-builder-dev make -C firmware/00-blink  # 入らずに実行する
```

- `-dit` で常駐させます。`-d` だけだと、端末がないためbashがすぐ終了します。
- `-v` や `--device-cgroup-rule` は起動後に追加できません。変更する場合は `docker rm -f avr-builder-dev` で消して作り直します。
- `:Z` はSELinux用の指定です。SELinux環境でbind mountが拒否されるのを防ぎます。SELinuxのない環境では無視されます。
- ホストの `/dev` を `/host-dev` として見せています。`--device` と違い、コンテナ起動後にUSBアダプタを抜き差ししても使えます。`/dev` ではなく別の場所にマウントするのは、コンテナ自身の `/dev` (`/dev/pts` など) を上書きしないためです。
- `--device-cgroup-rule` はデバイスへのアクセス許可です。`188` はttyUSBのmajor番号で、ttyACMなら `166` です。
- `--group-add` にはホスト側の `dialout` グループのgidを渡します。
- Podman (rootless) ではcgroupルールが使えません。`--group-add keep-groups` で動くことが多いです。

## SerialUPDI の配線

[burariweb.info の解説](https://burariweb.info/wp-content/uploads/2023/06/arduino-updi-writing-method-37.png) の回路を参考にしています。
FT232RQ モジュール (FTDI の USB-シリアル変換) を使い、TXDとRXDを次のようにまとめてUPDIピンにつなぎます。

```
USB-TTL                                  ATtiny1604
  RXD -------------+------[ 470Ω ]------- UPDI (PA0)
                   |
  TXD ------|<------+                     (ダイオード: 線の側 = カソードがTXD)
  VCC ------------------------------------ VCC
  GND ------------------------------------ GND
```

UPDIは1本の線で送受信する半二重通信なので、TXDはダイオードを介して合流させ、RXDで自分の送信波形も読み戻します。
FT232RQ モジュールのVCC出力は5V固定で、ATtiny1604もこの5Vで動かします。
モジュールの切替スイッチは、信号線 (TXD/RXD) の電圧を選びます。ATtiny1604が5Vで動くため、信号線も5Vに合わせます (出荷時の設定から変更)。信号線が3.3Vのままだと、UPDIの入力がHighと認識される電圧 (電源の約70% = 3.5V) に届かず、書き込みが不安定になる可能性があります。
02 以降でクロックを20MHzにするためにも、電源5Vが前提です (tinyAVR 0-series は、20MHz 動作に 4.5V 以上が必要。データシートで要確認)。

## UPDI の通信をオシロで見る

UPDI の線を、オシロで観測した記録です (2026-11-20)。書き込みに必要な手順ではありません。オシロの使い方は [00-oscilloscope.md](00-oscilloscope.md) にあります。

### つなぎ方と設定

| チャンネル | プローブ | 見えるもの |
|---|---|---|
| CH1 | FT232RQ の TXD (ダイオードの手前) | PC の送信だけ |
| CH2 | ATtiny1604 の PA0 (10番) | 線の上の全部 (PC の送信 + ATtiny の返事) |

CH2 にあって CH1 にない文字が、ATtiny の返事です。

- 縦軸は CH1、CH2 とも 2V/div。時間軸は 20ms/div で、トリガの位置を左に寄せる (POSITION 100ms)
- トリガは CH2 の立ち下がり、2.5V、シングル
- メモリの深さ (Acquire → Mem Depth) は 12M 点にする (25MSa/s で約 0.48 秒分)
- オシロが待ち受けになったら、`avrdude -p t1604 -c serialupdi -P /host-dev/ttyUSB0 -v` (シグネチャを読むだけ) を実行する

止めたあとは、つまみ (HORIZONTAL の SCALE、POSITION) で、メモリのデータを拡大して見られます。取り直す必要はありません。

### 全体

| | プローブ | 色 | 縦軸 |
|---|---|---|---|
| CH1 | FT232RQ の TXD (ダイオードの手前) | 黄 | 2V/div |
| CH2 | ATtiny1604 の PA0 (10番) | 水色 | 2V/div |

時間軸 20ms/div、トリガは CH2 の立ち下がり、2.5V

![avrdude -v の全体](images/00/updi-overview.png)

縦の線の1本1本が、数文字のかたまりです。メモリのデータ (40ns ごと) を、UART の文字 (115200bps、8ビット、偶数パリティ、ストップビット2つ) として読み解くと、次のやりとりでした。106文字すべて、パリティとストップビットの誤りはありませんでした。

| 時刻 | PC → ATtiny | ATtiny → PC | 意味 |
|---|---|---|---|
| 0ms | `00` | | avrdude がポートを開いたときの合図 |
| 2.6ms | `55 C3 08` | | `55` は同期の文字 (以下、毎回これから始まる)。UPDI の設定を書く |
| 18ms | `55 C2 80` | | 同じく設定 (文字と文字の間を少し空ける) |
| 34ms | `55 80` | `20` | UPDI の状態を読む |
| 50ms | `55 8B` | `82` | システムの状態を読む |
| 66ms | `55 E6` | `tinyAVR P:0D:0-3M2 (00.59B03.0)` | ID の文字列 (SIB、32バイト) を読む |
| 82〜131ms | (34〜50ms までの4つを、もう一度) | | |
| 146ms | `55 E0` + `20 67 6F 72 50 4D 56 4E` | | 書き込みモードの鍵を送る。逆から読むと `NVMProg ` |
| 178ms | `55 87` | `10` | 鍵が受け付けられた |
| 194〜210ms | `55 C8 59` → `55 C8 00` | | リセットをかけて、放す |
| 226〜317ms | `55 8B` × 6回 | `21 01 01 08 08 08` | 書き込みモードに入るまで待つ (`08` で準備完了) |
| 322ms | `55 04 00 11` | `1E` | 番地 `0x1100` を読む (シグネチャの1バイト目) |
| 338ms | `55 04 01 11` | `94` | `0x1101` を読む (2バイト目) |

シグネチャの3バイト目 (`25`) は、取り込んだ時間の外で、入っていません。

時間について、気づいたこと:

- やりとりの間が、毎回 約 15ms 空いている。FT232RQ が受け取った文字を PC に渡すまでの待ち時間 (16ms 単位) によるもので、`avrdude -v` の時間の大半は、この待ち時間
- ATtiny が返事をするまで、PC の送信の終わりから 約 1.1ms 空く。UPDI は、送る向きが変わるときに、決まった時間だけ線を休ませる (ガードタイム、最初の値は 128ビット分 = 128 × 8.68µs ≈ 1.11ms)
- SIB の文字の間隔は 0.12ms で、PC の送信 (0.10ms) より 2ビット分 長い。18ms の `C2 80` で、文字の間を空ける設定をしたため

### 1つのやりとり (`55 80` → `20`)

| | プローブ | 色 | 縦軸 |
|---|---|---|---|
| CH1 | FT232RQ の TXD (ダイオードの手前) | 黄 | 2V/div |
| CH2 | ATtiny1604 の PA0 (10番) | 水色 | 2V/div |

時間軸 200µs/div、トリガは CH2 の立ち下がり、2.5V (止めた後に拡大)

![55 80 と、その返事の 20](images/00/updi-exchange.png)

左のかたまりが PC の `55 80` (CH1 と CH2 の両方)、右のかたまりが ATtiny の `20` (CH2 だけ) です。間の約 1.1ms がガードタイムです。CH1 に出ている細いとげは、CH2 の変化が乗ったものです。

### ビット

UART は、1文字を「スタート (0)、データ8ビット (下位から)、パリティ、ストップ (1) × 2」の順に送ります。1ビットは 8.68µs です。

| | プローブ | 色 | 縦軸 |
|---|---|---|---|
| CH1 | FT232RQ の TXD (ダイオードの手前) | 黄 | 2V/div |
| CH2 | ATtiny1604 の PA0 (10番) | 水色 | 2V/div |

時間軸 20µs/div、トリガは CH2 の立ち下がり、2.5V (止めた後に拡大)

![PC の 55 と 80 の前半](images/00/updi-bits-55-80.png)

```
0x55 = 0101 0101 → 下位から 1,0,1,0,1,0,1,0
  idle ‾‾|_|‾|_|‾|_|‾|_|‾|___|‾‾‾|________________ ...
         S  0 1 2 3 4 5 6  7 P  stop   0x80 のスタート + 0〜6ビット目 (全部 0、約 69µs)
```

- 0 と 1 が交互に並ぶ `0x55` で、ATtiny はボーレートを合わせる (同期の文字)
- `0x55` の 1 は4個 (偶数) なので、偶数パリティは 0。7ビット目とパリティの Low がつながる

| | プローブ | 色 | 縦軸 |
|---|---|---|---|
| CH1 | FT232RQ の TXD (ダイオードの手前) | 黄 | 2V/div |
| CH2 | ATtiny1604 の PA0 (10番) | 水色 | 2V/div |

時間軸 20µs/div、トリガは CH2 の立ち下がり、2.5V (止めた後に拡大)

![ATtiny の返事の 20](images/00/updi-bits-20.png)

```
0x20 = 0010 0000 → 下位から 0,0,0,0,0,1,0,0
  ‾‾‾|__________|‾|____|‾‾‾‾‾‾‾
     S 0 1 2 3 4  5  6 7  P stop
```

- Low 52µs (6ビット)、High 9µs (1ビット)、Low 17µs (2ビット) と、計算どおりに並ぶ
- 1 が1個 (奇数) なので、パリティは 1

### 立ち上がりと立ち下がり

メモリのデータから、10% と 90% を横切る時間を計算しました (細かさは 40ns)。

| 送り手 | 見た場所 | 立ち上がり | 立ち下がり |
|---|---|---|---|
| PC | CH1 (TXD)、CH2 (PA0) | 80ns 以下 | 80ns 以下 |
| ATtiny | CH2 (PA0) | 160〜240ns | 260〜320ns |

- PC が High に戻すとき、ダイオードは切れるので、線を引き上げるのは内蔵のプルアップ (弱い) だけのはず。それでも PA0 の立ち上がりは速かった。切れたダイオードも小さなコンデンサ (接合容量) として働き、TXD の 0V → 5V の変化を線に伝えているためと考えている (未確認)。ATtiny が送っている間に CH1 に出るとげも、同じ容量を通ったものと考えると合う
- ATtiny の返事は、PC の送信より数倍遅い。UPDI ピンの出力が弱めなのか、470Ω の先の容量が効いているのかは、未確認。どちらにしても 1ビット (8.68µs) の 3% 程度で、通信には影響しない

## ビルドと書き込み

コンテナ内で実行します。

```sh
cd firmware/00-blink
make                              # blink.hex を生成
make flash PORT=/host-dev/ttyUSB0 # UPDIで書き込み
```

チップを変える場合は `MCU` と `PART` の両方を指定します (詳細は `firmware/common.mk` の冒頭)。

```sh
make MCU=attiny404 PART=t404
```

`make` のときに表示される `Program` と `Data` (フラッシュと SRAM の使用量) の意味や、ビルドしたプログラムがメモリのどこに置かれるかは、[00-memory-map.md](00-memory-map.md) にあります。

## サンプルの配線と動作

| サンプル | 配線 | 動作 |
|---|---|---|
| `00-blink` | PA2・PA3 に LED のアノード。カソードはまとめて 470Ω を通して GND へ | 2個のLEDを0.3秒ずつ交互に点灯 |
| `00-uart` | FT232RQ を UART の配線にする ([00-uart.md](00-uart.md)) | 1秒ごとにカウンタを送信し、受信した文字を送り返す |
| `01-pwm-led` | 00-blink と同じ配線 (PA2、PA3 に LED) | PA3 のLEDを PWM でフェード (約1秒で明るく、約1秒で暗く)。PA2 のLEDは、フェード1往復 (約2秒) ごとに点灯と消灯を切り替え |
| `01-pwm-led-intr` | 00-blink と同じ配線。UART も使う ([00-uart.md](00-uart.md)) | 01-pwm-led と同じ動きを、タイマ割り込み (TCB0、1ms ごと) で実現。UART で受け取った文字を送り返す (英小文字は大文字にする。Enter でフェードの往復回数を表示) |
| `01-adc-pot` | 00-blink と同じ LED に加えて、半固定ボリューム (10kΩ、TSR-3386T) の真ん中のピン (ワイパー) を PA6 (4番) へ、両端を +5V と GND へ。UART も使う | ボリュームの位置で PA3 の LED の明るさが変わる。0.2秒ごとに ADC の値 (0〜1023)、電圧、PWM の割合を UART に表示 |

02 と 03 の配線と動作は、それぞれの資料 ([02-half-bridge.md](02-half-bridge.md)、[03-h-bridge.md](03-h-bridge.md)) と、動作確認の記録にあります。

- `00-blink` は同時に光るLEDが1個だけなので、抵抗は共通の1本で足ります。
- `01-pwm-led` の PWM は、TCA0 の WO3 (PA3) から出します。PA2 には TCA0 の出力がないため、PA2 のLEDはフェードできず、点灯と消灯だけです。
- `01-adc-pot` の半固定ボリュームは、両端のどちらを +5V にしても動きます。回す向きと値が増える向きが逆なら、両端の2本を入れ替えます (ピンの番号は、どちらから見るかで分かりにくいため、回して確かめるのが確実です)。
- `01-pwm-led` では PA2 と PA3 が同時に光るので、抵抗は LED ごとに入れるのが本来の形です。共通の抵抗1本のままでも壊れませんが、PA3 が明るいとき、PA2 が少し暗くなります。

## 書き込みがうまくいかないとき

- まず接続だけ確認する: `avrdude -p t1604 -c serialupdi -P /host-dev/ttyUSB0 -v`。`device signature = 0x1e9425` と出れば、配線と書き込み環境は正常です。
- `/dev/ttyUSB0` が出ない場合は、**充電専用のUSBケーブル**(データ線が入っていないもの)の可能性があります。見た目では区別できません。FT232RQ モジュールをつないだ状態で確認します。

  ```sh
  lsusb | grep -i ftdi   # FTDIのデバイスが見えれば、データ線は生きている
  ls /dev/ttyUSB*        # 出れば、認識されている
  ```

  `lsusb` に出なければ、データ対応のケーブルに替えます。`lsusb` に出るのに `/dev/ttyUSB0` がなければ、ケーブルではなくドライバの問題です。長いケーブルやハブ経由では、認識が不安定になることもあります。
- ボーレートを変える (指定しない場合はavrdudeの既定値):

  ```sh
  # avrdudeを直接使う場合
  avrdude -p t1604 -c serialupdi -P /host-dev/ttyUSB0 -b 57600 -v

  # make flash の場合
  make flash PORT=/host-dev/ttyUSB0 BAUD=57600
  ```

  動作確認した範囲 (FT232RQ + ダイオード + 470Ω、`00-blink` の書き込みと照合まで):

  | ボーレート | 結果 |
  |---|---|
  | 9600, 19200, 38400, 57600, 115200, 153600, 230400, 345600 | 成功 |
  | 460800, 921600 | 失敗 (`UPDI link initialization failed`) |

  配線の長さやアダプタによって上限は変わるため、目安として扱ってください。
- `ttyUSB0` の番号が変わる場合は、`ls /dev/serial/by-id/` で固有のパスを調べ、`PORT=/host-dev/serial/by-id/...` を指定します。
- 開けない場合は、ホスト側で `ls -l /dev/ttyUSB0` を見て所有グループを確認し、`--group-add` に合わせます。

## 次に読む資料

書き込んだプログラムと PC の間で文字をやりとりする (UART、printf) 方法は、[00-uart.md](00-uart.md) にあります。

ビルドしたプログラムが、フラッシュと SRAM のどこに置かれるかは、[00-memory-map.md](00-memory-map.md) にあります。

波形の確認に使うオシロスコープの使い方 (画面の取り込みなど) は、[00-oscilloscope.md](00-oscilloscope.md) にあります。

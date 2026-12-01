# 02. ハーフブリッジのファームウェアの作り

[`firmware/02-half-bridge/main.c`](../firmware/02-half-bridge/main.c) の作りを、図で説明します。コマンドの一覧とピンの割り当ては、[設計の資料](02-half-bridge.md) の 6 章にあります。

## 1. レジスタ

この資料に出てくるレジスタの、読み方と書き方です。

### 1.1 レジスタとは

マイコンの周辺回路 (PORTA、TCA0、TCB0、ADC0、USART0 など) は、メモリの決まった番地から、レジスタが順に並んだかたまりです。レジスタに値を書くと、周辺回路の動きが変わり、読むと、周辺回路の状態が分かります。avr-libc は、それを C の構造体として定義しているので、`TCA0.SPLIT.CTRLB` のように、名前で書けます。

```c
#define TCA0  (*(TCA_t *) 0x0A00)   /* TCA0 のレジスタは 0x0A00 番地から */
/* TCA0.SPLIT.CTRLA は 0x0A00、TCA0.SPLIT.CTRLB は 0x0A01、… */
```

レジスタは 8bit で、ビットの使い方は3通りあります。

| 使い方 | 例 | 中身 |
|---|---|---|
| ビットごとのスイッチ | `TCA0.SPLIT.CTRLB` の `HCMP1EN` | 1ビットで、ON か OFF |
| 数ビットの組 | `TCA0.SPLIT.CTRLA` の `CLKSEL` (3ビット) | 何通りかの中から1つを選ぶ (DIV1、DIV2、DIV4 …) |
| 1バイト全体で1つの数 | `HCMP1`、`HPER` | 0〜255 の数そのもの (コンペア値、周期) |

`CTRLA`、`CTRLB` は、「制御レジスタ A」「制御レジスタ B」という、ただの通し番号です。どのビットが何を意味するかは、周辺回路ごとに違います。例えば、TCA0 の `CTRLB` は「どの出力をピンに出すか」ですが、TCB0 の `CTRLB` は「動き方のモード」(1.7 節) です。意味は、名前ではなく、データシートの、その周辺回路の章の「Register Summary」(名前と番地の一覧) と「Register Description」(ビットの意味) で確かめます。avr-libc の名前 (`TCA_SPLIT_HCMP1EN_bm` など) は、データシートの名前をそのまま使っているので、ヘッダ (`avr/iotn1604.h`) を検索しても見つかります。

### 1.2 読み書きの種類

レジスタには、読めるか・書けるかの違いがあります。この資料の表の「読み書き」の列の意味は、次のとおりです。

| 読み書き | 動き | 例 |
|---|---|---|
| R/W | ふつうの読み書き。書いた値が残り、読むとその値が返る | `CTRLA`、`HPER`、`HCMP1` |
| R | 読むだけ。結果などが入る | `ADC0.RES` |
| R/W (1 で消す) | 立ったフラグを、1 を書いて 0 に戻す。0 を書いても変わらない | `TCB0.INTFLAGS`、`ADC0.INTFLAGS` |
| SET/CLR/TGL | 1 を書いたビットだけ、別のレジスタ (OUT、DIR) を 1 にする (SET)、0 にする (CLR)、反転する (TGL)。0 を書いたビットは変わらない。読むと、OUT や DIR の値が返る | `PORTA.OUTSET`、`OUTCLR`、`OUTTGL`、`DIRSET` |
| 保護 | 直前 (4命令以内) に `CPU_CCP` に決まった値を書かないと、書き込めない | `CLKCTRL.MCLKCTRLB` |

SET / CLR / TGL のレジスタは、ほかのピンに触らずに、狙ったピンだけを変えられます。`PORTA.OUT` を読んで、ビットを変えて、書き戻す (3手順) 必要がなく、その途中に割り込みが入って値が食い違う心配もありません。

### 1.3 名前の後ろの記号 (`_bm`、`_gc` など)

avr-libc (`avr/io.h` から読み込まれる `avr/iotn1604.h`) は、レジスタのビットに、決まった記号の付いた名前を用意しています。

| 記号 | 意味 | 例 | 値 |
|---|---|---|---|
| `_bm` | bit mask: そのビットだけが 1 の値 | `PIN4_bm`、`TCA_SPLIT_ENABLE_bm` | `0x10`、`0x01` |
| `_bp` | bit position: ビットの番号 | `TCA_SPLIT_HCMP1EN_bp` | `5` |
| `_gm` | group mask: 数ビットの組の場所 | `TCA_SPLIT_CLKSEL_gm` | `0x0E` (ビット 1〜3) |
| `_gc` | group configuration: 組に書く値 (選択肢の1つ) | `TCA_SPLIT_CLKSEL_DIV4_gc` | `0x04` |

このファームウェアの `HIN_bm` などは、この決まりに合わせて、自分で付けた名前です (`#define HIN_bm PIN4_bm`)。`PIN4_bm` のままだと何のピンか分からないので、名前を付け直しています。ピンの割り当てを変えるときは、この `#define` の1行を直すだけで済みます。

### 1.4 PORT (ピン)

#### ポートとピン

ATtiny1604 のピンは、**ポート** という 8本ずつの組に分けられています。

| ポート | ピン | ATtiny1604 (14ピン) にあるもの |
|---|---|---|
| PORTA | PA0〜PA7 | 8本すべて |
| PORTB | PB0〜PB7 | PB0〜PB3 の4本だけ (PB4〜PB7 は、足の多い品種にある) |

PA4 は「ポート A の 4番」という意味です。チップの足の番号 (PA4 は 2番ピン) とは、別の番号です。

ポートのレジスタは 8bit で、**ビット n が、そのポートのピン n** に対応します。

```
 PORTA     bit 7   bit 6   bit 5   bit 4   bit 3   bit 2   bit 1   bit 0
 pin        PA7     PA6     PA5     PA4     PA3     PA2     PA1     PA0
 use                pot     /LIN    HIN     LED     LED             UPDI

 PORTB                                     bit 3   bit 2   bit 1   bit 0
 pin                                        PB3     PB2     PB1     PB0
 use                                        RXD     TXD
```

例えば、`PORTA.OUTSET = PIN4_bm` と書くと (`PIN4_bm` = `0x10` = ビット 4)、PA4 (HIN) だけが 1 になります。

#### ポートのレジスタ

PORTA と PORTB は、同じ形のレジスタの組を持っています。

| レジスタ | 読み書き | 意味 |
|---|---|---|
| `DIR` | R/W | 各ピンを、入力 (0) にするか、出力 (1) にするか。リセットの直後は 0 (すべて入力) |
| `OUT` | R/W | 出力のピンに出す値 (0 か 1)。リセットの直後は 0 |
| `IN` | R | 各ピンの、今の電圧を読んだ値 |
| `DIRSET`、`DIRCLR`、`DIRTGL` | SET/CLR/TGL | `DIR` の、1 を書いたビットだけを 1 にする、0 にする、反転する |
| `OUTSET`、`OUTCLR`、`OUTTGL` | SET/CLR/TGL | `OUT` の、1 を書いたビットだけを 1 にする、0 にする、反転する |
| `PIN0CTRL`〜`PIN7CTRL` | R/W | ピン1本ずつの設定 (プルアップ、入力の回路を切る、など) |

SET / CLR / TGL のレジスタ (`OUTSET` など) を使うと、ほかのピンに触らずに、狙ったピンだけを変えられます (1.2 節)。

ピンは、ふだんは `OUT` の値が出ますが、周辺回路 (TCA0 の PWM、UART の TXD など) に任せると、周辺回路が出す値に乗っ取られます (3 節)。

#### ピンのマスクと、機能のマスク (`PINnCTRL`)

同じ「マスク」でも、レジスタによって、ビットが指すものが違います。

| | `PIN3_bm` | `PORT_PULLUPEN_bm` |
|---|---|---|
| 使うレジスタ | `DIR`、`OUT` など (8本のピンをまとめて持つ) | `PIN3CTRL` など (ピン1本だけの設定) |
| ビットの意味 | ビット n = ピン n | ビットごとに、別の機能 |
| 値 | `0x08` = ビット 3 = PB3 というピン | `0x08` = ビット 3 = プルアップという機能 |

どちらも `0x08` ですが、意味はまったく別です。`PIN0CTRL`〜`PIN7CTRL` は、ピン1本ごとに1つずつある 8bit のレジスタで、中のビットは、そのピンの機能のスイッチです。

```
 bit       7       6  5  4      3          2  1  0
        +-------+---------+----------+------------+
        | INVEN | (empty) | PULLUPEN |    ISC     |
        +-------+---------+----------+------------+
 value    0x80               0x08      0x00 - 0x05
```

| ビット | 名前 | 意味 |
|---|---|---|
| 7 | `INVEN` | 入力と出力を反転する |
| 3 | `PULLUPEN` | 内蔵のプルアップを有効にする |
| 2〜0 | `ISC` (3ビットの組) | 入力の扱い。`INPUT_DISABLE` (`0x04`) でデジタル入力の回路を切る、`RISING` (`0x02`) で立ち上がりの割り込み、など |

- `PORTB.PIN3CTRL = PORT_PULLUPEN_bm;` は、「PB3 の設定のレジスタの、プルアップのビットを 1 にする」です。
- `PORTA.PIN6CTRL = PORT_ISC_INPUT_DISABLE_gc;` は、同じ形のレジスタの `ISC` の組に、`0x04` を書いています。
- `PINnCTRL = 値` は、8bit 全体の上書きです。プルアップと割り込みを両方使うときは、`PORT_PULLUPEN_bm | PORT_ISC_RISING_gc` のように、まとめて書きます。片方ずつ書くと、後から書いたほうで、前の設定が消えます。

ビットの並びと値は、avr-libc のヘッダで確かめました。

#### `DIR` と `DIRSET` の違い

`DIR` だけが、8本の向きを実際に覚えているレジスタです。`DIRSET` と `DIRCLR` は、自分では何も覚えておらず、書かれた値で `DIR` の一部を書き換える入口です (`OUT` と `OUTSET`、`OUTCLR`、`OUTTGL` の関係も同じ)。今の向きは、`DIR` を読めば分かります。

| 書き方 | 同じ意味 | 結果 |
|---|---|---|
| `PORTA.DIR = 0x10;` | ― | PA4 は出力。ほかの7本は、すべて入力に上書きされる |
| `PORTA.DIRSET = 0x10;` | `PORTA.DIR \|= 0x10;` | PA4 だけを出力に。ほかの7本は、今の向きのまま |
| `PORTA.DIRCLR = 0x10;` | `PORTA.DIR &= ~0x10;` | PA4 だけを入力に。ほかの7本は、今の向きのまま |

例えば、`main()` の最初の `PORTA.DIRSET = 0x3C;` (PA2〜PA5) を書くと、リセットの直後の `DIR` (`0x00`) が `0x3C` になります。

#### 読んで書き戻す書き方と、割り込み

`PORTA.OUT |= HIN_bm;` のような書き方は、マイコンの中では3つの手順 (読む → ビットを立てる → 書き戻す) になります。読んでから書き戻すまでの間に割り込みが入り、割り込みハンドラが同じ `PORTA.OUT` を書き換えると、古い値を書き戻して、ハンドラの変更を消してしまいます。

このファームウェアでは、メインループが `PORTA` の PA4・PA5 (HIN、/LIN) を書き換え、割り込みハンドラが同じ `PORTA` の PA2 (LED) を反転しています。もし `|=` で書いていると、まれに、LED の反転か HIN の変更のどちらかが消えます。

| 書き方 | 命令の数 | 割り込み |
|---|---|---|
| `PORTA.OUT \|= HIN_bm;` | 3つ (読む、立てる、書く) | 間に入りうる。割り込みを止める区間 (`ATOMIC_BLOCK`) で囲む必要がある |
| `PORTA.OUTSET = HIN_bm;` | 1つ (書く) | 入る隙間がない |
| `VPORTA.OUT \|= HIN_bm;` (1ビットだけ) | 1つ (`sbi`) | 入る隙間がない |

- `VPORTA` は、`DIR`、`OUT`、`IN` などの一部だけを持つ「近道」のレジスタです。マイコンが特別に速く触れる場所にあるので、1ビットだけを変える `|=` を、コンパイラが「ビットを1つ立てる」1命令にしてくれます。
- 割り込みを止める区間は、このファームウェアでも `millis()` で使っています。32bit の時刻は、8bit のマイコンでは4回に分けて読むので、その途中で割り込みに変えられないように、読む間だけ割り込みを止めています。
- このファームウェアは、分かりやすさを優先して、`PORTA.OUTSET` などの SET / CLR / TGL のレジスタで統一しています。起動のとき (割り込みを許可する前) なら、`PORTA.DIR = 0x3C;` のように全部まとめて書いても、問題ありません。

#### ピンを設定する順番

**リセットの直後は、すべてのピンが入力** (`DIR` = 0、`OUT` = 0、プルアップなし) です。出力にしたいピンだけ、`DIRSET` で出力にします。入力のまま使うピンは、`DIR` を書かなくても入力です。

このファームウェアで `DIR` を書いているのは、起動のときの2か所だけです。動いている間に、入力と出力を切り替えることはしていません。

| 場所 | 書いているもの | ピン |
|---|---|---|
| `main()` の最初 | `PORTA.DIRSET` | PA4 (HIN)、PA5 (/LIN)、PA2・PA3 (LED) を出力に |
| `uart_init()` | `PORTB.DIRSET`、`PORTB.DIRCLR` | PB2 (TXD) を出力に、PB3 (RXD) を入力に (リセットの直後から入力だが、はっきりさせるため) |
| (書いていない) | ― | PA6 (ボリューム) は、入力のまま ADC で読む。PA0 (UPDI) は書き込み専用。PA1、PA7、PB0、PB1 は使っていない (入力のまま) |

ピンの使い方ごとに、次の順で設定します。

| 使い方 | このリポジトリの例 | 順番 | 実際の書き方 (ファームウェアから) |
|---|---|---|---|
| 出力 | PA4 (HIN)、PA5 (/LIN)、PA2・PA3 (LED) | 1. `PINnCTRL` (要るときだけ)<br>2. `OUTSET` / `OUTCLR` で、出す値を決める<br>3. `DIRSET` で、出力にする | `PORTA.OUTCLR = HIN_bm;`<br>`PORTA.OUTSET = LIN_bm;`<br>`PORTA.DIRSET = HIN_bm \| LIN_bm \| LED_HEARTBEAT_bm \| LED_STATE_bm;`<br>(`main()` の最初) |
| 入力 | PB3 (UART の RXD) | 1. `DIRCLR` で、入力にする (起動したときは入力なので、省いてもよい)<br>2. `PINnCTRL` で、プルアップなど | `PORTB.DIRCLR = PIN3_bm;`<br>`PORTB.PIN3CTRL = PORT_PULLUPEN_bm;`<br>(`uart_init()`) |
| アナログ入力 (ADC) | PA6 (ボリューム) | 1. 入力のまま<br>2. `PINnCTRL` で、デジタル入力の回路を切る<br>3. ADC を設定する | `PORTA.PIN6CTRL = PORT_ISC_INPUT_DISABLE_gc;`<br>`ADC0.MUXPOS = ADC_MUXPOS_AIN6_gc;`<br>(`adc_init()`) |
| 周辺回路に任せる (UART) | PB2 (TXD) | 1. `OUT` に、任せていない間の安全な値を書く<br>2. `DIRSET` で、出力にする<br>3. 周辺回路の側で、出力を有効にする | `PORTB.OUTSET = PIN2_bm;`<br>`PORTB.DIRSET = PIN2_bm;`<br>`USART0.CTRLB = USART_TXEN_bm \| USART_RXEN_bm;`<br>(`uart_init()`) |
| 周辺回路に任せる (TCA0) | PA4・PA5 (PWM) | 1. と 2. は「出力」と同じ (`main()` の最初で済んでいる)<br>3. TCA0 の `CTRLB` で、出力を有効にする | `TCA0.SPLIT.HCMP1 = cmp;`<br>`TCA0.SPLIT.HCMP2 = cmp;`<br>`TCA0.SPLIT.CTRLB = TCA_SPLIT_HCMP0EN_bm \| TCA_SPLIT_HCMP1EN_bm \| TCA_SPLIT_HCMP2EN_bm;`<br>(`pwm_start()`) |
| 周辺回路から取り戻す | PA4・PA5 (全OFF) | 1. 周辺回路の側で、出力を無効にする (ピンは `OUT` の値に戻る)<br>2. `OUT` を、安全な値に書き直す | `TCA0.SPLIT.CTRLB = TCA_SPLIT_HCMP0EN_bm;`<br>`PORTA.OUTCLR = HIN_bm;`<br>`PORTA.OUTSET = LIN_bm;`<br>(`bridge_off()`) |

`HIN_bm` などは、ファイルの最初で `#define HIN_bm PIN4_bm` のように名前を付けたものです。`PIN4_bm` は、avr-libc が用意している「ビット 4 だけが 1 の値」(`0x10`) です。複数のピンは、`|` (OR) でまとめて1回で書けます。

- **出力は、値を決めてから、出力にします。** `DIR` を先に 1 にすると、`OUT` の初期値 (0) が一瞬出ます。/LIN の場合、0 は「低側 ON」なので、起動の瞬間に低側が ON になってしまいます。
- **周辺回路に任せるピンも、出力 (`DIR` = 1) にしておく必要があります。** 周辺回路の出力を無効にすると、ピンは `OUT` の値に戻ります。全OFF で TCA0 の `CTRLB` を `0x10` にしたとき、HIN と /LIN に 1. で決めた安全な値 (HIN=0、/LIN=1) が出るのは、このためです。UART の TXD も、先に `OUT` を 1 (待機の値) にしてから、出力にしています。
- **アナログ入力は、デジタル入力の回路を切ります。** 0〜5V の中間の電圧が入ると、デジタル入力の回路は High と Low の間で迷い、雑音や余分な電流のもとになります。

### 1.5 クロック (CLKCTRL)

ATtiny1604 の中には 20MHz の発振器があります。何も設定しないと、これを 6 で割った **3.33MHz** で動きます。このファームウェアは、起動の最初に分周をやめて、**20MHz** で動かしています。

| レジスタ | 読み書き | 値 | 意味 |
|---|---|---|---|
| `CPU_CCP` | R/W | `CCP_IOREG_gc` | 次の書き込みを許す鍵。クロックの設定は、まちがって書き換えないように保護されている |
| `CLKCTRL.MCLKCTRLB` | R/W (保護) | `0` | 分周をやめる (`PEN=0`)。マイコンと、TCA0、TCB0、ADC などの周辺回路が、20MHz で動く |

**20MHz にする理由**

| | 既定 (3.33MHz) | このファームウェア (20MHz) |
|---|---|---|
| PWM の周波数 (8bit、1周期 256 カウント) | 最大でも 3.33MHz ÷ 256 = 約 13kHz | 20MHz ÷ 4 ÷ 256 = 約 19.5kHz (1.6 節) |
| モーターの音 | 13kHz は耳に聞こえる。モーターが「キーン」と鳴る | 19.5kHz は、ほとんどの人に聞こえない |
| 時間の細かさ | 1クロック 0.3µs | 1クロック 0.05µs。HIN の 2µs のパルスなどを、細かく作れる |
| 電源の電圧 | 1.8V 以上で動く | 4.5V 以上が必要。このリポジトリは 5V なので問題ない |
| 消費電流 | 少ない | 数 mA 多い |

一番の理由は、PWM の周波数です。8bit のカウンタで 1周期 256 カウントにすると、PWM の周波数は「数えるクロック ÷ 256」で決まります。クロックが速いほど、PWM の周波数を高くできます。

### 1.6 TCA0 (PWM、分割モード)

TCA0 は、PWM を作るためのタイマーです。ふだんは 16bit のカウンタ1つですが、分割モードにすると、8bit のカウンタ2つ (下位 L と上位 H) に分かれます。それぞれのカウンタに、コンペア値が3つずつあり、全部で6本の PWM の出力 (WO0〜WO5) が使えます。

```
 TCA0 (分割モード)
 |
 +-- 下位のカウンタ L (使っていない)
 |     LCMP0 -> WO0 (PB0)
 |     LCMP1 -> WO1 (PB1)
 |     LCMP2 -> WO2 (PB2)   UART で使用中
 |
 +-- 上位のカウンタ H (5MHz で 255 -> 0 を数える)
       HCMP0 -> WO3 (PA3)   状態の LED
       HCMP1 -> WO4 (PA4)   HIN
       HCMP2 -> WO5 (PA5)   /LIN

 CTRLB で、どの WO をピンに出すかを選ぶ
```

このファームウェアは、上位のカウンタ H だけを使います。WO3〜WO5 は、分割モードでしか出せない出力なので、分割モードにしています。3本とも同じカウンタで動くので、HIN と /LIN は、周期と始まりがぴったりそろいます。

**初期化 (`timer_init`、起動時に1回)**

| 順番 | レジスタ | 読み書き | 値 | 意味 |
|---|---|---|---|---|
| 1 | `CTRLD` | R/W | `SPLITM` | 分割モードにする。ほかの設定より先に書く |
| 2 | `HPER` (`LPER` も) | R/W | `255` | カウンタの周期。255 → 0 と数えるので、1周期 256 カウント |
| 3 | `HCMP0` | R/W | `0` | LED は消灯から |
| 4 | `CTRLB` | R/W | `HCMP0EN` | 最初は LED (WO3) だけを出す。HIN と /LIN は、ふつうの出力 (全OFF) のまま |
| 5 | `CTRLA` | R/W | `CLKSEL_DIV4`、`ENABLE` | 20MHz を 4 で割った 5MHz で、数え始める。5MHz ÷ 256 = 約 19.5kHz |

**`CTRLA` と `CTRLB` の中身**

`CTRLA`、`CTRLB` がただの通し番号であることは、1.1 節にあります。TCA0 では、次の意味です。

`CTRLA`: 動かすかどうか (`ENABLE`) と、数える速さ (`CLKSEL`)。ビット 7〜4 は空き

```
 bit         7  6  5  4   3  2  1      0
          +-------------+----------+--------+
          |   (empty)   |  CLKSEL  | ENABLE |
          +-------------+----------+--------+
 value       0  0  0  0   0  1  0      1   = 0x05
                         DIV4 (/4)    run
```

`CTRLB` (分割モード): どの出力 (WO) を、ピンに出すか。1つのビットが1本の出力にあたる。`use` はつなぎ先、`OFF` は全OFF などのとき、`PWM` は PWM のときに書く値

```
 bit        7       6         5         4      3       2         1         0
          +----+---------+---------+---------+----+---------+---------+---------+
          |    | HCMP2EN | HCMP1EN | HCMP0EN |    | LCMP2EN | LCMP1EN | LCMP0EN |
          +----+---------+---------+---------+----+---------+---------+---------+
 WO                WO5       WO4       WO3            WO2       WO1       WO0
 pin               PA5       PA4       PA3            PB2       PB1       PB0
 use               /LIN      HIN       LED

 OFF        0       0         0         1      0       0         0         0   = 0x10
 PWM        0       1         1         1      0       0         0         0   = 0x70
```

`bridge_off` は `CTRLB` を `0x10` (LED だけ) に、`pwm_start` は `0x70` (LED、HIN、/LIN) にします。ビットが 0 の出力は、TCA0 から切り離されて、PORTA の OUT の値に戻ります (3 節)。

ビットの並びは、avr-libc のヘッダ (`avr/iotn1604.h`) と、[Microchip: Control B - Split Mode](https://onlinedocs.microchip.com/oxy/GUID-B990D80E-52D0-4869-8631-E8A045F89631-en-US-4/GUID-54786BFB-C48D-4C7A-B59C-6A17903BFA82.html) で確かめました。

**動いている間に書き換えるもの**

| レジスタ | 書き換える関数 | すること |
|---|---|---|
| `HCMP1`、`HCMP2` | `pwm_start`、`pwm_set` | HIN と /LIN のデューティ。同じ値を書く。上限は 230 (90%)。書くとすぐ反映されるので、書く順番に気をつける (4.4 節) |
| `CTRLB` | `bridge_off`、`pwm_start` | PWM を始めるときは `HCMP1EN`、`HCMP2EN` も有効にして、HIN と /LIN を TCA0 に任せる。全OFF にするときは `HCMP0EN` だけに戻す (3 節) |
| `HCMP0` | `led_state` | 状態の LED の明るさ |

**19.5kHz にしている理由**

20MHz のまま分周しなければ、20MHz ÷ 256 = 約 78kHz にもできます。それでも 4 で割って 19.5kHz にしているのは、次の理由です。

- MOSFET は、切り替わるたびに少し熱が出ます。回数が多いほど、発熱が増えます。
- IRS2003 の遅れ (約 0.7µs) とデッドタイム (約 0.5µs) は、周波数によらず一定です。78kHz (1周期 約 13µs) では、それが周期に対して大きくなり、デューティの誤差が増えます。
- 19.5kHz なら、耳に聞こえにくく、上の2つの影響も小さく済みます。

#### カウンタとコンペア値で PWM ができる仕組み

分割モードのカウンタは、**数え下げるだけ** です。周期 (`HPER`) から 0 まで1つずつ減り、0 の次は、また周期の値に戻ります。出力 (WO) は、次の2つの決まりで動きます ([Microchip: Split Mode](https://onlinedocs.microchip.com/oxy/GUID-4B32B28F-63FC-4320-842D-ECC5E5164A23-en-US-3/GUID-1CE1CBDA-F46D-4C4E-95A1-E8D865192449.html))。

- カウンタが**コンペア値と同じになったら、High にする**
- カウンタが **0 (BOTTOM) になったら、Low にする**

数を小さくして、周期 7 (1周期 8カウント)、コンペア値 3 の例で追うと、次のようになります。

| カウンタ | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 | 7 | 6 | … |
|---|---|---|---|---|---|---|---|---|---|---|---|
| できごと | | | | | 一致 → High | | | 0 → Low | | | |
| 出力 | Low | Low | Low | Low | High | High | High | Low | Low | Low | … |

```
 CNT   7  6  5  4  3  2  1  0  7  6  5  4  3  2  1  0
 WO  ____________/~~~~~~~~\______________/~~~~~~~~\__
                 ^ CNT=3 (CMP) で High
                          ^ CNT=0 (BOTTOM) で Low
```

1周期 8カウントのうち、High はコンペア値の数 (3カウント) だけです。つまり、**High の割合 = コンペア値 ÷ 1周期のカウント数** になります。

このファームウェアでは、周期が 255 (1周期 256カウント) なので、

| コンペア値 (`HCMP1`) | High の割合 (デューティ) |
|---|---|
| 0 | 0% (ずっと Low) |
| 26 | 約 10% |
| 128 | 50% |
| 230 | 約 90% (このファームウェアの上限) |

`pct_to_cmp()` は、デューティ (%) を、この表のコンペア値に変換しています (256 × % ÷ 100)。[動作確認の記録](02-half-bridge-test.md) の 1-4 で、コンペア値 128 のとき約 49% (デッドタイムの分だけ短い)、19.42kHz を確かめています。

HIN (`HCMP1`) と /LIN (`HCMP2`) は、同じカウンタ (上位 H) で動いているので、同じコンペア値を書けば、2本はまったく同じ波形になります。/LIN は反転入力なので、HO と LO が逆 (相補) になります。

### 1.7 TCB0 (1ms の割り込み)

TCB0 は、周期割り込みのモードで使っています。カウンタが 0 から数え上がり、`CCMP` の値に達すると、フラグ (`CAPT`) を立てて 0 に戻ります。フラグが立つと、割り込みが起きて、割り込みハンドラ `ISR(TCB0_INT_vect)` が呼ばれます。

```
 CNT    0 -> 1 -> ... -> 19999 -> 0 -> 1 -> ... -> 19999 -> 0 ...
                            |                         |
 CAPT フラグ                立つ                      立つ
                            |                         |
 ハンドラ                   呼ばれる (1ms ごと)       呼ばれる
```

**初期化 (`timer_init`、起動時に1回)**

| レジスタ | 読み書き | 値 | 意味 |
|---|---|---|---|
| `CCMP` | R/W | `20000 - 1` | 0 〜 19999 の 20000 カウントで一周。TCB0 は 20MHz で数えるので (下の `CTRLA`)、20000 ÷ 20,000,000 = 1ms |
| `CTRLB` | R/W | `CNTMODE_INT` | 周期割り込みのモード |
| `INTCTRL` | R/W | `CAPT` | フラグが立ったら、割り込みを起こす |
| `CTRLA` | R/W | `CLKSEL_CLKDIV1`、`ENABLE` | マイコンのクロック (1.5 節で 20MHz にしたもの) を、分周せずに使って数え始める |

**割り込みハンドラの中 (1ms ごと)**

| 順番 | レジスタや変数 | 読み書き | すること |
|---|---|---|---|
| 1 | `TCB0.INTFLAGS` | R/W (1 で消す) | `CAPT` に 1 を書いて、フラグを消す。消さないと、ハンドラを抜けたとたんに、また呼ばれ続ける |
| 2 | `ms_ticks` (変数) | ― | 1 増やす。メインループは `millis()` でこれを読み、時刻にする |
| 3 | `PORTA.OUTTGL` | SET/CLR/TGL | 500回 (0.5秒) に1回、PA2 のビットに 1 を書く。1 を書いたピンだけ、出力が反転する (LED の点滅) |

ハンドラは、短く終わらせるのが基本です。ここでは、フラグを消して、数を数えて、ときどき LED を反転するだけにしています。時刻を見て何かをするのは、メインループの仕事です (2 節)。

### 1.8 ADC0 (ボリューム)

ADC0 は、ピンの電圧を数に変える回路です (アナログ → デジタル変換)。基準の電圧 (このファームウェアでは VDD = 5V) に対して、ピンの電圧がどのくらいかを、10bit (0〜1023) の数で返します。どのピンを読むかは、入力の切り替え (MUX) で選びます。

```
 PA6 (AIN6) --+
 PA7 (AIN7) --+-- MUX --> ADC (10bit) --> x8 sum --> RES (16bit) --> / 8
 ...        --+    ^       ^                 ^
                   |       |                 |
                MUXPOS   CTRLC             CTRLB
                (AIN6)   REFSEL = VDD      SAMPNUM = ACC8
                         PRESC  = /16
```

- `MUXPOS` で読むピンを選び、`CTRLC` で基準の電圧と ADC のクロックを、`CTRLB` で足し合わせる回数を決めます。`x8 sum` は 8回分の合計、`/ 8` は、プログラムで 8 で割って平均にするところです。
- 0V なら 0、5V なら 1023 になります。2.5V なら、約 512 です。
- 1回の変換では雑音で値が少し揺れるので、8回続けて変換して足し合わせ、その合計を 8 で割って平均にしています。合計は最大 1023 × 8 = 8184 なので、`RES` は 16bit のレジスタです。
- このファームウェアでは、変換が終わったことを割り込みではなく、フラグ (`INTFLAGS` の `RESRDY`) を見て待ちます。

**初期化 (`adc_init`、起動時に1回)**

| 順番 | レジスタ | 読み書き | 値 | 意味 |
|---|---|---|---|---|
| 1 | `PORTA.PIN6CTRL` | R/W | `PORT_ISC_INPUT_DISABLE_gc` | PA6 のデジタル入力の回路を切る (1.4 節の「ピンを設定する順番」) |
| 2 | `CTRLC` | R/W | `SAMPCAP`、`REFSEL_VDDREF`、`PRESC_DIV16` (= `0x53`) | 基準の電圧と、ADC のクロック |
| 3 | `CTRLB` | R/W | `SAMPNUM_ACC8` (= `0x03`) | 8回分を足し合わせる |
| 4 | `MUXPOS` | R/W | `AIN6` (= `0x06`) | PA6 を読む |
| 5 | `CTRLA` | R/W | `RESSEL_10BIT`、`ENABLE` (= `0x01`) | 10bit で、ADC を動かす。最後に書く |

**`CTRLA` と `CTRLC` の中身**

`CTRLA`: 動かすかどうかと、分解能

```
 bit           7       6  5  4  3     2         1        0
          +---------+-------------+--------+---------+--------+
          | RUNSTBY |   (empty)   | RESSEL | FREERUN | ENABLE |
          +---------+-------------+--------+---------+--------+
 value         0       0  0  0  0     0         0        1   = 0x01
                                    10bit     single    run
```

- `RESSEL` = 0 で 10bit (1 にすると 8bit)。
- `FREERUN` = 0 (`single`) なので、1回ずつ、`COMMAND` で始めたときだけ変換します (1 にすると、続けて変換し続ける)。

`CTRLC`: 基準の電圧と、ADC のクロック

```
 bit          7        6       5  4       3      2  1  0
          +-------+---------+--------+---------+---------+
          |       | SAMPCAP | REFSEL | (empty) |  PRESC  |
          +-------+---------+--------+---------+---------+
 value        0        1       0  1       0      0  1  1   = 0x53
                     (>1V)     VDD                 /16
```

- `REFSEL` = VDD: 基準の電圧を、電源の 5V にします。ボリュームの両端も 5V と GND なので、電源の電圧が少し変わっても、ボリュームの位置と値の関係は変わりません。
- `PRESC` = /16: ADC のクロックは、1.5MHz 以下にする必要があります。20MHz ÷ 16 = 1.25MHz にしています (01-adc-pot は、3.33MHz ÷ 4 = 約 833kHz)。
- `SAMPCAP` (`>1V`): 基準の電圧が 1V 以上のときに推奨されている設定です。

**読むとき (`adc_read`、ボリュームモードで 10ms ごと)**

| 順番 | レジスタ | 読み書き | すること |
|---|---|---|---|
| 1 | `COMMAND` | R/W | `STCONV` に 1 を書いて、変換を始める。終わると、自動で 0 に戻る |
| 2 | `INTFLAGS` | R/W (1 で消す) | `RESRDY` が 1 になるまで待つ (8回分の変換が終わった印)。100µs 弱 |
| 3 | `RES` | R | 8回分の合計を読む。読むと、`RESRDY` は自動で 0 に戻る。8 で割って、0〜1023 にする |

```c
ADC0.COMMAND = ADC_STCONV_bm;               /* 1. 変換を始める */
while (!(ADC0.INTFLAGS & ADC_RESRDY_bm))    /* 2. 終わるまで待つ */
  ;
return ADC0.RES / 8;                        /* 3. 合計を読んで、平均にする */
```

待っている間 (100µs 弱) は、メインループが止まります。ボリュームモードは 10ms ごとに読むので、その 1% ほどです。

ビットの並びと値は、avr-libc のヘッダ (`avr/iotn1604.h`) で確かめました。

## 2. コマンドごとの流れ

PC (picocom) から UART で1文字のコマンドを送ると、ATtiny1604 のメインループがそれを受け取って、ハーフブリッジを切り替えます。時間を数えるのは、TCB0 の 1ms ごとの割り込みです。

- **メインループ**: UART に文字が届いていないかを、毎回確かめます (割り込みは使わない)。コマンドを実行し、段階を追うコマンド (`h`、`s`、`p`、`v`) の実行中は、時刻を見て次の段階に進めます。`_delay_ms` で長く待たずに回り続けるので、その途中でもキーを受け付けられます。
- **TCB0 の割り込み**: 1ms ごとに時刻を 1 進めるだけです (ついでに、0.5秒に1回 PA2 の LED を反転します)。
- 状態を切り替えるときは、必ず全OFF を挟みます。低側を ON にする前には、必ず HIN に 2µs のパルスを出して、高側を OFF にそろえます ([設計の資料](02-half-bridge.md) の 4.4 節、この資料の 4.1 節)。

全体の流れは、次のとおりです。

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant T as TCB0 の割り込み
  participant HB as ハーフブリッジ

  PC->>M: コマンド (UART で1文字)
  M->>HB: 切り替える
  M->>PC: 状態を表示
  loop 1ms ごと
    T->>M: 時刻を進める
  end
  Note over M: 段階を追うコマンド (h、s、p、v) なら、時刻を見て次の段階へ
```

コマンドごとの詳しい流れは、次の 2.1〜2.8 にあります。

### 2.1 `o` (全OFF)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー o
  Note over M: handle() → bridge_off()
  M->>R: CTRLB = 0x10 (HIN、/LIN を TCA0 から外す)<br>OUTCLR = HIN、OUTSET = /LIN、HCMP0 = 0 (LED 消灯)
  R->>IC: HIN=0、/LIN=1 → HO OFF、LO OFF
  M->>PC: state: all OFF
```

### 2.2 `l` (低側 ON)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー l
  Note over M: handle()
  Note over M: bridge_low_on()
  M->>R: CTRLB = 0x10、OUTCLR = HIN、OUTSET = /LIN (全OFF)
  Note over M: _delay_us(10)
  M->>R: OUTSET = HIN → _delay_us(2) → OUTCLR = HIN → _delay_us(2)
  R->>IC: HIN に 2µs のパルス → 高側のラッチを OFF にそろえる
  Note over M: _delay_us(10)
  M->>R: OUTCLR = HIN、/LIN、HCMP0 = 16 (LED 薄く)
  R->>IC: /LIN=0 → LO ON (C_boot を充電)
  M->>PC: state: low side ON
```

全OFF の後、HIN にパルスを出して高側を OFF にそろえてから、低側を ON にします。パルスの間、/LIN は 1 (低側 OFF) のままなので、上下が同時に ON にはなりません。

### 2.3 `1`〜`9` (PWM)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー 5
  Note over M: handle() → pwm_duty(50)<br>50% → コンペア値 128 (pct_to_cmp)
  alt 全OFF などから始めるとき (pwm_start)
    Note over M: bridge_low_on()
    M->>R: CTRLB = 0x10、OUTCLR = HIN、OUTSET = /LIN (全OFF)
    Note over M: _delay_us(10)
    M->>R: OUTSET = HIN → _delay_us(2) → OUTCLR = HIN → _delay_us(2)
    R->>IC: HIN に 2µs のパルス → 高側のラッチを OFF にそろえる
    Note over M: _delay_us(10)
    M->>R: OUTCLR = HIN、/LIN、HCMP0 = 16 (LED 薄く)
    R->>IC: /LIN=0 → LO ON (C_boot を充電)
    Note over M: _delay_ms(5)
    M->>R: CTRLB = 0x10、OUTCLR = HIN、OUTSET = /LIN (全OFF)
    Note over M: _delay_us(10)
    M->>R: HCMP1 = HCMP2 = 128<br>CTRLB = 0x70 (HIN、/LIN を TCA0 に任せる)
    R->>IC: HIN、/LIN に同じ PWM → HO と LO が交互に ON
  else すでに PWM 中のとき (pwm_set)
    M->>R: 上げるときは HCMP2 → HCMP1<br>下げるときは HCMP1 → HCMP2
    R->>IC: デューティが変わる
  end
  M->>R: HCMP0 = 128 (LED の明るさ = デューティ)
  M->>PC: state: PWM 50%
```

PWM が始まった後は、TCA0 が自分で HIN と /LIN を切り替え続けます。メインループも割り込みも、何もしません。

### 2.4 `h` (高側パルス)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant T as TCB0 の割り込み
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー h
  Note over M: handle() → seq_start(SEQ_HPULSE) → hpulse_enter(0)
  Note over M: bridge_low_on()
  M->>R: CTRLB = 0x10、OUTCLR = HIN、OUTSET = /LIN (全OFF)
  Note over M: _delay_us(10)
  M->>R: OUTSET = HIN → _delay_us(2) → OUTCLR = HIN → _delay_us(2)
  R->>IC: HIN に 2µs のパルス → 高側のラッチを OFF にそろえる
  Note over M: _delay_us(10)
  M->>R: OUTCLR = HIN、/LIN、HCMP0 = 16 (LED 薄く)
  R->>IC: /LIN=0 → LO ON (C_boot を充電)
  Note over M: wait_until(5)<br>t_next = 今の時刻 + 5ms
  loop 1ms ごと
    T->>T: INTFLAGS = CAPT (フラグを消す)<br>ms_ticks を 1 増やす
    Note over M: seq_poll()<br>今の時刻 (millis) が t_next を過ぎた?
  end
  Note over M: 過ぎたら hpulse_enter(1) → bridge_high_on()
  M->>R: CTRLB = 0x10、OUTCLR = HIN、OUTSET = /LIN (全OFF)
  Note over M: _delay_us(10)
  M->>R: OUTSET = HIN、/LIN、HCMP0 = 255 (LED 最大)
  R->>IC: HIN=1、/LIN=1 → HO ON
  Note over M: wait_until(10)
  loop 1ms ごと
    T->>T: ms_ticks を 1 増やす
  end
  Note over M: 過ぎたら hpulse_enter(2) → bridge_off()
  M->>R: CTRLB = 0x10 (HIN、/LIN を TCA0 から外す)<br>OUTCLR = HIN、OUTSET = /LIN、HCMP0 = 0 (LED 消灯)
  R->>IC: HIN=0、/LIN=1 → HO OFF、LO OFF
  M->>PC: high side pulse x1 -> state: all OFF
```

メインループは、ハーフブリッジを切り替えたら、`wait_until()` で「次の段階に進む時刻」(`t_next`) を覚えておくだけです。メインループは回り続け、`seq_poll()` で時刻 (`millis()`) が `t_next` を過ぎたかを毎回確かめ、過ぎたら次の段階に進めます。時刻を進めているのは、TCB0 の割り込みです。`s`、`p`、`v` も、同じ仕組みで動きます。

### 2.5 `s` (静的テスト)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー s
  M->>PC: static test: start
  Note over M: static_enter(0)
  M->>R: 全OFF (CTRLB = 0x10、HIN=0、/LIN=1)
  M->>PC: all OFF (1 s)
  Note over M: 1秒後 static_enter(1) → bridge_low_on()
  M->>R: 全OFF → HIN に 2µs のパルス → /LIN=0
  R->>IC: LO ON
  M->>PC: low side ON (2 s)
  Note over M: 2秒後 static_enter(2)
  M->>R: 全OFF
  M->>PC: all OFF (1 s)
  M->>PC: high side pulse x20 (low 5 ms -> high 10 ms, every 100 ms)
  loop 20回 (static_enter(3) 〜 (5))
    M->>R: bridge_low_on() (5ms) → bridge_high_on() (10ms) → 全OFF (85ms)
    R->>IC: LO ON → HO ON → 両方 OFF
  end
  Note over M: static_enter(6)
  M->>R: 全OFF
  M->>PC: all OFF (1 s)
  Note over M: 1秒後 static_enter(7)
  M->>PC: static test: done
```

1回のパルス (低側 5ms → 高側 10ms) は、`h` と同じです。段階が進む時刻は、`h` と同じく `wait_until()` と `seq_poll()` で決まります (図では割り込みを省略)。

### 2.6 `p` (PWM スイープ)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー p
  M->>PC: PWM sweep: start
  Note over M: sweep_enter(0) → pwm_duty(10)
  M->>R: 全OFF から pwm_start (低側 5ms → PWM)<br>HCMP1 = HCMP2 = 25、CTRLB = 0x70
  M->>PC: state: PWM 10%
  loop 1秒ごと (sweep_enter(1) 〜 (16))
    Note over M: pwm_duty(20 … 90 … 10)
    M->>R: pwm_set (HCMP1、HCMP2 を書く順番に注意)
    M->>PC: state: PWM 20% …
  end
  Note over M: sweep_enter(17) → bridge_off()
  M->>R: CTRLB = 0x10、HIN=0、/LIN=1
  M->>PC: PWM sweep: done (all OFF)
```

### 2.7 `v` (ボリュームモード)

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant ADC as ADC0 (PA6、ボリューム)
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー v
  M->>PC: pot mode: start (turn the pot on PA6, press any key to stop)
  Note over M: bridge_off()、pot_pct = 0
  loop 10ms ごと (pot_step、キーを押すまで)
    M->>ADC: COMMAND = STCONV (変換を始める)
    ADC-->>M: INTFLAGS の RESRDY が立つ (100µs 弱) → RES ÷ 8 (0〜1023)
    Note over M: 目標 = ADC × 90 ÷ 1023 (%)<br>回っているときは 5% 未満、止まっているときは 8% 未満なら 0
    Note over M: pot_pct を、目標に向けて 1% だけ動かす
    alt pot_pct が 5% 未満
      M->>R: 回っていたら bridge_off()
    else 止まっていた
      M->>R: pwm_start (低側 5ms → PWM)
    else 回っている
      M->>R: pwm_set (HCMP1、HCMP2)
    end
    M->>R: HCMP0 = デューティ (LED)
  end
  M->>PC: 0.2秒 (20回) ごとに pot: adc= 512 target=45% duty=45%
```

- 1回に 1% ずつしか動かさないので、ボリュームを急に回しても、0% から 90% までに約 0.9秒かかります。止まったモーターに、いきなり高いデューティがかかりません。
- 止まる (5% 未満) と回し始める (8% 以上) のしきい値を変えて (ヒステリシス)、5% 付近で、全OFF と PWM の開始をくり返さないようにしています。

### 2.8 段階を追うコマンドの途中でキーを押したとき

```mermaid
sequenceDiagram
  participant PC as PC (picocom)
  participant M as メインループ
  participant R as PORTA / TCA0 (レジスタ)
  participant IC as IRS2003 (HO / LO)
  PC->>M: キー s (h、p、v も同じ)
  M->>R: 全OFF (1秒) → 低側 ON (2秒) → …
  PC->>M: 何かキー
  Note over M: uart_getc_nowait() で受け取る<br>段階を追うコマンドの実行中 (seq ≠ SEQ_NONE) なので seq_abort()
  M->>R: CTRLB = 0x10 (HIN、/LIN を TCA0 から外す)<br>OUTCLR = HIN、OUTSET = /LIN、HCMP0 = 0 (LED 消灯)
  R->>IC: HIN=0、/LIN=1 → HO OFF、LO OFF
  M->>PC: test aborted -> state: all OFF
  Note over M: seq = SEQ_NONE。押したキーは、コマンドとしては実行しない
```

## 3. ピンを動かすのは誰か

HIN (PA4) と /LIN (PA5) は、状態によって、動かす役が変わります。

| 状態 | 関数 | HIN、/LIN を動かすもの | HIN | /LIN | HO | LO |
|---|---|---|---|---|---|---|
| 全OFF | `bridge_off` | PORTA の OUT (ふつうの出力) | 0 | 1 | OFF | OFF |
| 低側 ON | `bridge_low_on` | PORTA の OUT | 0 | 0 | OFF | ON |
| 高側 ON | `bridge_high_on` | PORTA の OUT | 1 | 1 | ON | OFF |
| PWM | `pwm_start`、`pwm_set` | TCA0 の WO4、WO5 | PWM | PWM (HIN と同じ) | 相補 | 相補 |

- 切り替えているのは、TCA0 の `CTRLB` レジスタです。WO4、WO5 の出力を有効にすると (`HCMP1EN`、`HCMP2EN`)、ピンは TCA0 の PWM に乗っ取られます。無効にすると、PORTA の OUT の値に戻ります。
- `bridge_off` は、最初に `CTRLB` で PWM を止めてから、OUT で HIN=0、/LIN=1 にします。
- PA3 の LED (WO3、`HCMP0EN`) は、どの状態でも TCA0 の PWM のままで、明るさだけを変えます。
- /LIN は反転入力 (0 で LO が ON) なので、HIN と /LIN に同じ信号を出すと、HO と LO が逆になります (相補)。

## 4. 時間の流れ

### 4.1 低側を ON にする (`bridge_low_on`)

```
 時間  ->    |<-10us->|<2us>|<2us>|<-10us->|
             全OFF     パルス 待つ   待つ     低側 ON
 HIN   ______________/~~~~~\_______________________________
 /LIN  ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~\____________
 HO    ______________/~~~~\________________________________  (遅れて追う)
 LO    _______________________________________/~~~~~~~~~~~~  (遅れて追う)
```

HIN に 2µs のパルスを出して、高側のラッチを「ON → OFF」と動かし、OFF にそろえます。パルスの間も /LIN は 1 (低側 OFF) のままなので、上下が同時に ON にはなりません。[動作確認の記録](02-half-bridge-test.md) の 1-3 で、HO に 1.53µs のパルスが出ることを確かめています。

### 4.2 高側パルス (`h`)

```
 時間  ->   |<-- 5ms -->|10us|<---- 10ms ---->|
            低側 ON      全OFF 高側 ON          全OFF
 HIN   ____/\___________________/~~~~~~~~~~~~~~~~~\________
 /LIN  ~~~~~\___________/~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
 HO    ____/\___________________/~~~~~~~~~~~~~~~~~\________
 LO    _____/~~~~~~~~~~~\______________________________________
            ^ ho_force_off のパルス
```

最初の低側 ON (5ms) で C_boot を充電してから、高側を 10ms ON にします。5ms と 10ms は、1ms の割り込みで数えるので、1ms 未満ずれます。

### 4.3 PWM を始める (`pwm_start`)

```
 時間  ->   |<-- 5ms -->|10us|<--------- PWM --------->
            低側 ON      全OFF TCA0 に切り替え
 HIN   ____/\___________________/~~~\___/~~~\___/~~~\___
 /LIN  ~~~~~\___________/~~~~~~~~~~~~~\___/~~~\___/~~~\___
            ^ ho_force_off のパルス
```

PWM の最初の周期で高側を ON にするには、C_boot が充電されている必要があります。そのため、PWM を始める前に、低側を 5ms ON にします。この 5ms は、惰性で回っているモーターにはブレーキになります ([動作確認の記録](02-half-bridge-test.md) の 3-1)。

### 4.4 PWM 中にデューティを変える (`pwm_set`)

分割モードのコンペアレジスタ (`HCMP1`、`HCMP2`) は、書くとすぐに反映されます。HIN と /LIN は1つずつしか書き換えられないので、その間の一瞬、2つのデューティがずれます。

| 変えかた | 先に書き換える | 理由 |
|---|---|---|
| デューティを上げる | /LIN (HCMP2) | 先に HIN を上げると、一瞬「HIN の High が /LIN の High より長い」= 高側 ON の時間に低側も ON になる指示が出る |
| デューティを下げる | HIN (HCMP1) | 先に /LIN を下げると、同じことが起きる |

IRS2003 にも、上下が同時に ON にならない仕組み (デッドタイム) がありますが、それに頼らないようにしています。

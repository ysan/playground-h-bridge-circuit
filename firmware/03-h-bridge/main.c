/*
 * 03-h-bridge: IRS2003S + 2SK4017 のハーフブリッジ2組 (A、B) で、Hブリッジを作る。
 *
 * モードは2つ。
 *   モーターのモード (起動直後): モーターを A と B の中点の間につないで回す。
 *   1組ずつのモード (a, b で入る): 02-half-bridge のコマンドを、選んだ組に対して実行する。
 *     選んでいない組は、全OFF のまま。B の確認などに使う。
 *
 * 配線 (docs/03-h-bridge.md 参照):
 *   A: PA4 (TCA0 WO4, HCMP1) -> IRS2003 (A) HIN   PA5 (TCA0 WO5, HCMP2) -> IRS2003 (A) /LIN
 *   B: PB0 (TCA0 WO0, LCMP0) -> IRS2003 (B) HIN   PB1 (TCA0 WO1, LCMP1) -> IRS2003 (B) /LIN
 *   PB2 (TXD), PB3 (RXD) -> UART (115200bps)。picocom などからコマンドを送る
 *   PA6 (AIN6) <- ボリュームのワイパー (両端は +5V と GND)。v コマンドで使う
 *   PA2 -> LED: 0.5秒ごとに点滅 (ファームウェアが動いている目印)
 *   PA3 (TCA0 WO3, HCMP0) -> LED: 選んだ組の状態を明るさで示す
 *        全OFF: 消灯 / 低側のみON: 薄く点灯 / 高側ON: 最大 / PWM: デューティと同じ明るさ
 *
 * 待機状態は、A も B も HIN=0, /LIN=1 で、上下とも OFF。起動直後は全OFFで、コマンドを待つ。
 *
 * コマンド (1文字):
 * [モーターのモード] f, r, k で入る
 *   f, r : 正転 (A: PWM、B: 低側ON) / 逆転 (B: PWM、A: 低側ON)
 *   k    : ブレーキ (A も B も低側ON)
 *   o    : フリー (すぐに全OFF)
 *   + -  : 目標のデューティを 1% 上げる / 下げる
 *   1-9  : 目標のデューティを 10%〜90% に。0 で目標 0% (なめらかに減速して止まる)
 *   v    : PA6 のボリュームで目標を決める (もう一度押すと、やめる)
 *   今のデューティは、目標に向かって 10ms ごとに 1% ずつ動く。
 *   5% 未満で全OFF、止まっているときは 8% 以上で回し始める。
 *   向きを変えるときは、0% まで下げて止め、0.5秒待ってから、新しい向きで回し始める。
 * [1組ずつのモード] a, b で入る
 *   a, b : 操作する組を選ぶ (両方を全OFF にしてから切り替える)
 *   o, 0 : 全OFF (A と B の両方)
 *   l    : 低側のみON
 *   h    : 高側パルスを1回 (低側5msで C_boot を充電 -> 高側10ms)
 *   s    : 静的テストを1周 (全OFF -> 低側のみON -> 全OFF -> 高側パルス20回 -> 全OFF)
 *   1-9  : PWM。デューティを 10%〜90% で固定 (約19.5kHz)。すぐにそのデューティになる
 *   p    : PWM スイープを1往復 (10% -> 90% -> 10%、各1秒)
 *   v    : ボリュームモード。PA6 のボリュームでデューティを 0〜90% で変える
 *   段階を追うコマンド (h, s, p, v) の実行中に何かキーを押すと、全OFFにして止まる
 *   (そのキーはコマンドとしては実行しない)。
 *   ?    : コマンドの一覧と状態を表示 (どちらのモードでも)
 *
 * TCA0 は分割モード (8bit x 2)。A は上位のカウンタ (WO3〜WO5)、B は下位のカウンタ
 * (WO0〜WO2) を使う。2つのカウンタは同じクロック (20MHz / 4) で、周期も同じ 256。
 * WO2 (PB2) は UART の TXD に使うので、TCA0 には任せない。
 */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <util/delay.h>
#include <stdbool.h>
#include <stdio.h>
#include "uart.h"

#define A_HIN_bm  PIN4_bm  /* PA4 (WO4, HCMP1) */
#define A_LIN_bm  PIN5_bm  /* PA5 (WO5, HCMP2) */
#define B_HIN_bm  PIN0_bm  /* PB0 (WO0, LCMP0) */
#define B_LIN_bm  PIN1_bm  /* PB1 (WO1, LCMP1) */
#define LED_HEARTBEAT_bm  PIN2_bm  /* PA2 */
#define LED_STATE_bm      PIN3_bm  /* PA3 (WO3, HCMP0) */

#define PWM_PERIOD    256u   /* 20MHz / 4 / 256 = 約19.5kHz */
#define DUTY_MAX_PCT  90u    /* ブートストラップコンデンサを充電する時間を残す */

#define POT_STEP_MS     10u   /* ボリュームモードで、ADC を読んでデューティを動かす間隔 */
#define POT_PRINT_STEPS 20u   /* 何回ごとに表示するか (20 x 10ms = 0.2秒) */
#define POT_OFF_PCT     5u    /* 回っているとき、これ未満になったら全OFF */
#define POT_ON_PCT      8u    /* 止まっているとき、これ以上になるまで回し始めない (ヒステリシス) */

#define MOTOR_STEP_MS   10u   /* モーターのモードで、今のデューティを目標に近づける間隔 */
#define MOTOR_PRINT_MS  200u  /* モーターのモードで、動いている間に表示する間隔 */
#define MOTOR_START_PCT 10u   /* f / r で回し始めるときの目標 (目標が 0 のとき) */
#define MOTOR_DIR_WAIT_MS 500u /* 向きを変えるとき、止めてから次の向きで回し始めるまで待つ時間 */

#define LED_LEVEL_LOW_ON  16   /* 低側のみON のときの PA3 の明るさ (0..255) */
#define LED_LEVEL_HIGH_ON 255  /* 高側ON のとき */

/* ---------------------------------------------------------------- 時刻 (1ms 割り込み) */

static volatile uint32_t ms_ticks;

ISR(TCB0_INT_vect)
{
  static uint16_t heartbeat;

  TCB0.INTFLAGS = TCB_CAPT_bm;    /* 割り込みフラグを消す (1を書く) */
  ms_ticks++;
  if (++heartbeat >= 500) {       /* 0.5秒ごとに PA2 を反転 */
    heartbeat = 0;
    PORTA.OUTTGL = LED_HEARTBEAT_bm;
  }
}

static uint32_t millis(void)
{
  uint32_t t;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {  /* 32bit を読む間だけ、割り込みを止める */
    t = ms_ticks;
  }
  return t;
}

/* ---------------------------------------------------------------- 初期化 */

static void clock_init(void)
{
  /* 主クロックを20MHzにする (既定は20MHz/6)。保護されたレジスタなのでCCPで解除する。 */
  CPU_CCP = CCP_IOREG_gc;
  CLKCTRL.MCLKCTRLB = 0;  /* PEN=0: プリスケーラなし */
}

static void timer_init(void)
{
  /*
   * TCA0: 分割モードで PWM。WO3 (PA3, LED) は常に出力。
   * A の WO4/WO5 (PA4, PA5) と、B の WO0/WO1 (PB0, PB1) は、PWM のときだけ (tca_outputs_update)。
   */
  TCA0.SPLIT.CTRLD = TCA_SPLIT_SPLITM_bm;   /* 分割モード (最初に設定する) */
  TCA0.SPLIT.LPER  = PWM_PERIOD - 1;        /* 下位のカウンタ (B、WO0〜2) の周期 */
  TCA0.SPLIT.HPER  = PWM_PERIOD - 1;        /* 上位のカウンタ (A と LED、WO3〜5) の周期 */
  TCA0.SPLIT.HCMP0 = 0;                     /* PA3 の LED は消灯から */
  TCA0.SPLIT.CTRLB = TCA_SPLIT_HCMP0EN_bm;
  TCA0.SPLIT.CTRLA = TCA_SPLIT_CLKSEL_DIV4_gc | TCA_SPLIT_ENABLE_bm;

  /* TCB0: 周期割り込みモード。F_CPU / 1000 カウントで 1ms */
  TCB0.CCMP    = F_CPU / 1000 - 1;
  TCB0.CTRLB   = TCB_CNTMODE_INT_gc;
  TCB0.INTCTRL = TCB_CAPT_bm;
  TCB0.CTRLA   = TCB_CLKSEL_CLKDIV1_gc | TCB_ENABLE_bm;
}

static void adc_init(void)
{
  /* PA6 はアナログ入力として使うので、デジタル入力の回路を切る (雑音と消費電流を減らす) */
  PORTA.PIN6CTRL = PORT_ISC_INPUT_DISABLE_gc;

  /* 基準電圧は VDD (5V)。ADC のクロックは 1.5MHz 以下にする必要があるので、
   * 20MHz / 16 = 1.25MHz にする (01-adc-pot は 3.33MHz / 4)。 */
  ADC0.CTRLC  = ADC_SAMPCAP_bm | ADC_REFSEL_VDDREF_gc | ADC_PRESC_DIV16_gc;
  ADC0.CTRLB  = ADC_SAMPNUM_ACC8_gc;          /* 8回分を足し合わせる */
  ADC0.MUXPOS = ADC_MUXPOS_AIN6_gc;           /* PA6 */
  ADC0.CTRLA  = ADC_RESSEL_10BIT_gc | ADC_ENABLE_bm;
}

/* 1回分 (8回の積算) を変換して、平均 (0〜1023) を返す。100µs 弱かかる */
static uint16_t adc_read(void)
{
  ADC0.COMMAND = ADC_STCONV_bm;
  while (!(ADC0.INTFLAGS & ADC_RESRDY_bm))
    ;
  return ADC0.RES / 8;    /* RES を読むとフラグも消える */
}

/* ---------------------------------------------------------------- ハーフブリッジ1組分 */

/*
 * ハーフブリッジ1組分の情報。A と B で、ピン (PORT とビット)、コンペアレジスタ、
 * TCA0 の CTRLB のビットが違うだけなので、同じ関数で動かせるようにまとめる。
 */
typedef struct {
  char          name;          /* 'A' または 'B' (表示用) */
  PORT_t       *port;          /* HIN と /LIN のポート */
  uint8_t       hin_bm;        /* HIN のピン */
  uint8_t       lin_bm;        /* /LIN のピン */
  register8_t  *cmp_hin;       /* HIN のコンペアレジスタ */
  register8_t  *cmp_lin;       /* /LIN のコンペアレジスタ */
  uint8_t       ctrlb_bm;      /* PWM のとき、TCA0.SPLIT.CTRLB で有効にするビット */
  uint8_t       duty_now;      /* PWM 中のコンペア値 */
  bool          pwm_running;
  unsigned      duty_pct_now;  /* 表示用 */
} hb_t;

static hb_t hb_a = {
  'A', &PORTA, A_HIN_bm, A_LIN_bm, &TCA0.SPLIT.HCMP1, &TCA0.SPLIT.HCMP2,
  TCA_SPLIT_HCMP1EN_bm | TCA_SPLIT_HCMP2EN_bm, 0, false, 0
};
static hb_t hb_b = {
  'B', &PORTB, B_HIN_bm, B_LIN_bm, &TCA0.SPLIT.LCMP0, &TCA0.SPLIT.LCMP1,
  TCA_SPLIT_LCMP0EN_bm | TCA_SPLIT_LCMP1EN_bm, 0, false, 0
};
static hb_t *sel = &hb_a;      /* 今、操作している組 */

static void led_state(uint8_t level)
{
  TCA0.SPLIT.HCMP0 = level;
}

/*
 * TCA0.SPLIT.CTRLB を、今 PWM 中の組に合わせて書き直す。
 * CTRLB は A と B で共通の1つのレジスタなので、片方を変えるときも、もう片方の
 * ビットを消さないように、両方の状態から作り直す (LED の HCMP0EN は常に有効)。
 */
static void tca_outputs_update(void)
{
  uint8_t v = TCA_SPLIT_HCMP0EN_bm;
  if (hb_a.pwm_running) v |= hb_a.ctrlb_bm;
  if (hb_b.pwm_running) v |= hb_b.ctrlb_bm;
  TCA0.SPLIT.CTRLB = v;
}

/* 全OFF: HIN/LIN のピンを GPIO に戻し、HIN=0, /LIN=1 にする */
static void bridge_off(hb_t *h)
{
  h->pwm_running = false;
  tca_outputs_update();
  h->port->OUTCLR = h->hin_bm;
  h->port->OUTSET = h->lin_bm;
  if (h == sel)
    led_state(0);
}

/* 状態を切り替える前に、必ず全OFFを挟む */
static void go_off_with_deadtime(hb_t *h)
{
  bridge_off(h);
  _delay_us(10);  /* デッドタイム (ICの内蔵分に加えて) */
}

/*
 * 高側のラッチを OFF にそろえる。
 * IRS2003 の高側は、HIN が変化したときのパルスでしか ON/OFF が切り替わらず、
 * 電源を入れた直後や配線の誤りのあとは、ラッチが ON のまま残ることがある
 * (docs/02-half-bridge-test.md の 1-2 の記録)。その状態で低側をONにすると、
 * 上下が同時にONになる。そこで、低側をONにする前に HIN を 0 -> 1 -> 0 と変化させ、
 * 最後に「OFF にせよ」のパルスを高側に送る。
 * 低側は OFF のまま行うので、高側が一瞬 (数µs) ONになっても短絡はしない。
 */
static void ho_force_off(hb_t *h)
{
  h->port->OUTSET = h->hin_bm;   /* /LIN=1 (低側OFF) のまま */
  _delay_us(2);
  h->port->OUTCLR = h->hin_bm;
  _delay_us(2);                  /* ターンオフの遅れ (標準150ns) とデッドタイム (標準520ns) より長く待つ */
}

static void bridge_low_on(hb_t *h)  /* LOのみON: /LIN=0, HIN=0 */
{
  go_off_with_deadtime(h);
  ho_force_off(h);
  _delay_us(10);
  h->port->OUTCLR = h->hin_bm | h->lin_bm;
  if (h == sel)
    led_state(LED_LEVEL_LOW_ON);
}

static void bridge_high_on(hb_t *h) /* HOのみON: HIN=1, /LIN=1 */
{
  go_off_with_deadtime(h);
  h->port->OUTSET = h->hin_bm | h->lin_bm;
  if (h == sel)
    led_state(LED_LEVEL_HIGH_ON);
}

/* ---------------------------------------------------------------- PWM */

static uint8_t pct_to_cmp(unsigned pct)
{
  return (uint16_t)PWM_PERIOD * pct / 100;
}

/*
 * 分割モードのコンペアレジスタにはバッファがなく、書くとすぐ反映される。
 * HINのHighの時間が/LINのHighの時間より長いと、HOとLOの両方がONになる区間ができる
 * (ICの貫通防止ロジックが働くが、それに頼らない)。
 * そのため、デューティを上げるときは/LINを先に、下げるときはHINを先に更新する。
 */
static void pwm_set(hb_t *h, uint8_t cmp)
{
  if (cmp >= h->duty_now) {
    *h->cmp_lin = cmp;
    *h->cmp_hin = cmp;
  } else {
    *h->cmp_hin = cmp;
    *h->cmp_lin = cmp;
  }
  h->duty_now = cmp;
}

/* PWM を始める。最初に低側を5msONにして、C_boot を充電しておく (5ms だけ待つ) */
static void pwm_start(hb_t *h, uint8_t cmp)
{
  bridge_low_on(h);
  _delay_ms(5);
  go_off_with_deadtime(h);

  h->duty_now = cmp;
  *h->cmp_hin = cmp;
  *h->cmp_lin = cmp;
  h->pwm_running = true;
  tca_outputs_update();
}

static void pwm_duty(hb_t *h, unsigned duty_pct)
{
  if (duty_pct > DUTY_MAX_PCT)
    duty_pct = DUTY_MAX_PCT;
  uint8_t cmp = pct_to_cmp(duty_pct);
  if (h->pwm_running)
    pwm_set(h, cmp);
  else
    pwm_start(h, cmp);
  if (h == sel)
    led_state(cmp);           /* PA3 の LED をデューティと同じ明るさに */
  h->duty_pct_now = duty_pct;
  printf("%c: state: PWM %u%%\n", h->name, duty_pct);
}

static void all_off(void)
{
  bridge_off(&hb_a);
  bridge_off(&hb_b);
}

/* ---------------------------------------------------------------- テスト (状態機械) */

typedef enum { SEQ_NONE, SEQ_STATIC, SEQ_SWEEP, SEQ_HPULSE, SEQ_POT } seq_t;

static seq_t    seq = SEQ_NONE;
static uint8_t  step;          /* 今の段階 */
static uint8_t  count;         /* 繰り返しの回数 */
static uint32_t t_next;        /* 次の段階に進む時刻 (ms) */

static void wait_until(uint16_t ms)
{
  t_next = millis() + ms;
}

/*
 * 静的テストの段階:
 *   0: 全OFF 1秒 / 1: 低側のみON 2秒 / 2: 全OFF 1秒
 *   3: 低側ON 5ms (C_boot を充電) / 4: 高側ON 10ms / 5: 全OFF 85ms  ... 3〜5 を20回
 *   6: 全OFF 1秒 / 7: 終了
 */
static void static_enter(uint8_t s)
{
  step = s;
  switch (s) {
  case 0: go_off_with_deadtime(sel); printf("  all OFF (1 s)\n");      wait_until(1000); break;
  case 1: bridge_low_on(sel);        printf("  low side ON (2 s)\n");  wait_until(2000); break;
  case 2: go_off_with_deadtime(sel); printf("  all OFF (1 s)\n");      wait_until(1000); break;
  case 3:
    if (count == 0)
      printf("  high side pulse x20 (low 5 ms -> high 10 ms, every 100 ms)\n");
    bridge_low_on(sel);  wait_until(5);  break;
  case 4: bridge_high_on(sel); wait_until(10); break;
  case 5: go_off_with_deadtime(sel); wait_until(85); break;
  case 6: go_off_with_deadtime(sel); printf("  all OFF (1 s)\n"); wait_until(1000); break;
  default:
    seq = SEQ_NONE;
    printf("static test: done\n");
    break;
  }
}

static void static_next(void)
{
  if (step == 5) {
    if (++count < 20) {
      static_enter(3);
      return;
    }
    static_enter(6);
    return;
  }
  static_enter(step + 1);
}

/* PWM スイープの段階: 0〜8 で 10%〜90%、9〜16 で 80%〜10%、17 で終了 */
static void sweep_enter(uint8_t s)
{
  step = s;
  if (s <= 16) {
    unsigned d = (s <= 8) ? (s + 1) * 10 : (17 - s) * 10;
    pwm_duty(sel, d);
    wait_until(1000);
  } else {
    all_off();
    seq = SEQ_NONE;
    printf("PWM sweep: done (all OFF)\n");
  }
}

/* 高側パルスの段階: 0: 低側ON 5ms / 1: 高側ON 10ms / 2: 終了 */
static void hpulse_enter(uint8_t s)
{
  step = s;
  switch (s) {
  case 0: bridge_low_on(sel);  wait_until(5);  break;
  case 1: bridge_high_on(sel); wait_until(10); break;
  default:
    all_off();
    seq = SEQ_NONE;
    printf("%c: high side pulse x1 -> state: all OFF\n", sel->name);
    break;
  }
}

/*
 * ボリュームモード: 10ms ごとに ADC を読み、目標のデューティ (0〜90%) を決める。
 * 今のデューティは、目標に向かって 1回に 1% ずつしか動かさない。止まったモーターに
 * いきなり高いデューティがかかって、回り始めの大きな電流 (2〜4A) が流れるのを防ぐ。
 * 急に下げたときに、モーターが発電して電源へ押し戻す電流 (回生) も小さくなる。
 * 止める・回し始めるしきい値にはヒステリシスを持たせる。回っているときは POT_OFF_PCT
 * 未満で全OFF、止まっているときは POT_ON_PCT 以上になるまで回し始めない。しきい値が
 * 1つだけだと、ボリュームがその付近にあるとき、雑音で全OFF と PWM の開始をくり返し、
 * 開始のたびの低側 ON (C_boot の充電、5ms) が、惰性で回るモーターにブレーキをかける。
 * 表示は pwm_duty() を使わずに、0.2秒ごとにまとめて出す。
 */
static unsigned pot_pct;       /* 今のデューティ (%) */

static void pot_apply(void)
{
  if (pot_pct < POT_OFF_PCT) {
    if (sel->pwm_running)
      bridge_off(sel);
    return;
  }
  uint8_t cmp = pct_to_cmp(pot_pct);
  if (sel->pwm_running)
    pwm_set(sel, cmp);
  else
    pwm_start(sel, cmp);      /* 全OFF からは、C_boot を充電してから始める */
  led_state(cmp);
  sel->duty_pct_now = pot_pct;
}

static void pot_step(void)
{
  uint16_t adc = adc_read();
  unsigned target = (uint32_t)adc * DUTY_MAX_PCT / 1023;
  if (target < (sel->pwm_running ? POT_OFF_PCT : POT_ON_PCT))
    target = 0;

  if (pot_pct < target)
    pot_pct++;
  else if (pot_pct > target)
    pot_pct--;
  pot_apply();

  if (++count >= POT_PRINT_STEPS) {
    count = 0;
    printf("%c: pot: adc=%4u target=%2u%% duty=%2u%%%s\n", sel->name, adc, target, pot_pct,
           sel->pwm_running ? "" : " (all OFF)");
  }
  wait_until(POT_STEP_MS);
}

static void seq_start(seq_t s)
{
  seq = s;
  count = 0;
  switch (s) {
  case SEQ_STATIC: printf("%c: static test: start\n", sel->name); static_enter(0); break;
  case SEQ_SWEEP:  printf("%c: PWM sweep: start\n", sel->name); sweep_enter(0);  break;
  case SEQ_HPULSE: hpulse_enter(0); break;
  case SEQ_POT:
    printf("%c: pot mode: start (turn the pot on PA6, press any key to stop)\n", sel->name);
    all_off();
    pot_pct = 0;
    pot_step();
    break;
  default: break;
  }
}

/* 次の段階に進む時刻になったら進める */
static void seq_poll(void)
{
  if (seq == SEQ_NONE || (int32_t)(millis() - t_next) < 0)
    return;
  switch (seq) {
  case SEQ_STATIC: static_next();           break;
  case SEQ_SWEEP:  sweep_enter(step + 1);   break;
  case SEQ_HPULSE: hpulse_enter(step + 1);  break;
  case SEQ_POT:    pot_step();              break;
  default: break;
  }
}

static void seq_abort(void)
{
  seq = SEQ_NONE;
  all_off();
  printf("test aborted -> state: all OFF\n");
}

/* ---------------------------------------------------------------- モーターのモード (Hブリッジ) */

/*
 * モーターを A と B の中点の間につないで回す (Sign-Magnitude)。
 *   正転 (+1): A を PWM、B を低側 ON。電流は A -> モーター -> B
 *   逆転 (-1): B を PWM、A を低側 ON。電流は B -> モーター -> A
 *   ブレーキ : A も B も低側 ON (両端を GND で短絡)
 *   フリー   : A も B も全OFF
 *
 * キーで変えるのは「目標のデューティ」だけ。今のデューティは、10ms ごとに 1% ずつ
 * 目標に近づける (+ / - を押しっぱなしにすると、ボリュームを回すように変わる)。
 * 止める・回し始めるしきい値は、ボリュームモードと同じヒステリシス
 * (回っているときは 5% 未満で全OFF、止まっているときは 8% 以上で回し始める)。
 * 向きを変えるときは、0% まで下げて全OFF にし、MOTOR_DIR_WAIT_MS 待ってから、
 * 新しい向きで回し始める。回ったまま逆向きの電圧をかけると、逆起電力と電源の電圧が
 * 足し合わさって、大きな電流が流れるため。
 * 段階を追うコマンド (h, s, p, v) と違い、キーを押しても止まらない。
 */
typedef enum { MODE_MOTOR, MODE_HALF } mode_t;
typedef enum { MS_COAST, MS_RUN, MS_BRAKE, MS_DIR_WAIT } mstate_t;

static mode_t   mode = MODE_MOTOR;
static mstate_t mstate = MS_COAST;
static int8_t   dir_now;       /* 今、回している向き (+1 正転、-1 逆転、0 なし) */
static int8_t   dir_req;       /* 指示された向き */
static unsigned m_target;      /* 目標のデューティ (%) */
static unsigned m_duty;        /* 今のデューティ (%) */
static bool     m_pot;         /* ボリュームで目標を決めるか */
static uint32_t m_next;        /* 次に処理する時刻 (ms) */
static uint32_t m_print;       /* 次に表示する時刻 (ms) */

static const char *dir_name(int8_t d)
{
  return d > 0 ? "fwd" : (d < 0 ? "rev" : "-");
}

static void motor_print(void)
{
  const char *st = mstate == MS_RUN ? "run" : mstate == MS_BRAKE ? "brake"
                 : mstate == MS_DIR_WAIT ? "wait" : "coast";
  printf("motor: %s dir=%s target=%2u%% duty=%2u%%%s\n", st, dir_name(dir_req),
         m_target, m_duty, m_pot ? " (pot)" : "");
}

/* PWM 側と、低側 ON にしておく側を、向きから決める */
static hb_t *pwm_side(int8_t d) { return d > 0 ? &hb_a : &hb_b; }
static hb_t *low_side(int8_t d) { return d > 0 ? &hb_b : &hb_a; }

static void motor_coast(void)
{
  all_off();
  mstate = MS_COAST;
  dir_now = 0;
  m_duty = 0;
}

static void motor_start(void)
{
  hb_t *p = pwm_side(dir_req), *l = low_side(dir_req);
  bridge_low_on(l);                     /* もう片方を GND につないでおく */
  pwm_start(p, pct_to_cmp(m_duty));     /* PWM 側は、C_boot を充電してから PWM */
  led_state(pct_to_cmp(m_duty));
  dir_now = dir_req;
  mstate = MS_RUN;
}

/* 10ms ごとに呼ぶ */
static void motor_step(void)
{
  if (m_pot) {
    unsigned t = (uint32_t)adc_read() * DUTY_MAX_PCT / 1023;
    m_target = t;
  }
  switch (mstate) {
  case MS_BRAKE:
    return;
  case MS_DIR_WAIT:
    if ((int32_t)(millis() - m_next) < 0)
      return;
    mstate = MS_COAST;                  /* 待ち終わり。下で、新しい向きで回し始める */
    break;
  default:
    break;
  }

  /* 向きを変えるときは、目標を 0 とみなして下げる */
  unsigned target = (mstate == MS_RUN && dir_now != dir_req) ? 0 : m_target;
  if (dir_req == 0)
    target = 0;
  if (m_duty < target)
    m_duty++;
  else if (m_duty > target)
    m_duty--;

  if (mstate == MS_RUN) {
    if (m_duty < POT_OFF_PCT) {         /* 止める */
      bool changing = (dir_now != dir_req) && dir_req != 0;
      motor_coast();
      if (changing) {
        mstate = MS_DIR_WAIT;           /* 惰性で止まるのを待ってから、新しい向きへ */
        m_next = millis() + MOTOR_DIR_WAIT_MS;
      }
      motor_print();
      return;
    }
    hb_t *p = pwm_side(dir_now);
    pwm_set(p, pct_to_cmp(m_duty));
    p->duty_pct_now = m_duty;
    led_state(pct_to_cmp(m_duty));
  } else if (mstate == MS_COAST && dir_req != 0) {
    if (m_duty >= POT_ON_PCT) {         /* 回し始める */
      motor_start();
      motor_print();
    }
  }
}

static void motor_poll(void)
{
  if (mode != MODE_MOTOR || (int32_t)(millis() - m_next) < 0)
    return;
  if (mstate != MS_DIR_WAIT)
    m_next = millis() + MOTOR_STEP_MS;
  motor_step();
  if ((mstate == MS_RUN || m_pot) && (int32_t)(millis() - m_print) >= 0) {
    m_print = millis() + MOTOR_PRINT_MS;
    if (m_duty != m_target || m_pot)
      motor_print();
  }
}

static void motor_enter(void)
{
  if (mode != MODE_MOTOR) {
    all_off();
    mode = MODE_MOTOR;
    mstate = MS_COAST;
    dir_now = dir_req = 0;
    m_target = m_duty = 0;
    m_pot = false;
    printf("mode: motor (A-B H-bridge)\n");
  }
}

static void motor_dir(int8_t d)
{
  motor_enter();
  if (mstate == MS_BRAKE) {             /* ブレーキからは、いったん全OFF にしてから */
    motor_coast();
  }
  dir_req = d;
  if (m_target < POT_ON_PCT && !m_pot)
    m_target = MOTOR_START_PCT;
  motor_print();
}

static void motor_brake(void)
{
  motor_enter();
  m_pot = false;
  m_target = m_duty = 0;
  dir_req = dir_now = 0;
  bridge_low_on(&hb_a);
  bridge_low_on(&hb_b);
  mstate = MS_BRAKE;
  motor_print();
}

static void motor_free(void)
{
  m_pot = false;
  m_target = 0;
  dir_req = 0;
  motor_coast();
  motor_print();
}

static void motor_set_target(int t)
{
  if (t < 0) t = 0;
  if (t > (int)DUTY_MAX_PCT) t = DUTY_MAX_PCT;
  m_pot = false;
  m_target = t;
  if (dir_req == 0 && t > 0)
    printf("press f (forward) or r (reverse) to choose the direction\n");
  motor_print();
}

static void handle_motor(int c)
{
  switch (c) {
  case 'f': motor_dir(+1); break;
  case 'r': motor_dir(-1); break;
  case 'k': motor_brake(); break;
  case 'o': motor_free(); break;
  case '0': motor_set_target(0); break;
  case '+': case '=': motor_set_target((int)m_target + 1); break;
  case '-': motor_set_target((int)m_target - 1); break;
  case 'v':
    m_pot = !m_pot;
    printf("pot control: %s\n", m_pot ? "on (the pot sets the target)" : "off");
    break;
  default:
    if (c >= '1' && c <= '9')
      motor_set_target((c - '0') * 10);
    break;
  }
}

/* ---------------------------------------------------------------- コマンド */

static void print_state(const hb_t *h)
{
  if (h->pwm_running)
    printf("  %c: PWM %u%%\n", h->name, h->duty_pct_now);
  else
    printf("  %c: not PWM (all OFF, low side ON, ...)\n", h->name);
}

static void print_help(void)
{
  printf("\n--- 03-h-bridge commands ---\n");
  printf("[motor mode] motor between A and B\n");
  printf(" f, r : forward (A: PWM, B: low ON) / reverse (B: PWM, A: low ON)\n");
  printf(" k    : brake (A and B: low ON)\n");
  printf(" o    : free (all OFF now)\n");
  printf(" + -  : target duty +1%% / -1%%\n");
  printf(" 1-9  : target duty 10-90%%,  0: target 0%% (slow down and stop)\n");
  printf(" v    : pot on PA6 sets the target (on / off)\n");
  printf(" the duty moves to the target by 1%% every 10 ms\n");
  printf(" off below 5%%, starts at 8%%. direction change: stop -> wait 0.5 s -> start\n");
  printf("[half-bridge mode] test A or B alone (same as 02)\n");
  printf(" a, b : select A or B (both all OFF first)\n");
  printf(" o, 0 : all OFF   l: low side ON   h: high side pulse   s: static test\n");
  printf(" 1-9  : PWM 10-90%% now   p: PWM sweep   v: pot mode\n");
  printf(" press any key during h, s, p or v to stop it (all OFF)\n");
  printf(" ?    : show this help\n");
  if (mode == MODE_MOTOR) {
    printf("mode: motor\n");
    motor_print();
  } else {
    printf("mode: half-bridge, selected: %c\n", sel->name);
    print_state(&hb_a);
    print_state(&hb_b);
  }
}

static void select_bridge(hb_t *h)
{
  all_off();                  /* 切り替える前に、両方を全OFF にする */
  mode = MODE_HALF;
  m_pot = false;
  mstate = MS_COAST;
  dir_now = dir_req = 0;
  m_target = m_duty = 0;
  sel = h;
  printf("selected: %c (A and B all OFF)\n", h->name);
}

static void handle(int c)
{
  if (c == '\r' || c == '\n')
    return;
  if (c == '?') {
    print_help();
    return;
  }
  if (c == 'f' || c == 'r' || c == 'k') {   /* モーターのモードに入る */
    handle_motor(c);
    return;
  }
  if (mode == MODE_MOTOR && c != 'a' && c != 'b') {
    if (c == 'l' || c == 'h' || c == 's' || c == 'p')
      printf("'%c' is a half-bridge test: press a or b first\n", c);
    else
      handle_motor(c);
    return;
  }
  switch (c) {
  case 'a': select_bridge(&hb_a); break;
  case 'b': select_bridge(&hb_b); break;
  case 'o': case '0':
    all_off();
    printf("state: all OFF (A and B)\n");
    break;
  case 'l':
    bridge_low_on(sel);
    printf("%c: state: low side ON\n", sel->name);
    break;
  case 'h': seq_start(SEQ_HPULSE); break;
  case 's': seq_start(SEQ_STATIC); break;
  case 'p': seq_start(SEQ_SWEEP);  break;
  case 'v': seq_start(SEQ_POT);    break;
  case '?': print_help(); break;
  case '\r': case '\n': break;
  default:
    if (c >= '1' && c <= '9')
      pwm_duty(sel, (c - '0') * 10);
    else
      printf("unknown command '%c' (? for help)\n", c);
    break;
  }
}

int main(void)
{
  clock_init();

  /* 全OFF (HIN=0, /LIN=1) を先に決めてから出力にする (A と B の両方) */
  PORTA.OUTCLR = A_HIN_bm;
  PORTA.OUTSET = A_LIN_bm;
  PORTA.DIRSET = A_HIN_bm | A_LIN_bm | LED_HEARTBEAT_bm | LED_STATE_bm;
  PORTB.OUTCLR = B_HIN_bm;
  PORTB.OUTSET = B_LIN_bm;
  PORTB.DIRSET = B_HIN_bm | B_LIN_bm;

  timer_init();
  adc_init();
  all_off();
  ho_force_off(&hb_a);            /* 12V が先に入っている場合に備えて、起動時にも1回 */
  ho_force_off(&hb_b);
  uart_init(115200);
  sei();                          /* 割り込みを有効にする */

  printf("\n03-h-bridge: start (A and B all OFF)\n");
  print_help();

  for (;;) {
    int c = uart_getc_nowait();
    if (c >= 0) {
      if (seq != SEQ_NONE)
        seq_abort();              /* 段階を追うコマンドの途中のキーは中断だけ (コマンドとしては実行しない) */
      else
        handle(c);
    }
    seq_poll();
    motor_poll();
  }
}

# 基板と回路図の画像に、番号の印を重ねる (ホストの Python + Pillow で動かす)
#   使い方: make images   (hardware/ で。書き出しのあと、このスクリプトを動かす)
#           python3 tools/board_images.py gate-a   (1 枚だけ作り直す)
# 印の位置は、基板や回路図の座標 (mm) で書く。基板や回路図を直したら、make images で描き直す
import sys
from PIL import Image, ImageDraw, ImageFont

DPI = 600                    # 書き出しの解像度 (Makefile と合わせる)
PX = DPI / 25.4              # 1mm あたりのピクセル
BOARD = (100.0, 60.0)        # 基板の画像の左上 (Edge.Cuts) の座標 (mm)
SHEET = (0.0, 0.0)           # 回路図の画像の左上 (用紙の左上)
TP = (255, 150, 40)          # テストポイントの印 (オレンジ)

# 画像ごとの設定
#   src: 元の画像、origin: 元の画像の左上の座標、crop: 切り出す範囲 (mm: x0, y0, x1, y1)
#   scale: 縮小率、dark: 白い背景を暗くする (基板)
#   marks: (番号, [指す場所 (mm), ...], 丸を置く場所 (mm)[, 色])。同じ番号を何度使ってもよい
IMAGES = {
    "board-front": {
        "src": "out/img/front.png", "origin": BOARD, "dark": True,
        "crop": (100.0, 60.0, 200.0, 140.0), "scale": 0.35,
        "marks": [
            (1, [(111.7, 80.5)], (104.0, 76.0)),                  # Q1 (A)
            (1, [(188.3, 80.5)], (196.0, 76.0)),                  # Q3 (B)
            (2, [(125.0, 63.5)], (127.0, 67.5)),                  # +12V の線
            (3, [(138.0, 67.5)], (148.0, 64.5)),                  # J1
            (4, [(160.5, 67.5)], (152.0, 73.5)),                  # J2
            (5, [(150.0, 80.0)], (156.0, 86.0)),                  # R17
            (6, [(138.0, 100.0)], (133.5, 103.0)),                # TP1
            (6, [(162.0, 100.0)], (166.5, 103.0)),                # TP2
            (6, [(160.0, 120.0)], (165.0, 117.0)),                # TP3
            (7, [(150.0, 100.0)], (157.0, 106.0)),                # U1
            (8, [(120.7, 127.5), (108.0, 134.0)], (112.0, 122.0)),  # SW1、J3
            (9, [(152.5, 135.0), (166.7, 135.0)], (157.0, 130.5)),  # J5、J7
            (10, [(175.5, 135.0), (186.7, 129.4)], (180.5, 121.0)),  # JP1、U4
        ],
    },
    "board-probe": {
        "src": "out/img/front.png", "origin": BOARD, "dark": True,
        "crop": (100.0, 60.0, 200.0, 140.0), "scale": 0.35,
        "marks": [
            (1, [(138.0, 100.0)], (133.5, 103.0), TP),     # TP1 (GND)
            (1, [(162.0, 100.0)], (166.5, 103.0), TP),     # TP2 (GND)
            (1, [(160.0, 120.0)], (165.0, 117.0), TP),     # TP3 (GND)
            (2, [(121.0, 73.5)], (126.0, 70.0), TP),       # TP4 (VS_A)
            (2, [(179.0, 73.5)], (174.0, 70.0), TP),       # TP5 (VS_B)
            (3, [(150.0, 89.0)], (145.0, 85.5), TP),       # TP6 (ISENSE)
            (4, [(111.71, 85.0)], (104.5, 84.0)),      # R1 の GH_A の足
            (4, [(130.98, 85.0)], (136.0, 86.5)),      # R2 の GL_A の足
            (4, [(169.02, 85.0)], (164.0, 86.5)),      # R8 の GL_B の足
            (4, [(188.29, 85.0)], (195.5, 84.0)),      # R7 の GH_B の足
            (5, [(103.92, 109.0)], (104.0, 114.5)),    # R5 の HIN_A の足
            (5, [(129.08, 109.0)], (129.0, 114.5)),    # R6 の /LIN_A の足
            (5, [(181.08, 109.0)], (181.0, 114.5)),    # R12 の /LIN_B の足
            (5, [(185.92, 109.0)], (186.0, 114.5)),    # R11 の HIN_B の足
            (6, [(108.0, 96.5)], (103.0, 100.0)),      # C1 の VB_A の足
            (6, [(192.0, 96.5)], (197.0, 100.0)),      # C2 の VB_B の足
            (7, [(140.58, 67.5)], (146.5, 64.0)),      # J1 の +12V
            (7, [(147.5, 93.0)], (142.0, 93.0)),       # C9 の +5V の足
            (8, [(130.92, 132.0)], (128.0, 137.5)),    # R16 の UPDI_RXD の足
        ],
    },
    "gate-a": {
        "src": "out/img/front.png", "origin": BOARD, "dark": True,
        "crop": (102.0, 62.0, 153.0, 101.0), "scale": 0.5,
        "marks": [
            (1, [(111.71, 86.3)], (105.0, 84.0)),     # R1 ゲート抵抗 (立てて付ける)
            (2, [(116.29, 87.54)], (121.3, 89.5)),    # R3 R_gs
            (3, [(119.0, 94.7)], (111.0, 99.0)),      # U2 (IRS2003)
            (4, [(121.3, 80.48)], (117.0, 67.5)),     # C14 (0.1u、+12V と ISENSE)
            (5, [(126.40, 80.48)], (136.0, 77.0)),    # Q2 のソース (Q1 の側を向く)
            (6, [(114.5, 70.5)], (107.0, 66.0)),      # C7 (100u)
            (7, [(121.0, 73.5)], (128.0, 69.0)),      # TP4 (VS_A)
            (8, [(142.38, 80.0)], (142.38, 86.0)),    # R17 の足 (ケルビン接続の取り出し)
        ],
    },
    "board-back": {
        "src": "out/img/back.png", "origin": BOARD, "dark": True,
        "crop": (100.0, 60.0, 200.0, 140.0), "scale": 0.35,
        "marks": [
            (1, [(120.0, 118.0)], (110.0, 116.0)),                 # GND のベタ
            (2, [(144.9, 86.5)], (138.0, 91.0)),                   # ISENSE のケルビン接続
            (3, [(155.7, 99.3), (147.4, 107.6), (150.8, 114.8)], (139.0, 106.0)),  # ATtiny のまわりの裏の線
            (4, [(111.7, 83.0), (113.0, 88.3)], (104.0, 92.0)),    # A のゲートまわりの短い線
            (4, [(131.0, 82.7)], (136.5, 86.0)),
            (5, [(182.4, 90.0), (187.0, 86.2)], (195.0, 92.0)),    # B のゲートまわりの短い線
            (5, [(169.0, 82.7)], (163.5, 86.0)),
        ],
    },
    "sch-full": {
        "src": "out/img/sch.png", "origin": SHEET, "dark": False,
        "crop": (2.0, 6.0, 392.0, 285.0), "scale": 0.217, "r": 24,
        "marks": [   # まとまりの見出しの左に、番号だけを置く
            (1, [], (166.0, 14.0)),    # Half-bridge A
            (2, [], (203.0, 105.5)),   # Half-bridge B (左は J5 に重なるので右)
            (3, [], (55.0, 54.6)),     # ATtiny1604
            (4, [], (9.0, 161.0)),     # USB-serial
            (5, [], (14.0, 125.0)),    # Current sense
            (6, [], (111.0, 172.0)),   # 12V and motor
            (7, [], (39.0, 232.0)),    # Power
            (8, [], (303.0, 24.0)),    # Test points
        ],
    },
    "sch-usb": {
        "src": "out/img/sch.png", "origin": SHEET, "dark": False,
        "crop": (5.0, 157.5, 95.0, 210.0), "scale": 0.42,
        "marks": [
            (1, [(20.3, 177.8)], (10.0, 195.0)),    # J3
            (2, [(50.8, 180.3)], (40.0, 168.0)),    # SW1B
            (3, [(50.8, 195.6)], (40.0, 205.0)),    # SW1A
            (4, [(68.6, 189.2)], (78.0, 196.0)),    # D5
            (5, [(77.5, 177.8)], (86.0, 168.0)),    # R16
        ],
    },
    "sch-isense": {
        "src": "out/img/sch.png", "origin": SHEET, "dark": False,
        "crop": (10.0, 120.0, 110.0, 158.0), "scale": 0.38,
        "marks": [
            (1, [(35.6, 138.4)], (26.0, 141.0)),    # R17
            (2, [(49.5, 134.6)], (49.5, 126.0)),    # R18
            (3, [(58.4, 138.4)], (47.0, 145.0)),    # C12
            (4, [(78.7, 134.6)], (78.7, 126.0)),    # J7
        ],
    },
    "sch-5v": {
        "src": "out/img/sch.png", "origin": SHEET, "dark": False,
        "crop": (112.0, 238.0, 220.0, 270.5), "scale": 0.34,
        "marks": [
            (1, [(134.6, 251.5)], (124.0, 243.0)),                    # U4
            (2, [(157.5, 255.3), (172.7, 255.3)], (165.0, 244.0)),    # C10、C11
            (3, [(203.2, 254.0)], (192.0, 245.0)),                    # JP1
        ],
    },
    "sch-half-a": {
        "src": "out/img/sch.png", "origin": SHEET, "dark": False,
        "crop": (165.0, 13.0, 292.0, 100.0), "scale": 0.3,
        "marks": [
            (1, [(180.34, 64.77), (190.5, 74.93)], (186.0, 85.0)),    # R5、R6
            (2, [(177.8, 44.45), (193.04, 44.45)], (185.5, 25.0)),    # C3、C4
            (3, [(228.6, 26.67), (228.6, 39.37)], (245.0, 30.0)),     # D1、C1 (ブートストラップ)
            (4, [(228.6, 55.88)], (234.0, 48.0)),                     # HO と VS の交差
            (5, [(242.57, 55.88), (242.57, 81.28)], (236.0, 60.3)),  # R1、R2
            (6, [(254.0, 59.69), (254.0, 85.09)], (262.0, 73.5)),     # R3、R4
            (7, [(271.78, 92.0)], (281.0, 90.0)),                     # ISENSE
        ],
    },
}

BG = (0, 16, 35)             # KiCad の基板エディタに近い背景
MARK = (80, 220, 255)        # 暗い背景の印
MARK_LIGHT = (0, 120, 200)   # 白い背景の印


def font(size):
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def build(name, cfg):
    img = Image.open(cfg["src"]).convert("RGBA")
    if cfg["dark"]:
        # 白い背景を、暗い背景に置き換える (線や文字の色はそのまま)
        px = img.load()
        for y in range(img.size[1]):
            for x in range(img.size[0]):
                r, g, b, a = px[x, y]
                if r > 245 and g > 245 and b > 245:
                    px[x, y] = (0, 0, 0, 0)
        img = Image.alpha_composite(Image.new("RGBA", img.size, BG + (255,)), img)
    o, c, s = cfg["origin"], cfg["crop"], cfg["scale"]
    img = img.crop((round((c[0] - o[0]) * PX), round((c[1] - o[1]) * PX),
                    round((c[2] - o[0]) * PX), round((c[3] - o[1]) * PX)))
    img = img.resize((int(img.size[0] * s), int(img.size[1] * s)), Image.LANCZOS)

    def to_px(p):
        return ((p[0] - c[0]) * PX * s, (p[1] - c[1]) * PX * s)

    mark = MARK if cfg["dark"] else MARK_LIGHT
    text = BG if cfg["dark"] else (255, 255, 255)
    d = ImageDraw.Draw(img)
    r = cfg.get("r", 15)
    for n, targets, at, *col in cfg["marks"]:
        m = col[0] if col else mark
        a = to_px(at)
        for target in targets:
            t = to_px(target)
            d.line([a, t], fill=m, width=3)
            if cfg["dark"]:   # 回路図では点を描かない (ジャンクションと見分けにくい)
                d.ellipse([t[0] - 4, t[1] - 4, t[0] + 4, t[1] + 4], fill=m)
    for n, targets, at, *col in cfg["marks"]:   # 丸は線の上に描く
        a = to_px(at)
        d.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=col[0] if col else mark, outline=text, width=2)
        d.text(a, str(n), fill=text, font=font(round(r * (1.2 if n < 10 else 1.0))), anchor="mm")
    out = f"images/{name}.png"
    img.convert("RGB").save(out, optimize=True)
    print("wrote", out, img.size)


if __name__ == "__main__":
    for name in sys.argv[1:] or IMAGES:
        build(name, IMAGES[name])

# KiCad の出力を、コンテナの kicad-cli で行う。
#
#   make erc      回路図のチェック (ERC)。結果は out/<名前>-erc.rpt
#   make pdf      回路図を PDF にする。out/<名前>-sch.pdf
#   make netlist  ネットリスト (どのピンがどのネットにつながっているか) を出す。
#                 out/<名前>.net と、ネットごとの一覧 out/<名前>-nets.txt
#   make upgrade  回路図のファイルを、KiCad の最新の形式に上げる
#   make images   資料の画像 (番号の印つき) を images/ に作る。ホストの magick と Pillow を使う
#   make clean    out/ を消す
#
# プロジェクトを選ぶ: make erc PROJECT=h-bridge (既定は h-bridge)
#
# ホストの KiCad (Flatpak) と、コンテナの kicad-cli は、同じ版にそろえる。
# KiCad のファイルの形式は版で変わり、新しい版で保存したファイルは、古い版では開けない。

KICAD_IMAGE ?= kicad/kicad:10.0.8
PROJECT     ?= h-bridge

SCH := $(PROJECT)/$(PROJECT).kicad_sch
PCB := $(PROJECT)/$(PROJECT).kicad_pcb
OUT := out

# リポジトリの hardware/ を /work として見せる。:Z は SELinux 用 (SELinux のない環境では無視される)。
# コンテナの中のユーザーは uid 1000 なので、ホストの uid が 1000 なら、出力のファイルの持ち主もそろう。
KICAD_CLI := docker run --rm -v "$(CURDIR)":/work:Z -w /work $(KICAD_IMAGE) kicad-cli

.PHONY: erc pdf netlist upgrade images clean

$(OUT):
	mkdir -p $(OUT)

erc: | $(OUT)
	$(KICAD_CLI) sch erc --severity-all --exit-code-violations \
	  -o $(OUT)/$(PROJECT)-erc.rpt $(SCH)

pdf: | $(OUT)
	$(KICAD_CLI) sch export pdf -o $(OUT)/$(PROJECT)-sch.pdf $(SCH)

netlist: | $(OUT)
	$(KICAD_CLI) sch export netlist --format kicadsexpr -o $(OUT)/$(PROJECT).net $(SCH)
	python3 netlist_summary.py $(OUT)/$(PROJECT).net > $(OUT)/$(PROJECT)-nets.txt
	@echo "Saved net summary to $(OUT)/$(PROJECT)-nets.txt"

upgrade:
	$(KICAD_CLI) sch upgrade $(SCH)

# 基板の表と裏、回路図を SVG に出し、600dpi の PNG にしてから、印を重ねる
images: | $(OUT)
	mkdir -p $(OUT)/img images
	$(KICAD_CLI) pcb export svg --layers F.Cu,F.Silkscreen,Edge.Cuts --mode-single \
	  --fit-page-to-board --exclude-drawing-sheet --drill-shape-opt 2 \
	  -o $(OUT)/img/front.svg $(PCB)
	$(KICAD_CLI) pcb export svg --layers B.Cu,F.Silkscreen,Edge.Cuts --mode-single \
	  --fit-page-to-board --exclude-drawing-sheet --drill-shape-opt 2 \
	  -o $(OUT)/img/back.svg $(PCB)
	$(KICAD_CLI) sch export svg --exclude-drawing-sheet -o $(OUT)/img/ $(SCH)
	magick -density 600 -background white $(OUT)/img/front.svg -flatten $(OUT)/img/front.png
	magick -density 600 -background white $(OUT)/img/back.svg -flatten $(OUT)/img/back.png
	magick -density 600 -background white $(OUT)/img/$(PROJECT).svg -flatten $(OUT)/img/sch.png
	python3 tools/board_images.py

clean:
	rm -rf $(OUT)

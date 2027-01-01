# KiCad の出力を、コンテナの kicad-cli で行う。
#
#   make erc      回路図のチェック (ERC)。結果は out/<名前>-erc.rpt
#   make pdf      回路図を PDF にする。out/<名前>-sch.pdf
#   make netlist  ネットリスト (どのピンがどのネットにつながっているか) を出す。
#                 out/<名前>.net と、ネットごとの一覧 out/<名前>-nets.txt
#   make upgrade  回路図のファイルを、KiCad の最新の形式に上げる
#   make drc      基板のチェック (DRC と、回路図との食い違い)。結果は out/<名前>-drc.rpt
#   make gerber   基板の工場に送るファイル (ガーバー、ドリル) を out/gerber/ に出し、zip にまとめる
#   make gerber-check  ガーバーを、KiCad とは別の道具 (gerbv) で絵にする。out/gerbv/ に表と裏の PNG
#   make bom      部品表 (値とフットプリントが同じ部品をまとめる) を <名前>/bom.csv に出す (git に入れる)
#   make jlc      JLCPCB の組み立てに送る部品表と位置のファイルを out/<名前>-jlc-bom.csv、-jlc-cpl.csv に出す (v2 用)
#   make images   v1 の資料の画像 (番号の印つき) を h-bridge-v1/images/ に作る。ホストの magick と Pillow を使う
#   make clean    out/ を消す
#
# プロジェクトを選ぶ: make erc PROJECT=h-bridge-v2 (既定は h-bridge-v1)
#
# ホストの KiCad (Flatpak) と、コンテナの kicad-cli は、同じ版にそろえる。
# KiCad のファイルの形式は版で変わり、新しい版で保存したファイルは、古い版では開けない。

KICAD_IMAGE ?= kicad/kicad:10.0.8
PROJECT     ?= h-bridge-v1

SCH := $(PROJECT)/$(PROJECT).kicad_sch
PCB := $(PROJECT)/$(PROJECT).kicad_pcb
OUT := out

# リポジトリの hardware/ を /work として見せる。:Z は SELinux 用 (SELinux のない環境では無視される)。
# コンテナの中のユーザーは uid 1000 なので、ホストの uid が 1000 なら、出力のファイルの持ち主もそろう。
KICAD_CLI := docker run --rm -v "$(CURDIR)":/work:Z -w /work $(KICAD_IMAGE) kicad-cli

.PHONY: erc pdf netlist upgrade drc gerber gerber-check bom jlc images clean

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

# DRC。ベタを塗り直してから調べる (基板のファイルは書き換えない)
drc: | $(OUT)
	$(KICAD_CLI) pcb drc --schematic-parity --severity-all --exit-code-violations --refill-zones \
	  -o $(OUT)/$(PROJECT)-drc.rpt $(PCB)

# ガーバー (2 層: 銅、レジスト、シルク、外形) とドリル (Excellon、mm、PTH と NPTH を分ける)。
# DRC が通ってから出す
GERBER_LAYERS := F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts
gerber: drc
	rm -rf $(OUT)/gerber && mkdir -p $(OUT)/gerber
	$(KICAD_CLI) pcb export gerbers --layers $(GERBER_LAYERS) --subtract-soldermask --check-zones \
	  -o $(OUT)/gerber/ $(PCB)
	$(KICAD_CLI) pcb export drill --format excellon --excellon-units mm --excellon-separate-th \
	  --generate-map --map-format pdf -o $(OUT)/gerber/ $(PCB)
	cd $(OUT)/gerber && rm -f ../$(PROJECT)-gerber.zip && zip -q ../$(PROJECT)-gerber.zip *.g* *.drl
	@echo "Saved $(OUT)/$(PROJECT)-gerber.zip"

# ガーバーを、KiCad とは別の道具 (gerbv) で絵にして確かめる。gerbv は Debian のコンテナに、そのつど入れる
GERBV_IMAGE ?= debian:stable-slim
gerber-check:
	rm -rf $(OUT)/gerbv && mkdir -p $(OUT)/gerbv
	docker run --rm -v "$(CURDIR)/$(OUT)/gerber":/g:ro,Z -v "$(CURDIR)/$(OUT)/gerbv":/o:Z -w /g $(GERBV_IMAGE) sh -c '\
	  apt-get update -qq >/dev/null && apt-get install -y -qq gerbv >/dev/null 2>&1 && \
	  gerbv -x png -D 300 -B 0 -b "#001023" -o /o/top.png \
	    *-Edge_Cuts.gm1 *-PTH.drl *-NPTH.drl *-F_Silkscreen.gto *-F_Mask.gts *-F_Cu.gtl \
	    -f "#ffffff" -f "#000000" -f "#000000" -f "#f2eda1" -f "#30303080" -f "#c83434" && \
	  gerbv -x png -D 300 -B 0 -b "#001023" -o /o/bottom.png \
	    *-Edge_Cuts.gm1 *-PTH.drl *-NPTH.drl *-B_Silkscreen.gbo *-B_Mask.gbs *-B_Cu.gbl \
	    -f "#ffffff" -f "#000000" -f "#000000" -f "#f2eda1" -f "#30303080" -f "#4d7fc4"'
	@echo "Saved $(OUT)/gerbv/top.png, $(OUT)/gerbv/bottom.png (bottom is seen from the top side)"

# 部品表。値とフットプリントが同じ部品を 1 行にまとめる (取り付け穴など、部品表に入れないものは出ない)
# README からリンクするので、out/ ではなくプロジェクトのフォルダに出して git に入れる
bom:
	$(KICAD_CLI) sch export bom --fields 'Reference,Value,Footprint,$${QUANTITY}' \
	  --labels 'Refs,Value,Footprint,Qty' --group-by 'Value,Footprint' --ref-range-delimiter '' \
	  -o $(PROJECT)/bom.csv $(SCH)

# JLCPCB に組み立ててもらうときの部品表と位置。回路図の LCSC の欄に番号がある部品だけが対象
jlc: | $(OUT)
	$(KICAD_CLI) sch export bom --fields 'Reference,Value,Footprint,LCSC' --labels 'Ref,Value,Footprint,LCSC' \
	  -o $(OUT)/$(PROJECT)-parts.csv $(SCH)
	$(KICAD_CLI) pcb export pos --format csv --units mm --side both -o $(OUT)/$(PROJECT)-pos.csv $(PCB)
	python3 tools/jlc_files.py $(OUT)/$(PROJECT)-parts.csv $(OUT)/$(PROJECT)-pos.csv $(OUT)/$(PROJECT)-jlc

upgrade:
	$(KICAD_CLI) sch upgrade $(SCH)

# 基板の表と裏、回路図を SVG に出し、600dpi の PNG にしてから、印を重ねる (v1 専用)
images: PROJECT := h-bridge-v1
images: | $(OUT)
	mkdir -p $(OUT)/img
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
	python3 h-bridge-v1/tools/board_images.py

clean:
	rm -rf $(OUT)

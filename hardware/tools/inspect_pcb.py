# 基板の部品の一覧 (番号、フットプリント、位置、大きさ、ネット) を出す
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    bb = fp.GetBoundingBox(False)
    p = fp.GetPosition()
    nets = " ".join(f"{pad.GetNumber()}:{pad.GetNetname()}" for pad in fp.Pads())
    print(f"{fp.GetReference():5} {fp.GetFPIDAsString():60} pos=({pcbnew.ToMM(p.x):.1f},{pcbnew.ToMM(p.y):.1f}) rot={fp.GetOrientationDegrees():.0f} size={pcbnew.ToMM(bb.GetWidth()):.1f}x{pcbnew.ToMM(bb.GetHeight()):.1f} | {nets}")
print("layers:", b.GetCopperLayerCount())

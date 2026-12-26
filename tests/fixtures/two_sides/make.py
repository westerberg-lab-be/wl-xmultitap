"""A board made with KiCad's own API: one part of three round pads (1.0, 0.8, 0.6 mm are pins 1, 2, 3, on an L), on top and, by KiCad's own Flip, below."""
import sys, pcbnew as k
mm = k.FromMM
b = k.BOARD()
def seg(a, c):
    s = k.PCB_SHAPE(b, k.SHAPE_T_SEGMENT); s.SetStart(k.VECTOR2I(mm(a[0]), mm(a[1]))); s.SetEnd(k.VECTOR2I(mm(c[0]), mm(c[1])))
    s.SetLayer(k.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
P = [(0, 0), (60, 0), (60, 30), (0, 30)]
for i in range(4): seg(P[i], P[(i + 1) % 4])
for side, y in (("T", 8), ("B", 22)):
    for i, a in enumerate((0, 30, 90, 180, 270)):
        f = k.FOOTPRINT(b); f.SetReference(f"{side}{a}"); f.SetValue("L"); f.SetFPID(k.LIB_ID("test", "L3")); f.SetAttributes(k.FP_SMD)
        for pin, d, x, yy in (("1", 1.0, -1.5, -1.0), ("2", 0.8, -1.5, 1.0), ("3", 0.6, 1.5, 1.0)):
            p = k.PAD(f); p.SetNumber(pin); p.SetShape(k.PAD_SHAPE_CIRCLE); p.SetSize(k.VECTOR2I(mm(d), mm(d))); p.SetAttribute(k.PAD_ATTRIB_SMD)
            s = k.LSET(); [s.AddLayer(l) for l in (k.F_Cu, k.F_Mask, k.F_Paste)]; p.SetLayerSet(s); p.SetFPRelativePosition(k.VECTOR2I(mm(x), mm(yy))); f.Add(p)
        b.Add(f); at = k.VECTOR2I(mm(6 + 12 * i), mm(y)); f.SetPosition(at)
        if side == "B": f.Flip(at, k.FLIP_DIRECTION_TOP_BOTTOM)
        f.SetOrientationDegrees(a)
k.SaveBoard(sys.argv[1], b)

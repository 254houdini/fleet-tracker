"""Generate fleet-tracker.kicad_pcb from design.py: a 62 x 46 mm, 4-layer tracker board.
Run with KiCad's bundled python (tools\\check.ps1 does this).

Stackup: F.Cu signals + GND pour | In1.Cu solid GND | In2.Cu VBAT plane | B.Cu signals + GND pour.
GND and VBAT pads drop to their plane through a via next to the pad (via-in-pad for the module's inner
ground pads), so only signals and VBUS are routed as tracks. All parts are on the top side.
Coordinates: board-local mm, origin = top-left corner of the board.
"""
import os, sys, math, heapq, uuid
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
import design

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPLIB = os.path.join(design.KICAD_SHARE, 'footprints')
OX, OY = 100.0, 100.0
W, H, RC = 62.0, 46.0, 3.0
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
MM = pcbnew.FromMM
CLR = 0.15           # copper clearance (JLCPCB / PCBWay standard capability is 0.1 mm)
CLR_DRC = CLR
TW, TW_PWR, TW_RF = 0.2, 0.3, 0.3    # RF: ~50 ohm microstrip needs the fab's stackup; 0.3 mm is a placeholder to confirm
VIA_D, VIA_H = 0.6, 0.3


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def L(v):
    return (pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY)


PCB_FILE = os.path.join(ROOT, design.PROJECT + '.kicad_pcb')
board = pcbnew.NewBoard(PCB_FILE)
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))
ds.m_TrackMinWidth = MM(0.15); ds.m_MinClearance = MM(0.15)
ds.m_ViasMinSize = MM(0.5); ds.m_MinThroughDrill = MM(0.25); ds.m_CopperEdgeClearance = MM(0.3)
ds.m_SolderMaskExpansion = MM(0.05)
ds.m_HoleClearance = MM(0.15)   # the USB-C footprint's locating pegs sit 0.19 mm from its own pads
ds.m_TentViasFront = True; ds.m_TentViasBack = True
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(MM(CLR_DRC)); nc.SetTrackWidth(MM(TW)); nc.SetViaDiameter(MM(VIA_D)); nc.SetViaDrill(MM(VIA_H))
ds.SetAuxOrigin(P(0, H))
tb = board.GetTitleBlock()
tb.SetTitle(design.TITLE); tb.SetRevision('0.1'); tb.SetCompany('fleet-stream')

nets = {}
for n in design.NETS:
    ni = pcbnew.NETINFO_ITEM(board, '/' + n); board.Add(ni); nets[n] = ni
short = lambda s: s[1:] if s.startswith('/') else s
PIN_NET = design.pin_net()

# unused pins get the "unconnected-(REF-PIN-PadN)" nets the schematic netlist gives them (schematic parity)
from gen_schematic import load_lib_symbol
from sexpr import symbol_pins
NC_NET = {}
for ref, (lib_id, *_rest) in design.PARTS.items():
    if ref.startswith('H'):
        continue
    for num, name, *_ in symbol_pins(load_lib_symbol(lib_id)):
        if (ref, num) not in PIN_NET:
            nm = f'unconnected-({ref}-{name}-Pad{num})'
            ni = pcbnew.NETINFO_ITEM(board, nm); board.Add(ni); NC_NET[(ref, num)] = ni


# ------------------------------------------------------------------ drawing helpers
def shape(kind, layer, width=0.0, fill=False):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(kind); s.SetLayer(layer)
    s.SetWidth(MM(width)); s.SetFilled(fill); board.Add(s); return s


def seg(a, b, layer, width):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, width); s.SetStart(P(*a)); s.SetEnd(P(*b)); return s


def text(s, x, y, h, layer, bold=False, mirror=False, halign='c', angle=0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer); t.SetPosition(P(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(h * (0.2 if bold else 0.13)))
    t.SetBold(bold); t.SetMirrored(mirror)
    t.SetHorizJustify({'l': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'c': pcbnew.GR_TEXT_H_ALIGN_CENTER, 'r': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[halign])
    if angle:
        t.SetTextAngleDegrees(angle)
    board.Add(t); return t


def track(pts, layer, net, width=TW):
    out = []
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetLayer(layer)
        t.SetWidth(MM(width)); t.SetNet(nets[net]); board.Add(t); out.append(t)
    return out


def via(x, y, net):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetDrill(MM(VIA_H)); v.SetWidth(MM(VIA_D))
    v.SetLayerPair(F, B); v.SetNet(nets[net]); board.Add(v); return v


# ------------------------------------------------------------------ outline
def corner(cx, cy, a0, a1, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in range(a0, a1 + 1, 10)]


def outline_pts(inset=0.0):
    r = RC - inset
    return corner(W - RC, RC, 270, 360, r) + corner(W - RC, H - RC, 0, 90, r) + corner(RC, H - RC, 90, 180, r) + corner(RC, RC, 180, 270, r)


pts = outline_pts()
for a, b in zip(pts, pts[1:] + pts[:1]):
    seg(a, b, pcbnew.Edge_Cuts, 0.1)

# ------------------------------------------------------------------ parts
PLACE = {  # ref: (x, y, rotation)
    'U1': (22.0, 23.0, 0),
    'J1': (3.1, 22.6, 270), 'R6': (9.6, 18.4, 90), 'R7': (9.6, 26.9, 90),
    'U3': (7.2, 32.6, 0), 'C4': (4.0, 32.6, 90), 'C5': (10.15, 32.6, 90), 'R1': (7.2, 35.6, 0),
    'SW1': (9.6, 41.4, 0), 'R2': (14.6, 39.8, 0), 'D2': (14.6, 42.2, 0),
    'R4': (17.4, 36.6, 0), 'R5': (17.4, 38.0, 0), 'Q1': (20.6, 39.4, 0), 'R3': (24.4, 38.8, 0), 'D1': (24.4, 42.2, 0),
    'C1': (26.4, 7.2, 0), 'C2': (23.2, 8.6, 90), 'C3': (29.6, 8.6, 90), 'C11': (34.6, 31.8, 90),
    'R12': (16.75, 8.4, 90), 'C7': (19.4, 9.2, 0), 'C8': (19.4, 7.4, 0), 'J3': (16.75, 4.2, 0),
    'R13': (35.4, 11.4, 0), 'C9': (33.6, 9.2, 90), 'C10': (37.4, 9.2, 90), 'J4': (40.6, 9.6, 0),
    'R9': (35.6, 16.0, 0), 'R10': (35.6, 17.4, 0), 'R8': (35.6, 18.8, 0),
    'U2': (42.6, 19.4, 0), 'C6': (39.4, 23.6, 0), 'R11': (39.4, 14.8, 0),
    'J2': (50.0, 35.0, 0),
    'H1': (3.5, 3.5, 0), 'H2': (W - 3.5, 3.5, 0), 'H3': (3.5, H - 3.5, 0), 'H4': (W - 3.5, H - 3.5, 0),
}
for i, tp in enumerate(['TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6']):
    PLACE[tp] = (31.0 + 3.0 * i, 42.0, 0)


fps = {}
for ref, (lib_id, value, fpname, extra) in design.PARTS.items():
    lib, name = fpname.split(':')
    libdir = os.path.join(ROOT, 'lib', 'tracker.pretty') if lib == 'tracker' else os.path.join(FPLIB, lib + '.pretty')
    fp = pcbnew.FootprintLoad(libdir, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    x, y, rot = PLACE[ref]
    fp.SetPosition(P(x, y))
    board.Add(fp)
    fp.SetOrientationDegrees(rot)
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetPath(pcbnew.KIID_PATH('/' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'fleet-tracker-' + ref))))
    fp.SetSheetname('/'); fp.SetSheetfile(design.PROJECT + '.kicad_sch')
    if value == 'DNP':
        fp.SetDNP(True)
    if ref.startswith(('TP', 'H')):
        fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
    for k, v in extra.items():
        fp.SetField(k, v)
        try:
            fp.GetField(k).SetVisible(False)
        except Exception:
            pass
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        if ref == 'J1' and pad.GetNumber() == 'SH':
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # shell pads at the board edge: solid to GND
        net = PIN_NET.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(nets[net])
        elif (ref, pad.GetNumber()) in NC_NET:
            pad.SetNet(NC_NET[(ref, pad.GetNumber())])
    fps[ref] = fp


def pads_of(ref, num=None):
    return [p for p in fps[ref].Pads() if num is None or p.GetNumber() == num]


# ------------------------------------------------------------------ routing grid (F and B copper)
G = 0.2
NX, NY = int(W / G) + 1, int(H / G) + 1
LAYERS = (F, B)
OWN = {F: [0] * (NX * NY), B: [0] * (NX * NY)}
NET_ID = {n: i + 1 for i, n in enumerate(design.NETS)}
BLOCK = -1
WMAX = TW
PAD_INFL = CLR + WMAX / 2
TRK_INFL = lambda w: CLR + w / 2 + WMAX / 2
VIA_INFL = CLR + VIA_D / 2 + WMAX / 2


def idx(ix, iy):
    return iy * NX + ix


def mark_rect(layer, x0, y0, x1, y1, owner, infl):
    # exact rounding: only cells whose centre lies inside the inflated rectangle (fine-pitch pads need it)
    ix0, iy0 = max(0, math.ceil((x0 - infl) / G - 1e-6)), max(0, math.ceil((y0 - infl) / G - 1e-6))
    ix1, iy1 = min(NX - 1, math.floor((x1 + infl) / G + 1e-6)), min(NY - 1, math.floor((y1 + infl) / G + 1e-6))
    grid = OWN[layer]
    for iy in range(iy0, iy1 + 1):
        for ix in range(ix0, ix1 + 1):
            k = idx(ix, iy); cur = grid[k]
            grid[k] = owner if cur in (0, owner) else BLOCK


def mark_disc(layer, cx, cy, r, owner):
    ir = int(math.ceil(r / G)); icx, icy = int(round(cx / G)), int(round(cy / G))
    grid = OWN[layer]
    for iy in range(max(0, icy - ir), min(NY, icy + ir + 1)):
        for ix in range(max(0, icx - ir), min(NX, icx + ir + 1)):
            if (ix * G - cx) ** 2 + (iy * G - cy) ** 2 <= r * r:
                k = idx(ix, iy); cur = grid[k]
                grid[k] = owner if cur in (0, owner) else BLOCK


def mark_segment(layer, a, b, half, owner):
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (G / 2)))
    for s in range(n + 1):
        t = s / n
        mark_disc(layer, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, half, owner)


def disc_free(layer, cx, cy, r, nid):
    """True if every cell within r of (cx, cy) - and always the cells around the point - is free or nid."""
    r = max(r, G * 0.75)
    ir = int(math.ceil(r / G)); icx, icy = int(round(cx / G)), int(round(cy / G))
    for iy in range(icy - ir, icy + ir + 1):
        for ix in range(icx - ir, icx + ir + 1):
            if not (0 <= ix < NX and 0 <= iy < NY):
                return False
            if (ix * G - cx) ** 2 + (iy * G - cy) ** 2 <= r * r and OWN[layer][idx(ix, iy)] not in (0, nid):
                return False
    return True


VIAS = []   # every via centre, to keep drilled holes apart (hole-to-hole rule)


def via_spaced(x, y, gap=0.9):
    return all(math.hypot(x - a, y - b) >= gap for a, b in VIAS)


# board edge keep-away
for layer in LAYERS:
    g = OWN[layer]
    m = 0.3 + CLR + WMAX / 2
    for iy in range(NY):
        for ix in range(NX):
            x, y = ix * G, iy * G
            out = x < m or y < m or x > W - m or y > H - m
            cx = RC if x < RC else (W - RC if x > W - RC else None)
            cy = RC if y < RC else (H - RC if y > H - RC else None)
            if cx is not None and cy is not None and math.hypot(x - cx, y - cy) > RC - m:
                out = True
            if out:
                g[idx(ix, iy)] = BLOCK


def pad_rect(p):
    bb = p.GetBoundingBox()
    (x0, y0), (x1, y1) = L(bb.GetOrigin()), L(bb.GetEnd())
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def is_npth(p):
    return p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH


for fp in board.GetFootprints():
    for p in fp.Pads():
        x0, y0, x1, y1 = pad_rect(p)
        name = short(p.GetNetname())
        owner = BLOCK if is_npth(p) or name not in NET_ID else NET_ID[name]
        for layer in LAYERS:
            if is_npth(p) or p.IsOnLayer(layer):
                infl = PAD_INFL + (0.25 if is_npth(p) else 0)
                mark_rect(layer, x0, y0, x1, y1, owner, infl)
# mounting holes: keep a 3.4 mm circle clear on every layer (screw head and washer)
for h in ('H1', 'H2', 'H3', 'H4'):
    x, y, _ = PLACE[h]
    for layer in LAYERS:
        mark_disc(layer, x, y, 2.6 + WMAX / 2, BLOCK)
# a pad's own copper is always reachable for its own net
for fp in board.GetFootprints():
    for p in fp.Pads():
        name = short(p.GetNetname())
        if is_npth(p) or name not in NET_ID:
            continue
        x0, y0, x1, y1 = pad_rect(p)
        for layer in LAYERS:
            if p.IsOnLayer(layer):
                g = OWN[layer]
                for iy in range(max(0, int(math.ceil(y0 / G))), min(NY, int(y1 / G) + 1)):
                    for ix in range(max(0, int(math.ceil(x0 / G))), min(NX, int(x1 / G) + 1)):
                        g[idx(ix, iy)] = NET_ID[name]


def add_via(x, y, net):
    via(x, y, net); VIAS.append((x, y))
    for layer in LAYERS:
        mark_disc(layer, x, y, VIA_INFL, NET_ID[net])


def add_track(pts_, layer, net, width):
    for t in track(pts_, layer, net, width):
        mark_segment(layer, L(t.GetStart()), L(t.GetEnd()), TRK_INFL(width), NET_ID[net])


# ------------------------------------------------------------------ plane fan-out: GND and VBAT pads get a via
U1_INNER = {str(n) for n in range(63, 103)}
fanout_fail = []


def fanout(ref, pad, net, want=1):
    nid = NET_ID[net]
    c = L(pad.GetPosition())
    if ref == 'U1' and pad.GetNumber() in U1_INNER:
        add_via(c[0], c[1], net); return   # via-in-pad (fill and cap these vias: LGA pads must stay flat)
    fc = L(fps[ref].GetPosition())
    x0, y0, x1, y1 = pad_rect(pad)
    half = max(x1 - x0, y1 - y0) / 2
    base = math.atan2(c[1] - fc[1], c[0] - fc[0]) if math.hypot(c[0] - fc[0], c[1] - fc[1]) > 0.05 else -math.pi / 2
    placed = 0
    for d in (half + 0.55, half + 0.8, half + 1.1, half + 1.5):
        for k in range(0, 24):
            a = base + (k // 2 + 1 if k % 2 else -(k // 2)) * math.pi / 12 if k else base
            vx, vy = c[0] + d * math.cos(a), c[1] + d * math.sin(a)
            if not via_spaced(vx, vy) or not all(disc_free(l, vx, vy, VIA_D / 2 + 0.05, nid) for l in LAYERS):
                continue
            n = max(2, int(d / (G / 2)))
            if not all(disc_free(F, c[0] + (vx - c[0]) * s / n, c[1] + (vy - c[1]) * s / n, 0.1, nid) for s in range(n + 1)):
                continue
            add_track([c, (vx, vy)], F, net, 0.3)
            add_via(vx, vy, net)
            placed += 1
            if placed >= want:
                return
    if not placed:
        fanout_fail.append(f'{ref}.{pad.GetNumber()}')


MULTI = {('U1', '32'): 1, ('U1', '52'): 1, ('U1', '53'): 1, ('C1', '1'): 2, ('C1', '2'): 2, ('J2', '1'): 2, ('J2', '2'): 2}
# inner module pads first (fixed positions), then everything else
order = sorted([(ref, p) for ref, fp in fps.items() for p in fp.Pads() if short(p.GetNetname()) in ('GND', 'VBAT')],
               key=lambda rp: (0 if rp[0] == 'U1' and rp[1].GetNumber() in U1_INNER else 1, rp[0]))
done_pads = set()
for ref, p in order:
    key = (ref, round(L(p.GetPosition())[0], 2), round(L(p.GetPosition())[1], 2))   # USB-C has stacked A/B pads
    if key in done_pads:
        continue
    done_pads.add(key)
    if ref == 'J1' and p.GetNumber() == 'SH':
        continue   # shell pads are plated through: they reach the planes on their own
    fanout(ref, p, short(p.GetNetname()), MULTI.get((ref, p.GetNumber()), 1))

# ------------------------------------------------------------------ A* router for the remaining nets
DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)]
LAYER_COST = {F: 1.0, B: 1.6}
VIA_COST = 25.0


def passable(layer, k, nid):
    v = OWN[layer][k]
    return v == 0 or v == nid


def via_ok(ix, iy, nid):
    if not via_spaced(ix * G, iy * G, 0.8):
        return False
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            if dx * dx + dy * dy > 5:
                continue
            x2, y2 = ix + dx, iy + dy
            if not (0 <= x2 < NX and 0 <= y2 < NY):
                return False
            k = idx(x2, y2)
            if not (passable(F, k, nid) and passable(B, k, nid)):
                return False
    return True


def astar(sources, targets, nid, layers, fat=False):
    """fat: the track is wider than WMAX, so the four neighbouring cells must be free as well."""
    tset = set(targets)
    own = {(l, ix, iy) for l, ix, iy in list(sources) + list(targets)}

    def ok(lay, x2, y2):
        if not passable(lay, idx(x2, y2), nid):
            return False
        if fat and (lay, x2, y2) not in own:
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                x3, y3 = x2 + ddx, y2 + ddy
                if 0 <= x3 < NX and 0 <= y3 < NY and not passable(lay, idx(x3, y3), nid):
                    return False
        return True
    tx = [t[1] for t in targets]; ty = [t[2] for t in targets]
    cx, cy = sum(tx) / len(tx), sum(ty) / len(ty)
    h = lambda ix, iy: max(abs(ix - cx), abs(iy - cy)) * 0.7
    best, prev, pq = {}, {}, []
    for s in sources:
        best[s] = 0.0; heapq.heappush(pq, (h(s[1], s[2]), 0.0, s, None))
    while pq:
        f, g, node, d = heapq.heappop(pq)
        if g > best.get(node, 1e18) + 1e-9:
            continue
        if node in tset:
            out = [node]
            while out[-1] in prev:
                out.append(prev[out[-1]])
            return out[::-1]
        lay, ix, iy = node
        for dx, dy, c in DIRS:
            x2, y2 = ix + dx, iy + dy
            if not (0 <= x2 < NX and 0 <= y2 < NY):
                continue
            if not ok(lay, x2, y2):
                continue
            if dx and dy and not (passable(lay, idx(ix + dx, iy), nid) and passable(lay, idx(ix, iy + dy), nid)):
                continue
            ng = g + c * LAYER_COST[lay] + (0.3 if d is not None and d != (dx, dy) else 0)
            nn = (lay, x2, y2)
            if ng < best.get(nn, 1e18):
                best[nn] = ng; prev[nn] = node; heapq.heappush(pq, (ng + h(x2, y2), ng, nn, (dx, dy)))
        if len(layers) == 2 and via_ok(ix, iy, nid):
            other = F if lay == B else B
            nn = (other, ix, iy); ng = g + VIA_COST
            if ng < best.get(nn, 1e18):
                best[nn] = ng; prev[nn] = node; heapq.heappush(pq, (ng + h(ix, iy), ng, nn, None))
    return None


def cells_of_pad(p, layers):
    x0, y0, x1, y1 = pad_rect(p)
    out = []
    for layer in layers:
        if not p.IsOnLayer(layer):
            continue
        for iy in range(int(math.ceil(y0 / G)), int(y1 / G) + 1):
            for ix in range(int(math.ceil(x0 / G)), int(x1 / G) + 1):
                out.append((layer, ix, iy))
    if not out:
        c = L(p.GetPosition())
        out = [(l, int(round(c[0] / G)), int(round(c[1] / G))) for l in layers if p.IsOnLayer(l)]
    return out


def emit(path, net, width):
    pts_ = [(l, ix * G, iy * G) for l, ix, iy in path]
    i = 0
    while i < len(pts_) - 1:
        j = i + 1
        if pts_[j][0] != pts_[i][0]:
            add_via(pts_[i][1], pts_[i][2], net)
            i = j; continue
        dx, dy = round((pts_[j][1] - pts_[i][1]) / G), round((pts_[j][2] - pts_[i][2]) / G)
        while j + 1 < len(pts_) and pts_[j + 1][0] == pts_[i][0] and \
                (round((pts_[j + 1][1] - pts_[j][1]) / G), round((pts_[j + 1][2] - pts_[j][2]) / G)) == (dx, dy):
            j += 1
        add_track([(pts_[i][1], pts_[i][2]), (pts_[j][1], pts_[j][2])], pts_[i][0], net, width)
        i = j


def pad_groups(net):
    """Pads of a net, merged when they share copper (e.g. the module's paired VBAT pads)."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads() if short(p.GetNetname()) == net]
    groups = [set(cells_of_pad(p, list(LAYERS))) for p in pads]
    merged = []
    for g_ in groups:
        for m in merged:
            if m & g_:
                m |= g_; break
        else:
            merged.append(set(g_))
    return merged


ROUTE_ORDER = ['ANT_MAIN', 'RF_MAIN', 'ANT_GNSS', 'RF_GNSS',
               'USIM_VDD', 'USIM_RST', 'USIM_CLK', 'USIM_DATA', 'SIM_RST', 'SIM_CLK', 'SIM_IO',
               'USB_DP', 'USB_DM', 'CC1', 'CC2', 'VBUS', 'PROG', 'CHG_LED', 'CHG_STAT',
               'NET_STATUS', 'Q1_B', 'NET_LED_K', 'NET_LED_A', 'PWRKEY',
               'TXD', 'RXD', 'VDD_EXT', 'RESET_N', 'STATUS']
assert set(ROUTE_ORDER) | {'GND', 'VBAT'} == set(design.NETS), set(design.NETS) - set(ROUTE_ORDER)
failed, narrowed = [], []
for net in ROUTE_ORDER:
    nid = NET_ID[net]
    width = TW_PWR if net in design.POWER_NETS else (TW_RF if net in design.RF_NETS else TW)
    groups = pad_groups(net)
    if len(groups) < 2:
        continue
    tree = set(groups[0]); rest = groups[1:]
    while rest:
        tc = [(c[1], c[2]) for c in tree]
        rest.sort(key=lambda gr: min(abs(next(iter(gr))[1] - a) + abs(next(iter(gr))[2] - b) for a, b in tc[::max(1, len(tc) // 50)]))
        target = rest.pop(0)
        fat = width > WMAX
        w = width
        path = astar(list(tree), list(target), nid, [F], fat) if net in design.RF_NETS else None
        if path is None:
            path = astar(list(tree), list(target), nid, list(LAYERS), fat)
        if path is None and fat:
            w = TW; narrowed.append(net)
            path = astar(list(tree), list(target), nid, list(LAYERS))
        if path is None:
            failed.append(net); break
        emit(path, net, w)
        tree |= set(path) | target

# ------------------------------------------------------------------ zones
def zone(layer, net, name, priority=0, inset=0.5):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(nets[net]); z.SetIsRuleArea(False)
    o = z.Outline(); o.NewOutline()
    for x, y in outline_pts(inset):
        o.Append(MM(OX + x), MM(OY + y))
    z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.35))
    z.SetZoneName(name); z.SetAssignedPriority(priority)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z); return z


zone(F, 'GND', 'GND_TOP'); zone(IN1, 'GND', 'GND_PLANE'); zone(IN2, 'VBAT', 'VBAT_PLANE'); zone(B, 'GND', 'GND_BOTTOM')
# ground stitching around the edge ties the top and bottom pours to the plane
for t in [i / 60 for i in range(60)]:
    per = 2 * (W + H)
    s = t * per
    if s < W: x, y = s, 1.2
    elif s < W + H: x, y = W - 1.2, s - W
    elif s < 2 * W + H: x, y = W - (s - W - H), H - 1.2
    else: x, y = 1.2, H - (s - 2 * W - H)
    x, y = min(max(x, 1.2), W - 1.2), min(max(y, 1.2), H - 1.2)
    if math.hypot(min(x, W - x) - RC, min(y, H - y) - RC) < RC and min(x, W - x) < RC and min(y, H - y) < RC:
        continue
    if all(disc_free(l, x, y, VIA_D / 2 + 0.05, NET_ID['GND']) for l in LAYERS):
        add_via(x, y, 'GND')
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

# ------------------------------------------------------------------ silkscreen
SILK = pcbnew.F_SilkS
text('LTE', 16.75, 1.6, 0.8, SILK, bold=True)
text('GNSS', 40.6, 6.9, 0.8, SILK, bold=True)
text('eSIM', 42.6, 23.4, 0.8, SILK, bold=True)
text('USB-C', 7.2, 15.4, 0.8, SILK, bold=True)
text('PWR', 9.6, 39.2, 0.8, SILK)
text('NET', 24.4, 44.4, 0.8, SILK)
text('CHG', 14.6, 44.4, 0.8, SILK)
text('BAT', 44.8, 35.0, 0.8, SILK, bold=True, halign='r')
for tp, net in design.TP_NETS.items():
    x, y, _ = PLACE[tp]
    text({'VDD_EXT': '1V8', 'RESET_N': 'RST', 'STATUS': 'STA'}.get(net, net), x, y - 1.6, 0.8, SILK)
text('fleet-stream tracker', 53.0, 6.0, 1.0, SILK, bold=True)
text('LTE-M / NB-IoT + GNSS', 53.0, 7.9, 0.8, SILK)
text('rev 0.1', 53.0, 9.5, 0.8, SILK)
text('fleet-stream tracker rev 0.1', W / 2, H / 2, 1.5, pcbnew.B_SilkS, bold=True, mirror=True)
text('4-layer: GND / GND / VBAT / GND  -  1.6 mm', W / 2, H / 2 + 2.6, 0.8, pcbnew.B_SilkS, mirror=True)

pcbnew.SaveBoard(PCB_FILE, board)
print('tracks:', len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]),
      '| vias:', len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]))
print('fan-out failed:', fanout_fail or 'none')
print('router:', 'all nets routed' if not failed else 'FAILED: ' + str(failed))
print('narrowed to 0.2 mm where a wide track did not fit:', sorted(set(narrowed)) or 'none')

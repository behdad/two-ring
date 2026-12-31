#!/usr/bin/env python3
"""Two Ring: a font that runs the Turing machine you type.

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:0000000000>0000.....

Rules (states A, B, ... split by _, each a triple per symbol: write, move, next),
a colon, the tape (> before the cell to start on), and a clock: a dot for each
step, or ! to run till it halts.  All of it is GSUB.  See DESIGN.md.
"""
import sys
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.otlLib import builder as B

Q = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
S = "0123456789"
FREE, ROOM = 9, 64                    # ! is good for 2^9 steps, and this many cells past the tape typed
RUN, TAPE = 16, 14                    # doublings: at most 2^n steps by dots, and cells to seek or rewind over
IGNORE_MARKS, FILTER = 0x8, 0x10
KEYS = [q + s for q in Q for s in S]

# ---- glyphs
raw = {**dict(zip(S, "zero one two three four five six seven eight nine".split())), "-": "hyphen", "_": "underscore", ":": "colon", ">": "greater", ".": "period", "!": "exclam"}
raw.update({q: q for q in Q})
W = {(k, w): f"W.{k}.{w}" for k in KEYS for w in S}
M = {(k, d): f"M.{k}.{d}" for k in KEYS for d in "LR"}
N = {(k, q): f"N.{k}.{q}" for k in KEYS for q in Q}          # next state
X = {(k, q): f"X.{k}.{q}" for k in KEYS for q in Q}          # next state, one without rules: halts
D = {k: f"D.{k}" for k in KEYS}                               # - of ---
SYM = S + "m"                                                 # m: the > on the tape
c = {s: f"c.{s}" for s in SYM}                                # a cell in a stack
b = {s: f"b.{s}" for s in S}                                  # a cell being moved in the rewind
bar = {s: f"bar.{s}" for s in SYM + "e"}                      # top of the right stack; e: empty
QQ = [(q, h) for h in "gx" for q in Q]                        # next state, going on or halting
G = {**{(q, h): f"G{h}.{q}" for q, h in QQ}, ("s", "g"): "Gs"}   # head, its symbol not read yet; s: seeking
H = {(q, s): f"H.{q}{s}" for q in Q for s in S}
Z = {(q, s): f"Z.{q}{s}" for q in Q for s in S}               # halted
Hs = {s: f"Hs.{s}" for s in SYM}
I1 = {w: f"I.{w}" for w in S}; I2 = {(w, d): f"I.{w}{d}" for w in S for d in "LR"}
P = {(w, d, q, h): f"P.{w}{d}.{h}{q}" for w in S for d in "LR" for q, h in QQ}   # the rule fetched
sep0, sep, sepB, tick, bang, dot, under = "sep0", "sep", "sepB", "tick", "bang", "dot", "under"
room = "room"
tile = {s: f"tile.{s}" for s in S}
head = {(q, s): f"head.{q}{s}" for q in Q for s in S}
done = {(q, s): f"done.{q}{s}" for q in Q for s in S}
marks = [*W.values(), *M.values(), *N.values(), *X.values(), *D.values(), *c.values(), sep0, sep, dot, under]
bases = [*b.values(), *bar.values(), *G.values(), *H.values(), *Z.values(), *Hs.values(), *I1.values(), *I2.values(), *P.values(), sepB, tick, bang, room]
shown = [*tile.values(), *head.values(), *done.values(), "nil"]

def make(src, out):
    f = TTFont(src, recalcTimestamp=False)         # the same font each time it's built, for the hash in its address
    for t in ("GSUB", "GPOS", "GDEF", "kern", "DSIG", "hdmx", "VDMX", "LTSH", "fpgm", "prep", "cvt ", "gasp", "meta", "FFTM"):
        if t in f: del f[t]
    f.setGlyphOrder(f.getGlyphOrder())
    cmap = f.getBestCmap()
    name = {ch: cmap[ord(ch)] for ch in raw}
    keep = [".notdef"] + [g for u, g in sorted(cmap.items()) if u < 0x250]
    from fontTools import subset
    o = subset.Options(); o.layout_features = []; o.hinting = False; o.glyph_names = True; o.name_IDs = ["*"]
    sb = subset.Subsetter(o); sb.populate(glyphs=keep, unicodes=[u for u in cmap if u < 0x250]); sb.subset(f)
    glyf, hmtx = f["glyf"], f["hmtx"]
    adv = hmtx["zero"][0]; upem = f["head"].unitsPerEm
    colr = draw(f, name, adv, upem)
    for g in marks + bases + ["nil"]:
        glyf[g] = Glyph(); glyf[g].numberOfContours = 0; hmtx[g] = (0, 0)
    order = [*f.getGlyphOrder()]
    order += [g for g in marks + bases + shown if g not in set(order)]
    f.setGlyphOrder(order); glyf.glyphOrder = order
    gsub(f, name); colours(f, colr)
    f["maxp"].numGlyphs = len(order)
    f["post"].formatType = 2.0; f["post"].extraNames = []; f["post"].mapping = {}
    for r in list(f["name"].names):
        if r.nameID in (1, 16): r.string = "Two Ring"
        elif r.nameID in (3, 4): r.string = "Two Ring Regular"
        elif r.nameID == 6: r.string = "TwoRing-Regular"
        elif r.nameID == 7: f["name"].names.remove(r)
    f.save(out)
    try: f.flavor = "woff2"; f.save(out.replace(".ttf", ".woff2"))
    except ImportError: import subprocess; subprocess.run(["woff2_compress", out], check=True, capture_output=True)
    return f

PALETTE = ["#ecdcdc", "#333333", "#3aa6a0", "#e0a030", "#4a78c8", "#8a5cb8", "#e58fb8", "#8a6242", "#8fc6ea", "#c3c04a",   # symbols 0 to 9
           "#c84e4e", "#4c9a4c", "#ffffff"]   # the head, the head halted, its letter

def draw(f, name, adv, upem):
    """The tape's tiles, a colour for each symbol; the head is a disc on its tile, with its state's letter."""
    glyf, hmtx = f["glyf"], f["hmtx"]
    w = int(.8 * upem); g = int(.03 * upem); bot = int(-.08 * upem); cx, cy = w // 2, bot + w // 2; rad = int(.33 * upem); sc = .72
    def rect(p, x0, y0, x1, y1, hole=False):
        pts = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
        if hole: pts.reverse()
        p.moveTo(pts[0]); [p.lineTo(q) for q in pts[1:]]; p.closePath()
    def put(gl, p): glyf[gl] = p.glyph(); glyf[gl].recalcBounds(glyf); hmtx[gl] = (w, glyf[gl].xMin)
    colr = {}
    p = TTGlyphPen(None); rect(p, g, bot + g, w - g, bot + w - g); put("square", p)
    p = TTGlyphPen(None); k = rad * 1.0824; from math import cos, sin, pi
    p.qCurveTo(*[(int(cx + k * cos(-a * pi / 4)), int(cy + k * sin(-a * pi / 4))) for a in range(8)], None); p.closePath(); put("disc", p)
    # Without colour: 0 is an empty tile, 1 a full one, the others have their digit.
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    caps = f["OS/2"].sCapHeight or int(.7 * upem); glyphs = f.getGlyphSet()
    digit = {s: DecomposingRecordingPen(glyphs) for s in S}
    for s in S: glyphs[name[s]].draw(digit[s])
    for s in S:
        p = TTGlyphPen(None); rect(p, g, bot + g, w - g, bot + w - g); t = int(.05 * upem)
        if s != "1": rect(p, g + t, bot + g + t, w - g - t, bot + w - g - t, True)
        if s > "1": digit[s].replay(TransformPen(p, (sc, 0, 0, sc, int(cx - adv * sc / 2), int(cy - caps * sc / 2))))
        put(tile[s], p); colr[tile[s]] = [("square", int(s))]
    for q in Q:
        p = TTGlyphPen({name[q]: None}); p.addComponent(name[q], (sc, 0, 0, sc, int(cx - adv * sc / 2), int(cy - caps * sc / 2))); put("letter." + q, p)
        for s in S:
            for gl, colour in ((head[q, s], 10), (done[q, s], 11)):
                p = TTGlyphPen({"letter." + q: None}); p.addComponent("letter." + q, (1, 0, 0, 1, 0, 0)); put(gl, p)
                colr[gl] = [("square", int(s)), ("disc", colour), ("letter." + q, 12)]
    f["hhea"].ascent = f["OS/2"].sTypoAscender = f["OS/2"].usWinAscent = int(.98 * upem)
    f["hhea"].descent = f["OS/2"].sTypoDescender = int(-.26 * upem); f["OS/2"].usWinDescent = int(.26 * upem)
    f["hhea"].lineGap = f["OS/2"].sTypoLineGap = 0
    return colr

def colours(f, colr):
    from fontTools.colorLib.builder import buildCOLR, buildCPAL
    f["COLR"] = buildCOLR(colr, version=0)
    f["CPAL"] = buildCPAL([[tuple(int(x[i:i+2], 16) / 255 for i in (1, 3, 5)) + (1,) for x in PALETTE]])

def gsub(f, name):
    gm = f.getReverseGlyphMap(); R = {ch: name[ch] for ch in raw}
    lookups, sets, top = [], [], []
    def cov(gl): x = ot.Coverage(); x.glyphs = sorted(set(gl), key=gm.__getitem__); return x
    def cdef(d): x = ot.ClassDef(); x.classDefs = d; return x
    def add(t, subs, flag=0, filt=None):
        l = ot.Lookup(); l.LookupType = t; l.LookupFlag = flag; l.SubTable = subs; l.SubTableCount = len(subs)
        if filt is not None:
            l.LookupFlag |= FILTER; filt = tuple(sorted(set(filt), key=gm.__getitem__))
            if filt not in sets: sets.append(filt)
            l.MarkFilteringSet = sets.index(filt)
        lookups.append(l); return len(lookups) - 1
    def single(m): s = ot.SingleSubst(); s.mapping = m; return add(1, [s])
    def multiple(m): s = ot.MultipleSubst(); s.mapping = {k: list(v) for k, v in m.items()}; return add(2, [s])
    def ligature(m): return add(4, [B.buildLigatureSubstSubtable(m)])
    def rec(i, l): r = ot.SubstLookupRecord(); r.SequenceIndex = i; r.LookupListIndex = l; return r
    def ctx(inp, recs, back=(), look=()):          # back: nearest first
        s = ot.ChainContextSubst(); s.Format = 3
        s.BacktrackCoverage = [cov(x) for x in back]; s.BacktrackGlyphCount = len(back)
        s.InputCoverage = [cov(x) for x in inp]; s.InputGlyphCount = len(inp)
        s.LookAheadCoverage = [cov(x) for x in look]; s.LookAheadGlyphCount = len(look)
        s.SubstLookupRecord = [rec(*r) for r in recs]; s.SubstCount = len(recs); return s
    def classes(first, back, inp, rules):          # rules: {input class: [(back, more input, recs)]}
        s = ot.ChainContextSubst(); s.Format = 2; s.Coverage = cov(first)
        s.BacktrackClassDef, s.InputClassDef, s.LookAheadClassDef = cdef(back), cdef(inp), cdef({})
        n = max(rules) + 1; s.ChainSubClassSet = []
        for i in range(n):
            if i not in rules: s.ChainSubClassSet.append(None); continue
            x = ot.ChainSubClassSet(); x.ChainSubClassRule = []
            for bk, more, recs in rules[i]:
                r = ot.ChainSubClassRule(); r.Backtrack = list(bk); r.BacktrackGlyphCount = len(bk)
                r.Input = list(more); r.InputGlyphCount = len(more) + 1; r.LookAhead = []; r.LookAheadGlyphCount = 0
                r.SubstLookupRecord = [rec(*q) for q in recs]; r.SubstCount = len(recs); x.ChainSubClassRule.append(r)
            x.ChainSubClassRuleCount = len(x.ChainSubClassRule); s.ChainSubClassSet.append(x)
        s.ChainSubClassSetCount = n; return s
    def loop(l, guard, depth, flag=IGNORE_MARKS):  # a lookup that runs l up to 2^depth times, while the guard matches
        for _ in range(depth): l = add(6, [ctx(guard[:1], [(0, l), (0, l)], look=guard[1:])], flag)
        return l
    cells, heads, halts, bars = list(c.values()), list(H.values()), list(Z.values()), list(bar.values())

    # 1. Tag each typed triple with the state and symbol it's the rule for: as the one before it, plus one.
    tagWN, tagM = {}, {}
    for k in KEYS:
        tagWN[k] = single({**{R[w]: W[k, w] for w in S}, **{R[q]: N[k, q] for q in Q}, R["-"]: D[k]})
        tagM[k] = single({**{R[d]: M[k, d] for d in "LR"}, R["-"]: D[k]})
    ic = {**{R[w]: 1 for w in S}, **{R[q]: 3 for q in Q}, R["L"]: 2, R["R"]: 2, R["-"]: 4}
    bc = {g: 1 + KEYS.index(k) for (k, _), g in N.items()}; bc.update({g: 1 + KEYS.index(k) for k, g in D.items()}); bc[under] = len(KEYS) + 1; ic[R["_"]] = 5
    def tagrules(more):
        out = []
        for i, k in enumerate(KEYS):
            t = KEYS[i + 1] if k[1] != S[-1] else None
            out.append(([i + 1], more, [(0, tagWN[t]), (1, tagM[t]), (2, tagWN[t])] if t else []))
            t = Q[Q.index(k[0]) + 1] + "0" if k[0] != Q[-1] else None
            out.append(([len(KEYS) + 1, i + 1], more, [(0, tagWN[t]), (1, tagM[t]), (2, tagWN[t])] if t else []))
        return out + [([], more, [(0, tagWN["A0"]), (1, tagM["A0"]), (2, tagWN["A0"])])]
    ul = single({R["_"]: under}); row = [([i + 1], [], [(0, ul)]) for i in range(len(KEYS))]
    top.append(add(6, [classes([*(R[w] for w in S), R["-"], R["_"]], bc, ic, {1: tagrules([2, 3]) + tagrules([2, 2]), 4: tagrules([4, 4]), 5: row})]))
    # A next state with no rules of its own halts.
    chk = []
    for q in Q:
        row = [W[q + "0", w] for w in S] + [D[q + "0"]]; ns = [N[k, q] for k in KEYS]
        stop = single({N[k, q]: X[k, q] for k in KEYS})
        chk.append(add(6, [ctx([ns], [], back=[row]), ctx([ns], [], look=[row]), ctx([ns], [(0, stop)])], filt=row))
    top.append(add(6, [classes(N.values(), {}, {g: 1 + Q.index(q) for (_, q), g in N.items()}, {1 + i: [([], [], [(0, l)])] for i, l in enumerate(chk)})]))

    # 2. The colon after them, the tape, the clock.
    # The clock: a tick for each dot, and each step burns one; for a !, room for the tape to grow.
    one = single({R[":"]: sep0, R[">"]: c["m"], **{R[s]: c[s] for s in S}}); fuel = multiple({R["."]: [dot, tick], R["!"]: [room] * ROOM + [bang]})
    top.append(add(6, [ctx([[R[":"]]], [(0, one)], back=[[*N.values(), *X.values(), *D.values()]]),
                       ctx([[R[s] for s in S] + [R[">"]]], [(0, one)], back=[[sep0, *cells]]),
                       ctx([[R["."], R["!"]]], [(0, fuel)], back=[[sep0, *cells, tick]])]))
    blank = single({c["m"]: c["0"]})
    top.append(add(6, [ctx([[c["m"]]], [(0, blank)], back=[[c["m"]]])], filt=[c["m"]]))   # only the first >
    seekset = multiple({sep0: [sep, G["s", "g"], bar["e"]]}); startset = multiple({sep0: [sep, G["A", "g"], bar["e"]]})
    top.append(add(6, [ctx([[sep0]], [(0, seekset)], look=[[c["m"]]]), ctx([[sep0]], [(0, startset)])], filt=[c["m"], sep0]))

    # The head: H, the left stack after it (nearest first), a bar that is the top of the right stack, and the rest of that.
    barlig = ligature({(bar[t], c[s]): bar[s] for t in SYM + "e" for s in SYM})
    empty = single({g: bar["e"] for g in bars})
    popbar = add(6, [ctx([bars, cells], [(0, barlig)]), ctx([bars], [(0, empty)])])
    push = {w: multiple({bar[t]: [bar[w]] + ([c[t]] if t != "e" else []) for t in S + "e"}) for w in S}
    read = {}
    for s in SYM:
        m = {G["s", "g"]: Hs[s]}
        if s != "m": m.update({G[q, h]: (H if h == "g" else Z)[q, s] for q, h in QQ})
        read[s] = single(m)
    top.append(barlig)
    def load(first): return [ctx([first, [bar[t]]], [(1, popbar), (0, read["0" if t == "e" else t])]) for t in SYM + "e"]
    top.append(add(6, load([G["s", "g"], G["A", "g"]]), IGNORE_MARKS))

    # 3. Seek: right, to the >.
    go = multiple({Hs[s]: [G["s", "g"], c[s]] for s in S}); start = single({Hs["m"]: G["A", "g"]})
    subs = []
    for first, l in ((list(Hs[s] for s in S), go), ([Hs["m"]], start)):
        for t in SYM + "e": subs.append(ctx([first, [bar[t]]], [(1, popbar), (0, l), (0, read["0" if t == "e" else t])]))
    top.append(loop(add(6, subs, IGNORE_MARKS), [list(Hs.values())], TAPE))

    # 4. A step.  Fetch the head's rule: of all that's typed, a filter set lets it see that one only.
    x = {w: single({g: I1[w] for g in heads}) for w in S}
    y = {d: single({I1[w]: I2[w, d] for w in S}) for d in "LR"}
    v = {(q, h): single({I2[w, d]: P[w, d, q, h] for w in S for d in "LR"}) for q, h in QQ}
    bc = {**{g: 1 + S.index(w) for (_, w), g in W.items()}, **{g: 1 + len(S) + "LR".index(d) for (_, d), g in M.items()},
          **{g: 3 + len(S) + QQ.index((q, "g")) for (_, q), g in N.items()}, **{g: 3 + len(S) + QQ.index((q, "x")) for (_, q), g in X.items()}}
    fetch = classes(heads, bc, {g: 1 for g in heads}, {1: [([3 + len(S) + i, 1 + len(S) + "LR".index(d), 1 + S.index(w)], [], [(0, x[w]), (0, y[d]), (0, v[qh])])
                    for i, qh in enumerate(QQ) for d in "LR" for w in S]})
    find = {k: add(6, [fetch], filt=[W[k, w] for w in S] + [M[k, d] for d in "LR"] + [t[k, q] for t in (N, X) for q in Q]) for k in KEYS}
    norule = single({H[k]: Z[k] for k in H})
    dispatch = add(6, [classes(heads, {}, {H[k[0], k[1]]: 1 + i for i, k in enumerate(KEYS)}, {1 + i: [([], [], [(0, find[k]), (0, norule)])] for i, k in enumerate(KEYS)})])
    # Then do it: write and move, which is a push on one stack and a pop off the other.
    # The line mustn't grow as it runs: HarfBuzz gives up on a rule whose nested lookups add more than 64 glyphs, and the
    # loop's outer ones add up all the steps in them.  So each step by a dot deletes its tick, and with a ! each new
    # cell deletes one of its room; none left, and the head stays G, not read, and the run is over.
    drop1 = multiple({tick: [], room: []}); gs = [G[qh] for qh in QQ]
    right = multiple({P[w, "R", q, h]: [G[q, h], c[w]] for w in S for q, h in QQ})
    left = single({P[w, "L", q, h]: G[q, h] for w in S for q, h in QQ})
    popleft = ligature({(G[q, h], c[s]): (H if h == "g" else Z)[q, s] for q, h in QQ for s in S})
    grow = add(6, [ctx([gs, bars, [room]], [(2, drop1), (0, read["0"])]), ctx([gs, bars], [], look=[[bang]]), ctx([gs], [(0, read["0"])])], IGNORE_MARKS)
    subs = [ctx([[P[w, "R", q, h] for w in S for q, h in QQ], [bar[t]]], [(1, popbar), (0, right), (0, grow if t == "e" else read[t])]) for t in S + "e"]
    subs += [ctx([[P[w, "L", q, h] for q, h in QQ], bars], [(1, push[w]), (0, left), (0, popleft), (0, grow)]) for w in S]
    act = add(6, subs, IGNORE_MARKS)
    bydot = add(6, [ctx([heads, bars, [tick]], [(2, drop1), (0, dispatch), (0, act)])], IGNORE_MARKS)
    top.append(loop(bydot, [heads, bars, [tick]], RUN))
    free = add(6, [ctx([heads], [(0, dispatch), (0, act)])], IGNORE_MARKS)
    free = loop(free, [heads, bars, [room, bang]], FREE - 1)
    # The last doubling takes the bar in too: if the line got shorter, HarfBuzz would go on from the head, and run it all again.
    top.append(add(6, [ctx([heads, bars], [(0, free), (0, free)], look=[[room, bang]])], IGNORE_MARKS))

    # 5. Rewind: the left stack, nearest first, back into the order of the tape.
    hz = heads + halts + gs
    toB = single({c[s]: b[s] for s in S}); expose = add(6, [ctx([hz, [c[s] for s in S]], [(1, toB)])])
    drop = ligature({(h, b[s]): h for h in hz for s in S}); ins = {s: multiple({sepB: [sepB, c[s]]}) for s in S}
    top += [single({sep: sepB}), expose]
    back = add(6, [ctx([[sepB], hz, [b[s]]], [(1, drop), (0, ins[s]), (2, expose)]) for s in S], IGNORE_MARKS)
    top.append(loop(back, [[sepB], hz, list(b.values())], TAPE))

    # 6. What's shown.
    m = {**{g: R[w] for (_, w), g in W.items()}, **{g: R[d] for (_, d), g in M.items()}, **{g: R[q] for t in (N, X) for (_, q), g in t.items()},
         **{g: R["-"] for g in D.values()}, **{c[s]: tile[s] for s in S}, c["m"]: "nil", **{bar[s]: tile[s] for s in S}, bar["e"]: "nil", bar["m"]: "nil",
         **{H[k]: head[k] for k in H}, **{Z[k]: done[k] for k in Z}, sepB: R[":"], sep: R[":"], sep0: R[":"], under: R["_"], dot: R["."], tick: "nil", room: "nil", bang: R["!"], **{G[q, h]: (head if h == "g" else done)[q, "0"] for q, h in QQ}}
    top.append(single(m))

    # HarfBuzz applies a feature's lookups in the order of the lookup list: put these first, in theirs.
    order = [lookups[i] for i in top]; first = {}
    new = order + [l for i, l in enumerate(lookups)]
    base = len(order)
    seen = set()
    for l in lookups:
        for s in l.SubTable:
            if id(s) in seen: continue
            seen.add(id(s))
            rs = getattr(s, "SubstLookupRecord", None) or [r for x in getattr(s, "ChainSubClassSet", None) or [] if x for y in x.ChainSubClassRule for r in y.SubstLookupRecord]
            for r in rs: r.LookupListIndex += base
    t = f["GSUB"] = newTable("GSUB"); g = t.table = ot.GSUB(); g.Version = 0x00010000
    g.LookupList = ot.LookupList(); g.LookupList.Lookup = new; g.LookupList.LookupCount = len(new)
    fr = ot.FeatureRecord(); fr.FeatureTag = "ccmp"; fr.Feature = ot.Feature(); fr.Feature.FeatureParams = None
    fr.Feature.LookupListIndex = list(range(base)); fr.Feature.LookupCount = base
    g.FeatureList = ot.FeatureList(); g.FeatureList.FeatureRecord = [fr]; g.FeatureList.FeatureCount = 1
    g.ScriptList = ot.ScriptList(); g.ScriptList.ScriptRecord = []
    for tag in ("DFLT", "latn"):
        r = ot.ScriptRecord(); r.ScriptTag = tag; r.Script = ot.Script(); d = r.Script.DefaultLangSys = ot.DefaultLangSys()
        d.LookupOrder = None; d.ReqFeatureIndex = 0xFFFF; d.FeatureIndex = [0]; d.FeatureCount = 1
        r.Script.LangSysRecord = []; r.Script.LangSysCount = 0; g.ScriptList.ScriptRecord.append(r)
    g.ScriptList.ScriptCount = 2
    gdef = f["GDEF"] = newTable("GDEF"); d = gdef.table = ot.GDEF(); d.Version = 0x00010002
    d.GlyphClassDef = ot.GlyphClassDef(); ms = set(marks); d.GlyphClassDef.classDefs = {x: 3 if x in ms else 1 for x in f.getGlyphOrder()[1:]}
    d.AttachList = d.LigCaretList = d.MarkAttachClassDef = None
    d.MarkGlyphSetsDef = ot.MarkGlyphSetsDef(); d.MarkGlyphSetsDef.MarkSetTableFormat = 1
    d.MarkGlyphSetsDef.Coverage = [cov(x) for x in sets]; d.MarkGlyphSetsDef.MarkSetCount = len(sets)
    print("lookups", len(new), "of them passes", base, "| mark sets", len(sets), "| glyphs", len(f.getGlyphOrder()))

if __name__ == "__main__":
    import os
    os.makedirs("dist", exist_ok=True)
    f = make(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/google-fonts/ofl/ptmono/PTM55FT.ttf"), "dist/TwoRing.ttf")
    # The host keeps fonts cached for long: a new one needs a new address.
    import hashlib, re
    v = hashlib.sha256(open("dist/TwoRing.woff2", "rb").read()).hexdigest()[:10]
    page = open("index.html").read(); open("index.html", "w").write(re.sub(r"(TwoRing\.(?:woff2|ttf))(\?v=\w+)?", r"\1?v=" + v, page))
    g = TTFont("dist/TwoRing.ttf")
    print({t: g.reader.tables[t].length for t in ("GSUB", "GDEF", "glyf")}, {x: os.path.getsize("dist/" + x) for x in os.listdir("dist")})

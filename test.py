"""Random machines, and known ones, through hb-shape and through sim.py: every glyph the same.   test.py [n] [hb-shape ...]"""
import random, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from sim import *
n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
shapers = [a for a in sys.argv[2:] if not a.isdigit()] or ["hb-shape"]
KNOWN = ["1RB1LB_1LA1RZ:>!", "1RB1LB_1LA1RZ:0000>0000......", "1RB1RZ_1LB0RC_1LC1LA:!", "1RB1LB_1LA0LC_1RZ1LD_1RD0RA:00000000000>0000!",
         "1RB2LB1RZ_2LA2RB1LB:0000>0000!", "1RA1RA:!", "1LA1LA:!", "1LA1LA:0000>0000" + "." * 90, "1RA:" , "1RA:>", "1RA---:001!", "1RA:1!"]
def one(r):
    st, sy = r.randint(1, 6), r.choice((2, 2, 3, 3, 4, 5, 6, 8, 10, 10))
    if r.random() < .05: st = r.randint(7, 26)
    def triple():
        if r.random() < .04: return "---"
        return f"{r.randrange(sy)}{r.choice('LR')}{Q[r.randrange(st)] if r.random() < .93 else 'Z'}"
    rows = ["".join(triple() for _ in range(sy if r.random() < .95 else r.randint(1, sy))) for _ in range(st)]
    tape = "".join(str(r.randrange(sy)) if r.random() < .5 else "0" for _ in range(r.randint(0, 24)))
    if r.random() < .8: i = r.randint(0, len(tape)); tape = tape[:i] + ">" + tape[i:]
    clock = r.choice(["", "!", "." * r.randint(1, 12), "." * r.randint(1, 200), "!"])
    return "_".join(rows) + ":" + tape + clock
r = random.Random(int(sys.argv.pop()) if sys.argv[-1].isdigit() and len(sys.argv) > 2 else 2015); lines = KNOWN + [one(r) for _ in range(n)]
def check(sh):
    with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
        f.write("\n".join(lines) + "\n"); f.flush(); t = time.time()
        out = subprocess.run([sh, "--no-clusters", "--no-positions", "--text-file=" + f.name, "dist/TwoRing.ttf"], capture_output=True, text=True).stdout.splitlines()
    bad = [(l, o) for l, o in zip(lines, out) if [g for g in o.strip("[]").split("|") if g != "nil"] != expect(l)]   # nil: nothing to see
    return sh, len(out), bad, time.time() - t
steps = [run(l) for l in lines]; print(f"{len(lines)} machines, {sum(x[4] for x in steps)} steps, {sum(x[3] for x in steps)} halt")
fail = False
with ThreadPoolExecutor() as ex:
    for sh, got, bad, t in ex.map(check, shapers):
        print(f"{sh}: {got} lines, {len(bad)} wrong, {t:.1f} s"); fail |= bool(bad) or got != len(lines)
        for l, o in sorted(bad, key=lambda x: len(x[0]))[:2]: print("   ", l, "\n      steps", run(l)[4], "cells", len(run(l)[0]), "\n      got ", o[:120], "\n      want", "|".join(expect(l))[:120])
sys.exit(fail)

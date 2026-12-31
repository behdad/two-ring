#!/usr/bin/env python3
"""Random machines, and a few chosen ones, shaped by hb-shape: every glyph has to be as sim.py says.

    python test.py [-n 400] [--seed 2015] [hb-shape ...]

Both fonts are tested.  With a ! the AAT one can be too much work for HarfBuzz before 15.2, which then gives up halfway.
That's allowed, if the line shows it: such lines are counted apart.
"""
import argparse
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import aat_glyphs
from glyphs import MOVES, STATES, nothing
from sim import AAT, GSUB, counter, expected_glyphs, run
from universal import add_one_to

DIST = Path(__file__).parent / "dist"
FONTS = {DIST / "TwoRing.ttf": GSUB, DIST / "TwoRingAAT.ttf": AAT}
SHOW_NOTHING = {nothing, *aat_glyphs.empty}
UNFINISHED = {*aat_glyphs.look_typed, *aat_glyphs.look_head, *aat_glyphs.look_halted}

CHOSEN = [
    "1RB1LB_1LA1RZ:>!",
    "1RB1LB_1LA1RZ:0000>0000......",
    "1RB1RZ_1LB0RC_1LC1LA:!",
    "1RB1LB_1LA0LC_1RZ1LD_1RD0RA:00000000000>0000!",
    "1RB2LB1RZ_2LA2RB1LB:0000>0000!",
    "1RA1RA:!",                                     # runs away to the right,
    "1LA1LA:!",                                     # and to the left
    "1LA1LA:0000>0000" + "." * 90,
    "1RA:",
    "1RA:>",
    "1RA---:001!",
    "1RA:1!",                                       # no rule for what it reads
    "1RA:0" + "." * 500,
    *("1RB1LB_1LA1RZ:00>00" + "." * dots for dots in range(4, 40, 5)),              # halts after 6
    "1RA---:0001!", "1RA---:0001" + "." * 20, "1RZ:....", "---1RA:......", "1RB1LB_1LA1RZ:00>00" + "." * 20 + "!",
    "1RB1LB_1LA0LC_1RZ1LD_1RD0RA:!!",
    "1RB1LB_1LA1RZ:..!!",
    *(counter(bits) for bits in range(2, 10)),       # the last takes 2,035 steps
    counter(8, "." * 700 + "!!"),
    add_one_to("01") + "!!",                        # a universal machine at work, for 23,825 steps
]
REACH = 1000                                        # steps that HarfBuzz has work enough for, on any line


def random_line(rng):
    states = rng.randint(1, 6) if rng.random() < .95 else rng.randint(7, 26)
    symbols = rng.choice((2, 2, 3, 3, 4, 5, 6, 8, 10, 10))

    def rule():
        if rng.random() < .04:
            return "---"
        next_state = STATES[rng.randrange(states)] if rng.random() < .93 else "Z"
        return f"{rng.randrange(symbols)}{rng.choice(MOVES)}{next_state}"

    def row():
        length = symbols if rng.random() < .95 else rng.randint(1, symbols)
        return "".join(rule() for _ in range(length))

    rules = "_".join(row() for _ in range(states))
    tape = "".join(str(rng.randrange(symbols)) if rng.random() < .5 else "0" for _ in range(rng.randint(0, 24)))
    if rng.random() < .8:
        start = rng.randint(0, len(tape))
        tape = tape[:start] + ">" + tape[start:]
    clock = rng.choice(["", "!", "!", "!!", "!!", "." * rng.randint(1, 12), "." * rng.randint(1, 200)])
    line = f"{rules}:{tape}{clock}"
    # With !! a machine that never halts uses up HarfBuzz's budget, and nonsense is drawn.
    return line if clock != "!!" or run(line, patience=REACH).halted else line[:-1]


def version(hb_shape):
    output = subprocess.run([hb_shape, "--version"], capture_output=True, text=True, check=True).stdout
    return tuple(map(int, re.search(r"(\d+)\.(\d+)\.\d+", output).groups()))


def shape(hb_shape, font, lines):
    """The glyphs of each line, but for those that show nothing."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt") as file:
        file.write("\n".join(lines) + "\n")
        file.flush()
        output = subprocess.run(
            [hb_shape, "--no-clusters", "--no-positions", f"--text-file={file.name}", font],
            capture_output=True, text=True, check=True,
        ).stdout
    return [[glyph for glyph in line.strip("[]").split("|") if glyph not in SHOW_NOTHING] for line in output.splitlines()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", type=int, default=400, help="how many random machines")
    parser.add_argument("--seed", type=int, default=2015)
    parser.add_argument("hb_shape", nargs="*", default=["hb-shape"], help="one or more builds of hb-shape")
    options = parser.parse_args()

    rng = random.Random(options.seed)
    lines = CHOSEN + [random_line(rng) for _ in range(options.n)]
    print(f"{len(lines)} machines")

    failed = False
    with ThreadPoolExecutor() as pool:
        tests = [(hb_shape, font) for hb_shape in options.hb_shape for font in FONTS]
        for (hb_shape, font), shaped in zip(tests, pool.map(lambda test: shape(*test, lines), tests)):
            limits = FONTS[font]
            expected = [expected_glyphs(line, limits) for line in lines]
            wrong = [each for each in zip(lines, shaped, expected) if each[1] != each[2]]
            may_give_up = limits == AAT and version(hb_shape) < (15, 2)
            given_up = [each for each in wrong if may_give_up and "!" in each[0] and UNFINISHED.intersection(each[1])]
            wrong = [each for each in wrong if each not in given_up]
            steps = sum(run(line, limits).steps for line in lines)
            print(f"{font.name}, {hb_shape}: {len(shaped)} lines, {steps} steps, {len(wrong)} wrong,",
                  f"{len(given_up)} given up on")
            failed |= bool(wrong) or len(shaped) != len(lines)
            for line, got, want in sorted(wrong, key=lambda each: len(each[0]))[:2]:
                print(f"    {line}\n        got  {'|'.join(got)[:120]}\n        want {'|'.join(want)[:120]}")
    return failed


if __name__ == "__main__":
    sys.exit(main())

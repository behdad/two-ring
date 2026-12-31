#!/usr/bin/env python3
"""Chrome's own pixels, tile by tile, have to be as sim.py says: the page's history of each of its machines, in either
font, and small machines with ! or !!, on lines so short that HarfBuzz does the least work for them.

    python test-chrome.py            # needs fontTools and Pillow; CHROME=... for another one

Where Two Ring AAT is installed Chrome runs that one itself, else the page does: it's worth a test each way.
"""
import functools
import http.server
import itertools
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from glyphs import MOVES
from sim import counter, parse, run
from tiles import HALTED_COLOUR, HEAD_COLOUR, PALETTE

HERE = Path(__file__).parent
CHROME = os.environ.get("CHROME", "google-chrome")
PAGE = (HERE / "index.html").read_text()
MACHINES = [(name, line, int(rows)) for name, line, rows in re.findall(r'\["(.*?)", "(.*?)", (\d+)\]', PAGE)]
RGB = [tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) for colour in PALETTE]

FONT_SIZE, TILE = 40, 32                # in pixels: a tile is .8 em
CORNER = (4, 4)                         # in a tile, a place with its own colour
DISC = (16, 5)                          # and one with the head's, if it's there

# The history alone, large, in one column at the top left.
JUST_THE_HISTORY = f"""<style>
    main > * {{ display: none; }}
    main > .history {{ display: block; }}
    .history > :not(#history) {{ display: none; }}
    #history {{ position: absolute; left: 0; top: 0; margin: 0; background: #fff; columns: auto !important; font-size: {FONT_SIZE}px; }}
</style>"""


# A row for each line, with just its tape.
LINES_PAGE = f"""<!DOCTYPE html><meta charset="utf-8"><style>
    @font-face {{ font-family: "Two Ring"; src: url(dist/TwoRing.woff2); }}
    body {{ margin: 0; font: {FONT_SIZE}px/.8 "Two Ring"; }}
    div {{ height: .8em; overflow: hidden; white-space: pre; }}
    span {{ display: inline-block; line-height: .8em; }}
</style>"""
LETTER = .6                             # a letter's width, in ems


def small_machines():
    """All with one state and two symbols, or two and two, and some a little larger; in groups for a page each."""
    def rules(states, symbols):
        return ["".join(rule) for rule in itertools.product("0123"[:symbols], MOVES, "ABCD"[:states])]

    rng = random.Random(2015)
    lines = ["".join(row) + ":>!" for row in itertools.product(rules(1, 2), repeat=2)]
    lines += [f"{a}{b}_{c}{d}:>!" for a, b, c, d in itertools.product(rules(2, 2), repeat=4)]
    for _ in range(2000):
        states, symbols = rng.choice([(1, 3), (2, 2), (2, 3), (3, 3)])
        machine = "_".join("".join(rng.choices(rules(states, symbols), k=symbols)) for _ in range(states))
        tape = "".join(rng.choices("0123"[:symbols], k=rng.randint(0, 40)))
        lines.append(f"{machine}:{tape}>!")
    return [lines[i:i + 400] for i in range(0, len(lines), 400)]


def machines_that_halt():
    """With !!: these stop by themselves, some after hundreds of steps."""
    rng = random.Random(2015)
    lines = [counter(bits) for bits in range(2, 9)]
    while len(lines) < 800:
        states, symbols = rng.choice([(2, 2), (3, 2), (4, 2), (2, 3)])
        rules = ["".join(rng.choices("012"[:symbols]) + rng.choices(MOVES) + rng.choices("ABCD"[:states] + "Z")) for _ in range(states * symbols)]
        machine = "_".join("".join(rules[i:i + symbols]) for i in range(0, len(rules), symbols))
        line = f"{machine}:{'0' * rng.randint(0, 20)}>!!"
        if 5 < run(line, patience=1000).steps < 1000:
            lines.append(line)
    return [lines[i:i + 400] for i in range(0, len(lines), 400)]


SMALL_MACHINES = small_machines() + machines_that_halt()


def lines_page(lines):
    def row(line):
        before = (line.index(":") + 1) * LETTER
        return f'<div><span style="margin-left: -{before}em">{line.replace(">", "&gt;")}</span></div>'
    return LINES_PAGE + "".join(map(row, lines))


class Server(http.server.SimpleHTTPRequestHandler):
    """The folder, with /history.html, the page with just the history, and /lines-3.html, that group of SMALL_MACHINES."""

    def do_GET(self):
        lines = re.fullmatch(r"/lines-(\d+).html", self.path)
        if lines:
            page = lines_page(SMALL_MACHINES[int(lines[1])])
        elif self.path == "/history.html":
            page = PAGE.replace("<main>", JUST_THE_HISTORY + "<main>", 1)
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode())

    def log_message(self, *args):
        pass


def screenshot(url, width, height):
    with tempfile.TemporaryDirectory() as folder:
        picture = f"{folder}/picture.png"
        subprocess.run([
            CHROME, "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
            f"--user-data-dir={folder}/profile", f"--window-size={width},{height}",
            "--virtual-time-budget=8000", f"--screenshot={picture}", url,
        ], capture_output=True, timeout=60)
        return Image.open(picture).convert("RGB")


def near(colour, other):
    return max(abs(a - b) for a, b in zip(colour, other)) < 12


def wrong_rows(picture, lines, cells=None):
    """The lines whose row in the picture is not as it should be, in so many cells, or all."""
    wrong = []
    for row, line in enumerate(lines):
        result = run(line)
        for column, cell in enumerate(sorted(result.tape)[:cells]):
            corner, disc = (picture.getpixel((column * TILE + x, row * TILE + y)) for x, y in (CORNER, DISC))
            symbol_colour = RGB[int(result.tape[cell])]
            head_colour = RGB[HALTED_COLOUR if result.halted else HEAD_COLOUR]
            if not near(corner, symbol_colour) or not near(disc, head_colour if cell == result.position else symbol_colour):
                wrong.append(line)
                break
    return wrong


def check_history(server, number, font):
    _, line, rows = MACHINES[number]
    cells = len(parse(line)[1].replace(">", ""))
    picture = screenshot(f"{server}/history.html#{number}{font}", max(500, cells * TILE + 20), rows * TILE + 20)
    return wrong_rows(picture, [line + "." * row for row in range(rows)], cells)


def check_lines(server, number):
    lines = SMALL_MACHINES[number]
    cells = max(len(run(line).tape) for line in lines)
    return wrong_rows(screenshot(f"{server}/lines-{number}.html", cells * TILE + 20, len(lines) * TILE + 20), lines)


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Server, directory=HERE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    with ThreadPoolExecutor(6) as pool:
        histories = {
            font: pool.map(functools.partial(check_history, address, font=in_address), range(len(MACHINES)))
            for font, in_address in [("GSUB", ""), ("morx", "-aat")]
        }
        groups = pool.map(functools.partial(check_lines, address), range(len(SMALL_MACHINES)))
        failed = not MACHINES
        for font, histories_in_it in histories.items():
            for (name, _, rows), wrong in zip(MACHINES, histories_in_it):
                print(f"{font}, {name}: {rows} rows, {len(wrong)} wrong")
                failed |= bool(wrong)
        wrong = sum(groups, [])
        print(f"Small machines with ! or !!: {sum(map(len, SMALL_MACHINES))}, {len(wrong)} wrong", *sorted(wrong, key=len)[:3])
    return failed or bool(wrong)


if __name__ == "__main__":
    sys.exit(main())

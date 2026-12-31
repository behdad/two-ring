#!/usr/bin/env python3
"""Chrome's own pixels, tile by tile, have to be as sim.py says: the page's history of each of its machines,
and small machines with ! or !!, on lines so short that HarfBuzz does the least work for them.
And the page's buttons have to do something.

    python test-chrome.py            # needs fontTools and Pillow; CHROME=... for another one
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

import life
import snake
import universal
from glyphs import MOVES
from sim import counter, parse, run
from tiles import HALTED_COLOUR, HEAD_COLOUR, PALETTE

HERE = Path(__file__).parent
CHROME = os.environ.get("CHROME", "google-chrome")
PAGE = (HERE / "index.html").read_text()
MACHINES = [
    (name, line + "0" * int(more or 0))
    for name, line, more in re.findall(r'\["([^"]+)", "([^"]+:[^"]+)"(?: \+ "0"\.repeat\((\d+)\))?,', PAGE)
]
UNIVERSAL = universal.add_one_to("01")              # that's one of them, and is run to its end
LIFE = [f"{life.machine()}:{life.with_glider()}" + "." * steps for steps in range(0, 8 * 272 + 1, 68)]
ORANGES = [13, 24, 40, 47, 59]
LONG_GAME = snake.long_game()
SNAKE = [snake.game(ORANGES, moves) for moves in ("ll" + "d" * 9, "rruldlu", "uuuul", "rrrrr", *(LONG_GAME[:count] for count in range(len(LONG_GAME) + 1)))]
RGB = [tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) for colour in PALETTE]

FONT_SIZE, TILE = 40, 32                # in pixels: a tile is .8 em
CORNER = (4, 4)                         # in a tile, a place with its own colour
DISC = (16, 5)                          # and one with the head's, if it's there

# The history alone, large, at the top left; and all of it, not a few rows at a time.
ROWS = 220
MOST_CELLS = 100                        # to look at, of a long tape
JUST_THE_HISTORY = f"""<style>
    main * {{ visibility: hidden; }}
    #history, #history * {{ visibility: visible; }}
    #history .step {{ display: none; }}
    #history {{ position: absolute; left: 0; top: 0; margin: 0; background: #fff; columns: auto !important; font-size: {FONT_SIZE}px !important; }}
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


# What's wrong with the page's buttons, a line for each: one that does nothing, or a history that isn't the one asked for.
PRESS_BUTTONS = """<pre id="found"></pre><script>
const found = [...document.querySelectorAll("button")].filter(button => !button.onclick).map(button => `${button.id || button.textContent} does nothing`);
const press = (button, rows, first) => {
  if (!button) return found.push(`no button for ${rows} rows`);
  button.click();
  const steps = [...document.querySelectorAll("#history .step")].map(step => step.textContent);
  if (steps.length !== rows || steps[0] !== String(first)) found.push(`${button.id || button.textContent} shows ${steps.length} rows from ${steps[0]}`);
};
const counts = [...document.querySelectorAll("#counts button")];
document.getElementById("computation").open = true;
if (counts.length !== 3) found.push(`${counts.length} buttons for the number of rows`);
press(counts[1], 50, 0);
press(document.getElementById("down"), 50, 50);
press(document.getElementById("up"), 50, 0);
press(counts[0], 10, 0);
press(document.getElementById("down"), 10, 10);
press(counts[2], 200, 0);
document.getElementById("found").textContent = ["pressed", ...found].join("\\n");
</script>"""


class Server(http.server.SimpleHTTPRequestHandler):
    """The folder, with /history.html, the page with just the history, /lines-3.html, that group of SMALL_MACHINES, and
    /buttons.html, the page with its buttons pressed."""

    def do_GET(self):
        lines = re.fullmatch(r"/lines-(\d+).html", self.path)
        if lines:
            page = lines_page(SMALL_MACHINES[int(lines[1])])
        elif self.path == "/universal.html":
            page = lines_page([UNIVERSAL + "!!"])
        elif self.path == "/life.html":
            page = lines_page(LIFE)
        elif self.path == "/snake.html":
            page = lines_page(SNAKE)
        elif self.path == "/buttons.html":
            page = PAGE.replace("</body>", PRESS_BUTTONS + "</body>") if "</body>" in PAGE else PAGE + PRESS_BUTTONS
        elif self.path == "/history.html":
            page = PAGE.replace("<main>", JUST_THE_HISTORY + "<main>", 1)
            page, found = re.subn(r"const COUNTS = \[.*?\];", f"const COUNTS = [{ROWS}];", page)
            assert found == 1
            page, found = re.subn('<details id="computation">', '<details id="computation" open>', page)
            assert found == 1
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode())

    def log_message(self, *args):
        pass


def chrome(folder, *arguments):
    return subprocess.run([
        CHROME, "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
        f"--user-data-dir={folder}/profile", "--virtual-time-budget=8000", *arguments,
    ], capture_output=True, timeout=60, text=True).stdout


def screenshot(url, width, height):
    with tempfile.TemporaryDirectory() as folder:
        picture = f"{folder}/picture.png"
        chrome(folder, f"--window-size={width},{height}", f"--screenshot={picture}", url)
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


def check_history(server, number):
    _, line = MACHINES[number]
    cells = min(len(parse(line)[1].replace(">", "")), MOST_CELLS)
    picture = screenshot(f"{server}/history.html#{number}", max(500, cells * TILE + 20), ROWS * TILE + 20)
    return wrong_rows(picture, [line + "." * row for row in range(ROWS)], cells)


def check_lines(server, number):
    lines = SMALL_MACHINES[number]
    cells = max(len(run(line).tape) for line in lines)
    return wrong_rows(screenshot(f"{server}/lines-{number}.html", cells * TILE + 20, len(lines) * TILE + 20), lines)


def check_universal(server):
    """All of its tape but for the 0s to the right, after all of its steps."""
    assert UNIVERSAL in dict(MACHINES).values(), "index.html doesn't have what universal.py writes"
    cells = len(run(UNIVERSAL + "!!").tape) - universal.ROOM
    return wrong_rows(screenshot(f"{server}/universal.html", cells * TILE + 20, TILE + 20), [UNIVERSAL + "!!"], cells)


def check_life(server):
    """A glider, eight generations."""
    assert f'"{LIFE[0]}"' in PAGE, "index.html doesn't have what life.py writes"
    cells = len(life.with_glider()) - 1
    return wrong_rows(screenshot(f"{server}/life.html", cells * TILE + 20, len(LIFE) * TILE + 20), LIFE, cells)


def check_snake(server):
    """Four lost games, and one that fills the board, after each move."""
    assert f'"{snake.machine()}"' in PAGE, "index.html doesn't have what snake.py writes"
    cells = snake.WIDTH * (snake.ROWS + 2)
    return wrong_rows(screenshot(f"{server}/snake.html", cells * TILE + 20, len(SNAKE) * TILE + 20), SNAKE, cells)


def check_buttons(server):
    with tempfile.TemporaryDirectory() as folder:
        page = chrome(folder, "--dump-dom", f"{server}/buttons.html")
    found = re.search(r'<pre id="found">(.*?)</pre>', page, re.DOTALL)
    pressed, *wrong = found[1].splitlines() if found and found[1] else ["", "they weren't pressed"]
    return wrong


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Server, directory=HERE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    with ThreadPoolExecutor(6) as pool:
        histories = pool.map(functools.partial(check_history, address), range(len(MACHINES)))
        groups = pool.map(functools.partial(check_lines, address), range(len(SMALL_MACHINES)))
        universal_wrong = pool.submit(check_universal, address)
        life_wrong = pool.submit(check_life, address)
        snake_wrong = pool.submit(check_snake, address)
        buttons_wrong = pool.submit(check_buttons, address)
        failed = not MACHINES
        for (name, _), wrong in zip(MACHINES, histories):
            print(f"{name}: {ROWS} rows, {len(wrong)} wrong")
            failed |= bool(wrong)
        print(f"The universal machine, to its end: {len(universal_wrong.result())} wrong")
        failed |= bool(universal_wrong.result())
        print(f"The Game of Life: {len(LIFE)} rows, {len(life_wrong.result())} wrong")
        failed |= bool(life_wrong.result())
        print(f"Snake: {len(SNAKE)} rows, {len(snake_wrong.result())} wrong")
        failed |= bool(snake_wrong.result())
        print(f"The page's buttons: {len(buttons_wrong.result())} wrong", *buttons_wrong.result(), sep="\n    ")
        failed |= bool(buttons_wrong.result())
        wrong = sum(groups, [])
        print(f"Small machines with ! or !!: {sum(map(len, SMALL_MACHINES))}, {len(wrong)} wrong", *sorted(wrong, key=len)[:3])
    return failed or bool(wrong)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Chrome's own pixels: the page's history of each of its machines, tile by tile, has to be as sim.py says.

    python test-chrome.py            # needs fontTools and Pillow; CHROME=... for another one
"""
import functools
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from sim import parse, run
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


class Server(http.server.SimpleHTTPRequestHandler):
    """The folder, with a /history.html that's the page with just the history."""

    def do_GET(self):
        if self.path != "/history.html":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGE.replace("<main>", JUST_THE_HISTORY + "<main>", 1).encode())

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


def wrong_tiles(port, number):
    _, line, rows = MACHINES[number]
    cells = len(parse(line)[1].replace(">", ""))
    picture = screenshot(f"http://127.0.0.1:{port}/history.html#{number}", max(500, cells * TILE + 20), rows * TILE + 20)
    wrong = 0
    for row in range(rows):
        result = run(line + "." * row)
        for cell in range(cells):
            corner, disc = (picture.getpixel((cell * TILE + x, row * TILE + y)) for x, y in (CORNER, DISC))
            symbol_colour = RGB[int(result.tape[cell])]
            head_colour = RGB[HALTED_COLOUR if result.halted else HEAD_COLOUR]
            wrong += not (
                near(corner, symbol_colour)
                and near(disc, head_colour if cell == result.position else symbol_colour)
                and min(result.tape) == 0                   # it hasn't grown to the left, moving all of it over
            )
    return f"{rows} rows of {cells}, {wrong} tiles wrong", wrong


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Server, directory=HERE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(functools.partial(wrong_tiles, server.server_port), range(len(MACHINES))))
    for (name, _, _), (report, _) in zip(MACHINES, results):
        print(f"{name}: {report}")
    return not MACHINES or any(wrong for _, wrong in results)


if __name__ == "__main__":
    sys.exit(main())

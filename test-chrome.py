"""Chrome's own pixels against sim.py: the page's history of each preset, tile by tile, and the head's disc."""
import re, subprocess, sys, os, tempfile, http.server, threading, functools
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from sim import run
PAL = {(0xec,0xdc,0xdc): 0, (0x33,)*3: 1, (0x3a,0xa6,0xa0): 2, (0xe0,0xa0,0x30): 3}; HEAD, DONE = (0xc8,0x4e,0x4e), (0x4c,0x9a,0x4c)
here = os.path.dirname(os.path.abspath(__file__)); html = open(here + "/index.html").read()
presets = [(m[0], m[1], int(m[2])) for m in re.findall(r'\["(.*?)", "(.*?)", (\d+)\]', html)]
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=here)); threading.Thread(target=srv.serve_forever, daemon=True).start()
near = lambda a, b: max(abs(x - y) for x, y in zip(a, b)) < 12
def check(i):
    name, text, n = presets[i]; em = 40; tile = 32
    # just the history, bigger, at the top left
    extra = f"<style>body>main>*{{display:none}}body>main>.card:nth-of-type(2){{display:block!important;all:unset}}main{{padding:0!important;margin:0!important;max-width:none!important}}h2,.card p{{display:none}}#history{{position:absolute;left:0;top:0;margin:0!important;background:#fff;z-index:9;columns:auto!important;font-size:{em}px!important}}</style>"
    f = f"{here}/.t{i}.html"; open(f, "w").write(html.replace("<main>", extra + "<main>", 1).replace("p || 1", str(i)))
    cells = len(text.split(":")[1].replace(">", "")); png = tempfile.mktemp(suffix=".png")
    try:
        with tempfile.TemporaryDirectory() as prof:
            subprocess.run([os.environ.get("CHROME", "google-chrome"), "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={prof}", f"--window-size={max(500, cells*tile+20)},{n*tile+20}",
                "--virtual-time-budget=8000", f"--screenshot={png}", f"http://127.0.0.1:{srv.server_port}/.t{i}.html"], capture_output=True, timeout=60)
        im = Image.open(png).convert("RGB"); bad = 0
        for row in range(n):
            got_cells, pos, q, halted, *_ = run(text + "." * row); lo = min(got_cells)
            for c in range(cells):
                x, y = c * tile, row * tile; corner = im.getpixel((x + 4, y + 4)); ring = im.getpixel((x + 16, y + 5))
                want = got_cells.get(c); w_ring = (DONE if halted else HEAD) if c == pos else None
                ok = any(near(corner, k) and v == want for k, v in PAL.items()) and lo == 0 and (near(ring, w_ring) if w_ring else near(ring, corner))
                bad += not ok
        return f"{name}: {n} rows of {cells}, {bad} tiles wrong", bad
    finally:
        os.unlink(f)
        if os.path.exists(png): os.unlink(png)
with ThreadPoolExecutor(3) as ex: res = list(ex.map(check, range(len(presets))))
print(*[r[0] for r in res], sep="\n"); sys.exit(any(r[1] for r in res))

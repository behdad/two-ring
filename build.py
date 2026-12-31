#!/usr/bin/env python3
"""Two Ring: a font that runs the Turing machine you type.   python build.py [PT Mono's .ttf]

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:0000000000>0000!

PT Mono, for the letters; the tape's tiles (tiles.py); and the machine.  There are two fonts, as there are two ways
for a font to say what's to be done with its text: Two Ring has the machine in its GSUB table (machine.py), and
Two Ring AAT in its morx table (aat_machine.py).
"""
from copy import deepcopy
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph
from fontTools.ttLib.tables.DefaultTable import DefaultTable

import aat_glyphs
import aat_machine
import machine
from glyphs import halted_tile, head_tile, marks, nothing, ordinary, tile, typed
from tiles import add_colours, draw_head, draw_tiles

HERE = Path(__file__).parent
PT_MONO = Path("~/google-fonts/ofl/ptmono/PTM55FT.ttf").expanduser()
DIST = HERE / "dist"

LAST_CHARACTER = 0x24F                   # of PT Mono's, keep the Latin ones
NOT_KEPT = ["GSUB", "GPOS", "GDEF", "kern", "DSIG", "hdmx", "VDMX", "LTSH", "fpgm", "prep", "cvt ", "gasp", "meta", "FFTM"]


TILES_START = 0xE000                     # the AAT font's tiles have characters too, from here on


def build(source):
    font, layers = letters_and_tiles(source)
    for glyph in [*marks, *ordinary, nothing]:
        add_empty(font, glyph)
    layout = machine.turing_machine(font.getGlyphOrder())
    font["GSUB"], font["GDEF"] = layout.gsub(), layout.gdef()
    finish(font, layers, "Two Ring")
    return font


def build_aat(source):
    font, layers = letters_and_tiles(source)
    for glyph, look in aat_glyphs.look_typed.items():
        font["glyf"][glyph], font["hmtx"][glyph] = deepcopy(font["glyf"][look]), font["hmtx"][look]
    for looks, is_halted in [(aat_glyphs.look_head, False), (aat_glyphs.look_halted, True)]:
        for glyph, state in looks.items():
            layers[glyph] = draw_head(font, glyph, state, is_halted)
    for glyph in aat_glyphs.empty:
        add_empty(font, glyph)
    for number, glyph in enumerate([*tile.values(), *head_tile.values(), *halted_tile.values()]):
        for characters in font["cmap"].tables:
            if characters.isUnicode():
                characters.cmap[TILES_START + number] = glyph
    font["morx"] = DefaultTable("morx")
    font["morx"].data = aat_machine.turing_machine(font.getReverseGlyphMap(rebuild=True).__getitem__)
    finish(font, layers, "Two Ring AAT")
    return font


def letters_and_tiles(source):
    font = TTFont(source, recalcTimestamp=False)     # the same font each time it's built, for the hash in its address
    keep_latin(font)
    return font, draw_tiles(font)


def finish(font, layers, name):
    add_colours(font, layers)
    set_names(font, name)
    set_line_height(font)


def keep_latin(font):
    for table in NOT_KEPT:
        if table in font:
            del font[table]
    cmap = font.getBestCmap()
    assert all(cmap[ord(character)] == glyph for character, glyph in typed.items())
    options = subset.Options()
    options.layout_features = []
    options.hinting = False
    options.glyph_names = True
    options.name_IDs = ["*"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=[character for character in cmap if character <= LAST_CHARACTER])
    subsetter.subset(font)


def add_empty(font, name):
    font["glyf"][name] = Glyph()
    font["glyf"][name].numberOfContours = 0
    font["hmtx"][name] = (0, 0)


def set_names(font, name):
    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 16):
            record.string = name
        elif record.nameID in (3, 4):
            record.string = f"{name} Regular"
        elif record.nameID == 6:
            record.string = f"{name.replace(' ', '')}-Regular"
        elif record.nameID == 7:                     # PT Mono's trademark
            names.names.remove(record)
    font["post"].formatType = 2.0
    font["post"].extraNames = []
    font["post"].mapping = {}


def set_line_height(font):
    em, hhea, os2 = font["head"].unitsPerEm, font["hhea"], font["OS/2"]
    hhea.ascent = os2.sTypoAscender = os2.usWinAscent = int(.98 * em)
    hhea.descent = os2.sTypoDescender = int(-.26 * em)
    os2.usWinDescent = int(.26 * em)
    hhea.lineGap = os2.sTypoLineGap = 0


def save(font, name):
    """As .ttf, and as .woff2 for the web, without the glyphs' names: those are for hb-shape and people."""
    ttf, woff2 = DIST / f"{name}.ttf", DIST / f"{name}.woff2"
    font.save(ttf)
    font = TTFont(ttf, recalcTimestamp=False)
    font["post"].formatType = 3.0
    with tempfile.TemporaryDirectory() as folder:
        nameless = Path(folder) / ttf.name
        font.save(nameless)
        subprocess.run(["woff2_compress", nameless], check=True, capture_output=True)
        shutil.copyfile(nameless.with_suffix(".woff2"), woff2)
    print(f"{name}: {len(font.getGlyphOrder())} glyphs; {ttf.stat().st_size:,} bytes, {woff2.stat().st_size:,} as woff2")


def link_from_page():
    """The page's links to what's in dist/ have its hash: the host has those kept for long, so a new one needs a new address."""
    page = HERE / "index.html"

    def with_hash(link):
        return f"{link[1]}?v={hashlib.sha256((HERE / link[1]).read_bytes()).hexdigest()[:10]}"

    page.write_text(re.sub(r"(?<![\w/])(dist/[\w.]+\.(?:woff2|ttf|wasm))(\?v=\w+)?", with_hash, page.read_text()))


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else PT_MONO
    DIST.mkdir(exist_ok=True)
    save(build(source), "TwoRing")
    save(build_aat(source), "TwoRingAAT")
    link_from_page()

#!/usr/bin/env python3
"""Two Ring: a font that runs the Turing machine you type.   python build.py [PT Mono's .ttf]

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:0000000000>0000!

PT Mono, for the letters; the tape's tiles (tiles.py); and the machine, in its GSUB table (machine.py).
"""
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

from glyphs import marks, nothing, ordinary, typed
from machine import turing_machine
from tiles import add_colours, draw_tiles

HERE = Path(__file__).parent
PT_MONO = Path("~/google-fonts/ofl/ptmono/PTM55FT.ttf").expanduser()
TTF, WOFF2 = HERE / "dist/TwoRing.ttf", HERE / "dist/TwoRing.woff2"

LAST_CHARACTER = 0x24F                   # of PT Mono's, keep the Latin ones
NOT_KEPT = ["GSUB", "GPOS", "GDEF", "kern", "DSIG", "hdmx", "VDMX", "LTSH", "fpgm", "prep", "cvt ", "gasp", "meta", "FFTM"]


def build(source):
    font = TTFont(source, recalcTimestamp=False)     # the same font each time it's built, for the hash in its address
    keep_latin(font)
    layers = draw_tiles(font)
    for glyph in [*marks, *ordinary, nothing]:
        add_empty(font, glyph)
    machine = turing_machine(font.getGlyphOrder())
    font["GSUB"], font["GDEF"] = machine.gsub(), machine.gdef()
    add_colours(font, layers)
    set_names(font)
    set_line_height(font)
    return font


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


def set_names(font):
    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 16):
            record.string = "Two Ring"
        elif record.nameID in (3, 4):
            record.string = "Two Ring Regular"
        elif record.nameID == 6:
            record.string = "TwoRing-Regular"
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


def save_for_web():
    """The same without the glyphs' names, which are for hb-shape and people, and a good part of it."""
    font = TTFont(TTF, recalcTimestamp=False)
    font["post"].formatType = 3.0
    with tempfile.TemporaryDirectory() as folder:
        nameless = Path(folder) / TTF.name
        font.save(nameless)
        subprocess.run(["woff2_compress", nameless], check=True, capture_output=True)
        shutil.copyfile(nameless.with_suffix(".woff2"), WOFF2)


def link_from_page():
    """The page's links to the font have its hash: the host has fonts kept for long, so a new one needs a new address."""
    page = HERE / "index.html"
    version = hashlib.sha256(WOFF2.read_bytes()).hexdigest()[:10]
    page.write_text(re.sub(r"(dist/TwoRing\.(?:woff2|ttf))(\?v=\w+)?", rf"\1?v={version}", page.read_text()))


if __name__ == "__main__":
    font = build(sys.argv[1] if len(sys.argv) > 1 else PT_MONO)
    TTF.parent.mkdir(exist_ok=True)
    font.save(TTF)
    save_for_web()
    link_from_page()
    print(f"{len(font.getGlyphOrder())} glyphs, {len(font['GSUB'].table.LookupList.Lookup)} lookups;",
          f"{TTF.stat().st_size:,} bytes, {WOFF2.stat().st_size:,} as woff2")

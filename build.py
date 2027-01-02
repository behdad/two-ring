#!/usr/bin/env python3
"""Two Ring: a font that runs the Turing machine you type.   python build.py [PT Mono's .ttf]

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:0000000000>0000!

PT Mono, for the letters; the tape's tiles (tiles.py); and the machine.  Two Ring has it in its GSUB table (machine.py).
Two Ring AAT is a simulator, for so many steps and no more, in the other table there is for that, morx (aat_machine.py).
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
from glyphs import clock_end, marks, nothing, ordinary, stop_sign, typed
from tiles import add_colours, draw_cut_off_sign, draw_dots, draw_head, draw_stop_sign, draw_tiles

HERE = Path(__file__).parent
VERSION = "1.200"
PT_MONO = Path("~/google-fonts/ofl/ptmono/PTM55FT.ttf").expanduser()
DIST = HERE / "dist"

LAST_CHARACTER = 0x24F                   # of PT Mono's, keep the Latin ones
NOT_KEPT = ["GSUB", "GPOS", "GDEF", "kern", "DSIG", "hdmx", "VDMX", "LTSH", "fpgm", "prep", "cvt ", "gasp", "meta", "FFTM"]




def build(source):
    font, layers = letters_and_tiles(source)
    draw_dots(font)
    layers[stop_sign] = draw_stop_sign(font)
    layers |= draw_cut_off_sign(font)
    for glyph in [*marks, *ordinary, nothing]:
        if glyph != clock_end:                       # that one's drawn, and before these: empty ones at the end take less room
            add_empty(font, glyph)
    layout = machine.turing_machine(font.getGlyphOrder())
    font["GSUB"], font["GDEF"] = layout.gsub(), layout.gdef()
    finish(font, layers, "Two Ring", "A universal Turing machine that is a font.")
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
    font["morx"] = DefaultTable("morx")
    font["morx"].data = aat_machine.turing_machine(font.getReverseGlyphMap(rebuild=True).__getitem__)
    finish(font, layers, "Two Ring AAT", "A Turing machine simulator that is a font, for 480 steps.")
    return font


def letters_and_tiles(source):
    font = TTFont(source, recalcTimestamp=False)     # the same font each time it's built, for the hash in its address
    keep_latin(font)
    return font, draw_tiles(font)


def finish(font, layers, name, description):
    add_colours(font, layers)
    set_names(font, name, description)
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


def set_names(font, name, description):
    """It's PT Mono's letters in another font, so the names are its own.  (PT Mono's and ParaType's are reserved.)"""
    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 16):
            record.string = name
        elif record.nameID == 3:
            record.string = f"{VERSION};{name.replace(' ', '')}-Regular"
        elif record.nameID == 4:
            record.string = f"{name} Regular"
        elif record.nameID == 5:
            record.string = f"Version {VERSION}"
        elif record.nameID == 6:
            record.string = f"{name.replace(' ', '')}-Regular"
        elif record.nameID == 7:                     # PT Mono's trademark
            names.names.remove(record)
        elif record.nameID == 0:
            record.string = f"{record.toUnicode()} The Turing machine: Copyright © 2026 Behdad Esfahbod."
        elif record.nameID == 8:
            record.string = "Behdad Esfahbod"
        elif record.nameID == 9:
            record.string = f"Behdad Esfahbod (the Turing machine), {record.toUnicode()} (the letters)"
        elif record.nameID == 10:
            record.string = f"{description} By Behdad Esfahbod. The letters are PT Mono's."
        elif record.nameID == 11:
            record.string = "https://behdad.org/two-ring/"
        elif record.nameID == 12:
            record.string = "https://behdad.org/"
        elif record.nameID == 13:                    # the license, and before it, whose it is
            record.string = f"Copyright (c) 2026, Behdad Esfahbod (https://behdad.org/two-ring/).\r\n{record.toUnicode()}"
    font["head"].fontRevision = float(VERSION)
    font["OS/2"].achVendID = "    "                  # none; it was ParaType's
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
    font.save(DIST / f"{name}.ttf")
    print(f"{name}: {len(font.getGlyphOrder())} glyphs; {(DIST / f'{name}.ttf').stat().st_size:,} bytes")


def save_for_web(name):
    """As .woff2 too, without the glyphs' names: those are for hb-shape and people."""
    font, woff2 = TTFont(DIST / f"{name}.ttf", recalcTimestamp=False), DIST / f"{name}.woff2"
    font["post"].formatType = 3.0
    with tempfile.TemporaryDirectory() as folder:
        nameless = Path(folder) / f"{name}.ttf"
        font.save(nameless)
        subprocess.run(["woff2_compress", nameless], check=True, capture_output=True)
        shutil.copyfile(nameless.with_suffix(".woff2"), woff2)
    print(f"{name}: {woff2.stat().st_size:,} bytes as woff2")


def link_from_page():
    """The page's link to the font has its hash: the host has fonts kept for long, so a new one needs a new address."""
    page = HERE / "index.html"
    version = hashlib.sha256((DIST / "TwoRing.woff2").read_bytes()).hexdigest()[:10]
    page.write_text(re.sub(r"(?<![\w/])(dist/TwoRing\.woff2)(\?v=\w+)?", rf"\1?v={version}", page.read_text()))


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else PT_MONO
    DIST.mkdir(exist_ok=True)
    save(build(source), "TwoRing")
    save_for_web("TwoRing")
    save(build_aat(source), "TwoRingAAT")               # browsers don't take morx from the web, so it's only to install
    link_from_page()

"""The tape's tiles: a square for each symbol, in its colour; the head is a disc on one, with its state's letter."""
from copy import deepcopy
from math import cos, pi, sin

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from glyphs import STATES, SYMBOLS, clock_end, cut_off, dots, halted_tile, head_tile, stop_sign, tile, typed

PALETTE = [
    "#ecdcdc", "#333333", "#3aa6a0", "#e0a030", "#4a78c8", "#8a5cb8", "#e58fb8", "#8a6242", "#8fc6ea", "#c3c04a",  # 0 to 9
    "#c84e4e", "#4c9a4c", "#ffffff",
]
HEAD_COLOUR, HALTED_COLOUR, LETTER_COLOUR = 10, 11, 12

# In ems.
TILE = .8                       # a tile's width and height, with the gap around it
GAP = .03
BOTTOM = -.08                   # below the baseline
STOP = .4                       # the stop sign, a square
CROSS = .09                     # the cut-off sign's corners, along its sides
DOT = .125                      # one of nine in a glyph, a small square
DOTS_FROM = .05                 # from the left and from the baseline: so they're in the middle of the tiles' height
FRAME = .05                     # its line, where there are no colours
DISC_RADIUS = .33
LETTER_SCALE = .72


def draw_tiles(font):
    """Draw them into the font, and return the layers of each, for add_colours()."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    em = font["head"].unitsPerEm
    size, gap, bottom, frame = int(TILE * em), int(GAP * em), int(BOTTOM * em), int(FRAME * em)
    centre_x, centre_y = size // 2, bottom + size // 2
    letter_width = hmtx[typed["0"]][0]                              # (all are, in a monospaced font)
    capital_height = font["OS/2"].sCapHeight or int(.7 * em)
    to_centre = (                                                   # scales a letter or digit and puts it in the middle
        LETTER_SCALE, 0, 0, LETTER_SCALE,
        int(centre_x - letter_width * LETTER_SCALE / 2), int(centre_y - capital_height * LETTER_SCALE / 2),
    )

    def add(name, pen):
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        hmtx[name] = (size, glyf[name].xMin)

    def square(pen, inset, hole=False):
        left, right, low, high = inset, size - inset, bottom + inset, bottom + size - inset
        corners = [(left, low), (left, high), (right, high), (right, low)]
        if hole:
            corners.reverse()
        pen.moveTo(corners[0])
        for corner in corners[1:]:
            pen.lineTo(corner)
        pen.closePath()

    pen = TTGlyphPen(None)
    square(pen, gap)
    add("square", pen)

    pen = TTGlyphPen(None)
    radius = int(DISC_RADIUS * em) * 1.0824                         # of the curves' control points, all off the circle
    pen.qCurveTo(*[(int(centre_x + radius * cos(-i * pi / 4)), int(centre_y + radius * sin(-i * pi / 4))) for i in range(8)], None)
    pen.closePath()
    add("disc", pen)

    layers = {}

    # Where there are no colours, 0 is an empty tile, 1 a full one, and the others have their digit in them.
    glyphs = font.getGlyphSet()
    digits = {symbol: DecomposingRecordingPen(glyphs) for symbol in SYMBOLS}
    for symbol in SYMBOLS:
        glyphs[typed[symbol]].draw(digits[symbol])
    for symbol in SYMBOLS:
        pen = TTGlyphPen(None)
        square(pen, gap)
        if symbol != "1":
            square(pen, gap + frame, hole=True)
        if symbol not in "01":
            digits[symbol].replay(TransformPen(pen, to_centre))
        add(tile[symbol], pen)
        layers[tile[symbol]] = [("square", int(symbol))]

    for state in STATES:
        letter = "letter." + state
        pen = TTGlyphPen({typed[state]: None})
        pen.addComponent(typed[state], to_centre)
        add(letter, pen)
        for symbol in SYMBOLS:
            for name, colour in [(head_tile[state, symbol], HEAD_COLOUR), (halted_tile[state, symbol], HALTED_COLOUR)]:
                pen = TTGlyphPen({letter: None})
                pen.addComponent(letter, (1, 0, 0, 1, 0, 0))
                add(name, pen)
                layers[name] = [("square", int(symbol)), ("disc", colour), (letter, LETTER_COLOUR)]
    return layers


def draw_head(font, name, state, is_halted):
    """The head by itself, next to its tile and not on it.  Its layers, again."""
    glyf, hmtx, letter = font["glyf"], font["hmtx"], "letter." + state
    glyf[name], hmtx[name] = deepcopy(glyf[letter]), hmtx[letter]
    return [("disc", HALTED_COLOUR if is_halted else HEAD_COLOUR), (letter, LETTER_COLOUR)]


def draw_stop_sign(font):
    """A square in the width of a letter, halfway up the tiles.  Its layers."""
    em, width = font["head"].unitsPerEm, font["hmtx"][typed["."]][0]
    size, middle = int(STOP * em), int((BOTTOM + TILE / 2) * em)
    left, bottom = (width - size) // 2, middle - size // 2
    pen = TTGlyphPen(None)
    pen.moveTo((left, bottom))
    for corner in [(left, bottom + size), (left + size, bottom + size), (left + size, bottom)]:
        pen.lineTo(corner)
    pen.closePath()
    font["glyf"][stop_sign] = pen.glyph()
    font["glyf"][stop_sign].recalcBounds(font["glyf"])
    font["hmtx"][stop_sign] = (width, left)
    return [(stop_sign, HALTED_COLOUR)]


def draw_cut_off_sign(font):
    """A cross, as large as the stop sign and in the same place.  The clock's end looks like that too: it's there as the
    machine runs, and never once it's done, so it's seen only if the shaper gives up halfway.  Their layers."""
    em, width = font["head"].unitsPerEm, font["hmtx"][typed["."]][0]
    size, middle = int(STOP * em), int((BOTTOM + TILE / 2) * em)
    half, arm = size // 2, int(CROSS * em)
    pen = TTGlyphPen(None)
    outline = [(-half, half - arm), (-half, half), (arm - half, half), (0, arm), (half - arm, half), (half, half), (half, half - arm), (arm, 0)]
    outline += [(-x, -y) for x, y in outline]
    pen.moveTo((width // 2 + outline[0][0], middle + outline[0][1]))
    for x, y in outline[1:]:
        pen.lineTo((width // 2 + x, middle + y))
    pen.closePath()
    cross = pen.glyph()
    cross.recalcBounds(font["glyf"])
    for name in (cut_off, clock_end):
        font["glyf"][name], font["hmtx"][name] = deepcopy(cross), (width, cross.xMin)
    return {name: [(name, HEAD_COLOUR)] for name in (cut_off, clock_end)}


def draw_dots(font):
    """One to nine dots in the width of a letter, three to a row, from the bottom up: as far apart up as across, and as
    from one letter to the next.  At 20 pixels to the em, on a screen of two to the pixel, they fill whole ones."""
    glyf, hmtx, em = font["glyf"], font["hmtx"], font["head"].unitsPerEm
    width = hmtx[typed["."]][0]
    size, start, apart = int(DOT * em), int(DOTS_FROM * em), width // 3
    for count, name in dots.items():
        pen = TTGlyphPen(None)
        for i in range(count):
            row, column = divmod(i, 3)
            x, y = start + column * apart, start + row * apart
            pen.moveTo((x, y))
            for corner in [(x, y + size), (x + size, y + size), (x + size, y)]:
                pen.lineTo(corner)
            pen.closePath()
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        hmtx[name] = (width, glyf[name].xMin)


def add_colours(font, layers):
    font["COLR"] = buildCOLR(layers, version=0)
    font["CPAL"] = buildCPAL([[(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)), 1) for colour in PALETTE]])

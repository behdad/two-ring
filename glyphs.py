"""The font's glyphs: what's typed, what the machine works with, and what's shown.

As the machine runs, the line of glyphs is

    rules  colon  HEAD  left stack  RIGHT TOP  right stack  clock

The head holds the state, and the symbol of the cell it's on.  The left stack
is the tape to its left, *nearest cell first*; the right stack is the tape to
its right, whose nearest cell is held by the "right top" glyph.  So whatever a
step changes is at the head or at the right top, never in between.

Those in capitals are ordinary glyphs, the others are marks (in GDEF): a lookup
that ignores marks goes from the head to the right top, and on to the clock,
as if they were next to each other.
"""

STATES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SYMBOLS = "0123456789"
BLANK = "0"
LEFT, RIGHT = MOVES = "LR"

# A situation is a state and the symbol read, "A0": each has a rule of its own.
SITUATIONS = [state + symbol for state in STATES for symbol in SYMBOLS]

# Where a rule goes next: a state, and whether that one has rules (it goes on) or none (the machine halts).
GOES_ON, HALTS = "goes-on", "halts"
NEXTS = [(state, after) for after in (GOES_ON, HALTS) for state in STATES]

# On the tape as typed, the > is a cell too, till the head has found it.
START = "start"
TAPE_SYMBOLS = [*SYMBOLS, START]
EMPTY = "empty"                                  # the right stack's top, when there's nothing in it


# ---- Typed: PT Mono's own glyphs, by the character.  (build.py checks the names against the font's cmap.)

DIGIT_NAMES = "zero one two three four five six seven eight nine".split()
typed = {
    **dict(zip(SYMBOLS, DIGIT_NAMES)),
    "-": "hyphen", "_": "underscore", ":": "colon", ">": "greater", ".": "period", "!": "exclam",
    **{state: state for state in STATES},
}


# ---- Marks

# The typed rules, each glyph tagged with the situation its rule is for: the 1, R and B of 1RB.
rule_write = {(at, symbol): f"rule.{at}.write.{symbol}" for at in SITUATIONS for symbol in SYMBOLS}
rule_move = {(at, move): f"rule.{at}.move.{move}" for at in SITUATIONS for move in MOVES}
rule_next = {(at, state): f"rule.{at}.next.{state}" for at in SITUATIONS for state in STATES}
rule_next_halts = {(at, state): f"rule.{at}.next.{state}.halts" for at in SITUATIONS for state in STATES}
rule_none = {at: f"rule.{at}.none" for at in SITUATIONS}                 # each - of ---
rule_underscore = "rule.underscore"

cell = {symbol: f"cell.{symbol}" for symbol in TAPE_SYMBOLS}             # a cell of the tape, in either stack

colon_read = "colon.read"                                                # the colon, once there are rules before it
colon = "colon.set"                                                      # and once the head is set up after it
dot = "dot"                                                              # a dot of the clock, to show; its tick is what counts
dot_over = "dot.over"                                                    # one that the machine had no use for, as it had halted

marks = [
    *rule_write.values(), *rule_move.values(), *rule_next.values(), *rule_next_halts.values(), *rule_none.values(),
    *cell.values(), colon_read, colon, dot, dot_over, rule_underscore,
]


# ---- Ordinary glyphs

lifted = {symbol: f"lifted.{symbol}" for symbol in SYMBOLS}              # a cell on its way, in the rewind

right_top = {symbol: f"right-top.{symbol}" for symbol in [*TAPE_SYMBOLS, EMPTY]}

# The head.  It arrives on a cell in a state, and then reads it.
SEEKING = "seeking"                                                      # looking for the >, before it starts
arriving = {(state, after): f"arriving.{state}.{after}" for state, after in NEXTS}
arriving[SEEKING] = "arriving.seeking"
head = {(state, symbol): f"head.{state}.{symbol}" for state in STATES for symbol in SYMBOLS}
halted = {(state, symbol): f"halted.{state}.{symbol}" for state in STATES for symbol in SYMBOLS}
paused = {(state, symbol): f"paused.{state}.{symbol}" for state in STATES for symbol in SYMBOLS}     # out of dots
seeking = {symbol: f"seeking.{symbol}" for symbol in TAPE_SYMBOLS}

# The head as it fetches its rule, a part at a time, and then has all of it.
fetched_write = {symbol: f"fetched.{symbol}" for symbol in SYMBOLS}
fetched_move = {(symbol, move): f"fetched.{symbol}{move}" for symbol in SYMBOLS for move in MOVES}
fetched = {(symbol, move, *to): f"fetched.{symbol}{move}{to[0]}.{to[1]}" for symbol in SYMBOLS for move in MOVES for to in NEXTS}

colon_base = "colon.base"                                                # the colon in the rewind, when it has to be found
tick = "tick"                                                            # a step to take
bang = "bang"                                                            # the ! of the clock
two_bangs = "bang.two"                                                   # the first ! of !!
clock_end = "clock.end"                                                  # after all of the clock, for the stop sign
room = "room"                                                            # with a !, a new cell the tape may grow by

ordinary = [
    *lifted.values(), *right_top.values(), *arriving.values(), *head.values(), *halted.values(), *paused.values(), *seeking.values(),
    *fetched_write.values(), *fetched_move.values(), *fetched.values(), colon_base, tick, bang, two_bangs, clock_end, room,
]


# ---- Shown, when the machine is done (tiles.py draws them)

tile = {symbol: f"tile.{symbol}" for symbol in SYMBOLS}
head_tile = {(state, symbol): f"head-tile.{state}{symbol}" for state in STATES for symbol in SYMBOLS}
halted_tile = {(state, symbol): f"halted-tile.{state}{symbol}" for state in STATES for symbol in SYMBOLS}
DOTS = 9                                                                 # to a glyph, three by three
dots = {count: f"dots.{count}" for count in range(1, DOTS + 1)}
stop_sign = "stop"                                                       # after the clock, once the machine has halted
cut_off = "cut-off"                                                      # or after !!, if it's over and the machine hasn't; clock_end looks the same
nothing = "nothing"

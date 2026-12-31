"""The glyphs of the AAT font: what the machine of aat_machine.py works with.  What's typed and shown is as in glyphs.py.

As the machine runs, the line of glyphs is

    rules  colon  room  tape, with the head before the cell it's on  room  clock

in the order they're typed.  A cell of the tape is its tile.  These are drawn too, though with a good font and a good
shaper none is ever seen: if the shaper gives up halfway, this is what shows how far it got.
"""
from glyphs import LEFT, MOVES, RIGHT, STATES, SYMBOLS, halted_tile, head_tile, nothing, tile, typed

# The typed rules, tagged.  Of 1RB, the 1 also knows the symbol the rule is for, and the R the state it's for.
rule = {(read, write): f"rule.on-{read}.{typed[write]}" for read in SYMBOLS for write in SYMBOLS}
chosen = {(read, write): f"rule.on-{read}.{typed[write]}.chosen" for read in SYMBOLS for write in SYMBOLS}
rule_move = {(state, move): f"rule.in-{state}.{move}" for state in STATES for move in MOVES}
no_rule = {state: f"rule.in-{state}.hyphen" for state in STATES}         # the first - of ---, as a state's first rule

colon = "colon.set"                                                      # after rules, and before a tape
tick, spent, bang = "tick", "tick.spent", "bang"                         # the clock's dots, and its !
no_clock = "no-clock"                                                    # in their place, when there are none
room = "room"                                                            # a cell the head hasn't been to yet: a 0

head = {state: f"head.{state}" for state in STATES}                      # in a state,
asked = {state: f"head.{state}.asked" for state in STATES}               # that has asked for its rule,
to_left = {state: f"head.{state}.to-left" for state in STATES}           # that has yet to go one to the left,
halted = {state: f"head.{state}.halted" for state in STATES}             # or for which there was no rule

# What each looks like: a typed character, or a head by itself.
look_typed = {
    **{glyph: typed[write] for kind in (rule, chosen) for (_, write), glyph in kind.items()},
    **{glyph: typed[move] for (_, move), glyph in rule_move.items()},
    **{glyph: typed["-"] for glyph in no_rule.values()},
    colon: typed[":"], tick: typed["."], spent: typed["."], bang: typed["!"],
}
look_head = {glyph: state for kind in (head, asked, to_left) for state, glyph in kind.items()}
look_halted = {glyph: state for state, glyph in halted.items()}
empty = [no_clock, room, nothing]

digits = [typed[symbol] for symbol in SYMBOLS]
cells = [*tile.values(), room]

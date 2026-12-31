"""The Turing machine, in GSUB rules.

    1RB1LB_1LA1RZ:00>00...

goes through these, each a pass over the line or a few:

    tag_rules        the 1, R and B of a rule become "the 1 to write when in A, reading 0", and so on
    mark_halts       a rule whose next state has no rules halts
    read_tape        the digits after the colon become cells, and the dots ticks
    set_up_head      after the colon go the head and an empty right stack, and the head reads the first cell
    seek             the head goes right, to the >
    run_machine      a step for each tick
    rewind           the left stack, nearest cell first, goes back in the order of the tape
    show             all of it turns into glyphs to look at

How the line looks meanwhile: glyphs.py.
"""
from glyphs import *
from layout import Layout, Rule

STEPS_LOG2 = 16                 # by dots: at most 2 ** 16 steps
TAPE_LOG2 = 14                  # to seek or rewind over: at most 2 ** 14 cells

# A ! runs the machine for at most 2 ** 9 steps, and lets the tape grow by at most 64 cells.  HarfBuzz allows so many
# operations for each character of the text, and a line with a ! may have few: past that it draws nonsense.
FREE_STEPS_LOG2 = 9
FREE_ROOM = 64

HEADS = set(head.values())
HALTED = set(halted.values())
ARRIVING = {arriving[to] for to in NEXTS}
RIGHT_TOPS = set(right_top.values())
CELLS = set(cell.values())
START_STATE = arriving["A", GOES_ON]


def turing_machine(glyph_order):
    """The whole machine, as a Layout: its gsub() and gdef() are the font's."""
    layout = Layout(glyph_order, marks)
    tag_rules(layout)
    mark_halts(layout)
    read_tape(layout)
    tape = Tape(layout)
    set_up_head(layout, tape)
    seek(layout, tape)
    run_machine(layout, tape)
    rewind(layout)
    show(layout)
    return layout


# ---- Reading what's typed

def tag_rules(layout):
    """Tag each typed rule with the situation it's for: the one after that of the rule before it."""
    tag = {}
    for at in SITUATIONS:
        ends = layout.replace({
            **{typed[symbol]: rule_write[at, symbol] for symbol in SYMBOLS},
            **{typed[state]: rule_next[at, state] for state in STATES},
            typed["-"]: rule_none[at],
        })
        middle = layout.replace({**{typed[move]: rule_move[at, move] for move in MOVES}, typed["-"]: rule_none[at]})
        tag[at] = [(0, ends), (1, middle), (2, ends)]

    # L and R are both moves and states.
    digit = {typed[symbol] for symbol in SYMBOLS}
    move = {typed[move] for move in MOVES}
    other_state = {typed[state] for state in STATES} - move
    dash, underscore = {typed["-"]}, {typed["_"]}
    tagged_for = {at: {rule_next[at, state] for state in STATES} | {rule_none[at]} for at in SITUATIONS}

    def rules_for(triple):
        for at in SITUATIONS:
            state, symbol = at
            # Right after a rule for A0 is the one for A1 ...
            next_symbol = SYMBOLS[SYMBOLS.index(symbol) + 1] if symbol != SYMBOLS[-1] else None
            yield Rule(triple, before=[tagged_for[at]], do=tag[state + next_symbol] if next_symbol else ())
            # ... and after it and an underscore, for B0.
            next_state = STATES[STATES.index(state) + 1] if state != STATES[-1] else None
            yield Rule(triple, before=[tagged_for[at], {rule_underscore}], do=tag[next_state + BLANK] if next_state else ())
        # After nothing, it's the first.
        yield Rule(triple, do=tag["A" + BLANK])

    tag_underscore = layout.replace({typed["_"]: rule_underscore})
    layout.run(layout.class_rules(
        [
            *rules_for([digit, move, other_state]),
            *rules_for([digit, move, move]),
            *rules_for([dash, dash, dash]),
            *(Rule([underscore], before=[tagged_for[at]], do=[(0, tag_underscore)]) for at in SITUATIONS),
        ],
        match_classes=[digit, move, other_state, dash, underscore],
        before_classes=[*tagged_for.values(), {rule_underscore}],
    ))


def mark_halts(layout):
    """Mark the rules that go to a state with no rules of its own: they halt."""
    check = {}
    for state in STATES:
        to_state = {rule_next[at, state] for at in SITUATIONS}
        # The state has rules if it has one for 0.
        its_rules = {rule_write[state + BLANK, symbol] for symbol in SYMBOLS} | {rule_none[state + BLANK]}
        halts = layout.replace({rule_next[at, state]: rule_next_halts[at, state] for at in SITUATIONS})
        check[state] = layout.rules(
            Rule([to_state], before=[its_rules]),            # they're there, before this one or after: leave it
            Rule([to_state], after=[its_rules]),
            Rule([to_state], do=[(0, halts)]),
            see_only=its_rules,
        )
    to_states = {state: {rule_next[at, state] for at in SITUATIONS} for state in STATES}
    layout.run(layout.class_rules(
        [Rule([to_states[state]], do=[(0, check[state])]) for state in STATES],
        match_classes=to_states.values(),
    ))


def read_tape(layout):
    """After rules, a colon; after that, cells; and after those, the clock."""
    read = layout.replace({typed[":"]: colon_read, typed[">"]: cell[START], **{typed[s]: cell[s] for s in SYMBOLS}})
    # A step uses up a tick for each dot, or, with a !, room for each new cell.
    wind = layout.expand({typed["."]: [dot, tick], typed["!"]: [room] * FREE_ROOM + [bang]})
    a_rule = {*rule_next.values(), *rule_next_halts.values(), *rule_none.values()}
    layout.run(layout.rules(
        Rule([{typed[":"]}], do=[(0, read)], before=[a_rule]),
        Rule([{typed[s] for s in SYMBOLS} | {typed[">"]}], do=[(0, read)], before=[{colon_read} | CELLS]),
        Rule([{typed["."], typed["!"]}], do=[(0, wind)], before=[{colon_read, tick} | CELLS]),
    ))
    # Only the first > counts.
    blank_it = layout.replace({cell[START]: cell[BLANK]})
    layout.run(layout.rules(Rule([{cell[START]}], do=[(0, blank_it)], before=[{cell[START]}]), see_only={cell[START]}))


# ---- The tape and the head

def read_as(top):
    """The symbol the head reads when it moves right, onto the right stack's top: blank if there's nothing there."""
    return BLANK if top == EMPTY else top


class Tape:
    """What can be done to the right stack, at its top, and to the head."""

    def __init__(self, layout):
        # Take the cell at the right top off: the one after it is the top.
        self.pull_up = layout.join({
            (right_top[top], cell[symbol]): right_top[symbol] for top in [*TAPE_SYMBOLS, EMPTY] for symbol in TAPE_SYMBOLS
        })
        empty = layout.replace({top: right_top[EMPTY] for top in RIGHT_TOPS})
        self.pop_right = layout.rules(
            Rule([RIGHT_TOPS, CELLS], do=[(0, self.pull_up)]),
            Rule([RIGHT_TOPS], do=[(0, empty)]),
        )
        # Put a cell on it.
        self.push_right = {
            symbol: layout.expand({
                right_top[top]: [right_top[symbol]] + ([cell[top]] if top != EMPTY else []) for top in [*SYMBOLS, EMPTY]
            })
            for symbol in SYMBOLS
        }
        # The head, arriving on a cell, reads the symbol there.
        self.read = {}
        for symbol in TAPE_SYMBOLS:
            reading = {arriving[SEEKING]: seeking[symbol]}
            if symbol != START:
                for state, after in NEXTS:
                    reading[arriving[state, after]] = (head if after == GOES_ON else halted)[state, symbol]
            self.read[symbol] = layout.replace(reading)


def set_up_head(layout, tape):
    """After the colon put the head and the right stack, and have the head read the first cell."""
    seek_first = layout.expand({colon_read: [colon, arriving[SEEKING], right_top[EMPTY]]})
    start_here = layout.expand({colon_read: [colon, START_STATE, right_top[EMPTY]]})
    layout.run(layout.rules(
        Rule([{colon_read}], do=[(0, seek_first)], after=[{cell[START]}]),
        Rule([{colon_read}], do=[(0, start_here)]),
        see_only={cell[START], colon_read},
    ))
    layout.run(tape.pull_up)
    layout.run(layout.rules(
        *(
            Rule([{arriving[SEEKING], START_STATE}, {right_top[top]}], do=[(1, tape.pop_right), (0, tape.read[read_as(top)])])
            for top in [*TAPE_SYMBOLS, EMPTY]
        ),
        skip_marks=True,
    ))


def seek(layout, tape):
    """Move the head right to the >, then onto the cell after it, in state A."""
    pass_over = layout.expand({seeking[symbol]: [arriving[SEEKING], cell[symbol]] for symbol in SYMBOLS})
    start = layout.replace({seeking[START]: START_STATE})
    move = layout.rules(
        *(
            Rule([on, {right_top[top]}], do=[(1, tape.pop_right), (0, then), (0, tape.read[read_as(top)])])
            for on, then in [({seeking[symbol] for symbol in SYMBOLS}, pass_over), ({seeking[START]}, start)]
            for top in [*TAPE_SYMBOLS, EMPTY]
        ),
        skip_marks=True,
    )
    layout.run(layout.loop(move, TAPE_LOG2, while_match=[set(seeking.values())]))


# ---- Running

def run_machine(layout, tape):
    """Take a step for each tick; and then, with a !, till the machine halts, or it has had its share.

    The line must not get longer as it runs: HarfBuzz gives up on a rule once the lookups in it have added some 64
    glyphs, and the outermost of a loop adds up all its steps.  So a step by a tick deletes the tick, and one by a !
    deletes a room if the tape has grown.
    """
    fetch = fetch_rule(layout)
    use_up = layout.expand({tick: [], room: []})
    carry_out = carry_out_rule(layout, tape, use_up)

    step = layout.rules(
        Rule([HEADS, RIGHT_TOPS, {tick}], do=[(2, use_up), (0, fetch), (0, carry_out)]),
        skip_marks=True,
    )
    layout.run(layout.loop(step, STEPS_LOG2, while_match=[HEADS, RIGHT_TOPS, {tick}]))

    free_step = layout.rules(Rule([HEADS], do=[(0, fetch), (0, carry_out)]), skip_marks=True)
    half = layout.loop(free_step, FREE_STEPS_LOG2 - 1, while_match=[HEADS, RIGHT_TOPS, {room, bang}])
    # The last doubling takes in the right top too.  After a rule HarfBuzz goes on from the end of what it matched,
    # and if the line has got shorter that could be the head again, to run it all once more.
    layout.run(layout.rules(Rule([HEADS, RIGHT_TOPS], do=[(0, half), (0, half)], after=[{room, bang}]), skip_marks=True))


def fetch_rule(layout):
    """The head turns into its rule: what to write, which way to move, and what's next.

    The rule is somewhere before it, among all the others.  There's a lookup for each situation, that sees the
    glyphs of that rule only, so to it they're right before the head.  But for that the lookups are the same, and
    share a subtable.
    """
    fetch_write = {w: layout.replace({on: fetched_write[w] for on in HEADS}) for w in SYMBOLS}
    fetch_move = {m: layout.replace({fetched_write[w]: fetched_move[w, m] for w in SYMBOLS}) for m in MOVES}
    fetch_next = {
        to: layout.replace({fetched_move[w, m]: fetched[(w, m, *to)] for w in SYMBOLS for m in MOVES}) for to in NEXTS
    }

    writes = {w: {rule_write[at, w] for at in SITUATIONS} for w in SYMBOLS}
    moves = {m: {rule_move[at, m] for at in SITUATIONS} for m in MOVES}
    nexts = {
        (state, after): {(rule_next if after == GOES_ON else rule_next_halts)[at, state] for at in SITUATIONS}
        for state, after in NEXTS
    }
    any_rule = layout.class_subtable(
        [
            Rule([HEADS], before=[writes[w], moves[m], nexts[to]], do=[(0, fetch_write[w]), (0, fetch_move[m]), (0, fetch_next[to])])
            for to in NEXTS for m in MOVES for w in SYMBOLS
        ],
        match_classes=[HEADS],
        before_classes=[*writes.values(), *moves.values(), *nexts.values()],
    )
    fetch = {}
    for at in SITUATIONS:
        this_rule = {
            *(rule_write[at, w] for w in SYMBOLS), *(rule_move[at, m] for m in MOVES),
            *(rule_next[at, state] for state in STATES), *(rule_next_halts[at, state] for state in STATES),
        }
        fetch[at] = layout.rules(any_rule, see_only=this_rule)

    # Still a head after that: there's no such rule, and the machine halts.
    no_rule = layout.replace({head[on]: halted[on] for on in head})
    return layout.class_rules(
        [Rule([{head[at[0], at[1]]}], do=[(0, fetch[at]), (0, no_rule)]) for at in SITUATIONS],
        match_classes=[{head[at[0], at[1]]} for at in SITUATIONS],
    )


def carry_out_rule(layout, tape, use_up):
    """Write and move: a push onto the stack on one side, and a pop off the other."""
    # Right: the symbol written goes on the left stack, right after the head.
    write_and_leave = layout.expand({fetched[(w, RIGHT, *to)]: [arriving[to], cell[w]] for w in SYMBOLS for to in NEXTS})
    # Left: the head takes the left stack's first cell, and reads it.
    leave = layout.replace({fetched[(w, LEFT, *to)]: arriving[to] for w in SYMBOLS for to in NEXTS})
    pop_left = layout.join({
        (arriving[state, after], cell[symbol]): (head if after == GOES_ON else halted)[state, symbol]
        for state, after in NEXTS for symbol in SYMBOLS
    })
    # No cell there: a new one, blank.  With a ! that takes a room, and if there's none left the head stays as it is,
    # not reading, which ends the run.
    new_cell = layout.rules(
        Rule([ARRIVING, RIGHT_TOPS, {room}], do=[(2, use_up), (0, tape.read[BLANK])]),
        Rule([ARRIVING, RIGHT_TOPS], after=[{bang}]),
        Rule([ARRIVING], do=[(0, tape.read[BLANK])]),
        skip_marks=True,
    )

    def going(move, symbols=SYMBOLS):
        return {fetched[(w, move, *to)] for w in symbols for to in NEXTS}

    # In each, what's at the right top comes first: at the head glyphs come and go, and would move it.
    return layout.rules(
        *(
            Rule([going(RIGHT), {right_top[top]}],
                 do=[(1, tape.pop_right), (0, write_and_leave), (0, new_cell if top == EMPTY else tape.read[top])])
            for top in [*SYMBOLS, EMPTY]
        ),
        *(
            Rule([going(LEFT, [w]), RIGHT_TOPS], do=[(1, tape.push_right[w]), (0, leave), (0, pop_left), (0, new_cell)])
            for w in SYMBOLS
        ),
        skip_marks=True,
    )


# ---- Showing

def rewind(layout):
    """Put the left stack back in the order of the tape, between the colon and the head.

    One at a time, the first cell after the head goes to right after the colon.  To see which it is from the colon,
    past all the cells there already, it's lifted first: made an ordinary glyph, where they are marks.
    """
    any_head = HEADS | HALTED | ARRIVING
    lift = layout.replace({cell[symbol]: lifted[symbol] for symbol in SYMBOLS})
    lift_next = layout.rules(Rule([any_head, {cell[symbol] for symbol in SYMBOLS}], do=[(1, lift)]))
    take = layout.join({(on, lifted[symbol]): on for on in any_head for symbol in SYMBOLS})
    put = {symbol: layout.expand({colon_base: [colon_base, cell[symbol]]}) for symbol in SYMBOLS}

    layout.run(layout.replace({colon: colon_base}))
    layout.run(lift_next)
    move = layout.rules(
        *(
            # (Once it's put after the colon, the head is in the third place.)
            Rule([{colon_base}, any_head, {lifted[symbol]}], do=[(1, take), (0, put[symbol]), (2, lift_next)])
            for symbol in SYMBOLS
        ),
        skip_marks=True,
    )
    layout.run(layout.loop(move, TAPE_LOG2, while_match=[{colon_base}, any_head, set(lifted.values())]))


def show(layout):
    """Everything as it was typed, but the tape, in tiles."""
    layout.run(layout.replace({
        **{glyph: typed[symbol] for (_, symbol), glyph in rule_write.items()},
        **{glyph: typed[move] for (_, move), glyph in rule_move.items()},
        **{glyph: typed[state] for (_, state), glyph in [*rule_next.items(), *rule_next_halts.items()]},
        **{glyph: typed["-"] for glyph in rule_none.values()},
        rule_underscore: typed["_"],
        colon_read: typed[":"], colon: typed[":"], colon_base: typed[":"],
        dot: typed["."], bang: typed["!"], tick: nothing, room: nothing,
        **{cell[symbol]: tile[symbol] for symbol in SYMBOLS}, cell[START]: nothing,
        **{right_top[symbol]: tile[symbol] for symbol in SYMBOLS}, right_top[START]: nothing, right_top[EMPTY]: nothing,
        **{head[on]: head_tile[on] for on in head},
        **{halted[on]: halted_tile[on] for on in halted},
        **{arriving[state, after]: (head_tile if after == GOES_ON else halted_tile)[state, BLANK] for state, after in NEXTS},
    }))

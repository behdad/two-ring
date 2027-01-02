"""The Turing machine, in GSUB rules.

    1RB1LB_1LA1RZ:00>00...

goes through these, each a pass over the line or a few:

    tag_rules        the 1, R and B of a rule become "the 1 to write when in A, reading 0", and so on
    mark_halts       a rule whose next state has no rules halts
    read_tape        the digits after the colon become cells, and the dots ticks
    set_up_head      after the colon go the head and an empty right stack, and the head reads the first cell
    seek             the head goes right, to the >
    run_machine      a step for each tick
    put_stop_sign    after the clock, if the machine has halted
    rewind           the left stack, nearest cell first, goes back in the order of the tape
    pack_dots        the dots go nine to a glyph
    show             all of it turns into glyphs to look at

How the line looks meanwhile: glyphs.py.
"""
from glyphs import *
from layout import Layout, Rule

# The loops have no end but the machine's, or the tape's.  These are how much each does before it runs itself again.
STEPS_LOG2 = 16                 # 2 ** 16 steps
TAPE_LOG2 = 14                  # to seek or rewind over 2 ** 14 cells
BATCH_LOG2 = 4                  # by dots, 2 ** 4 steps at a time

# A ! runs the machine for at most 2 ** 9 steps, and lets the tape grow by at most 48 cells.  HarfBuzz allows so many
# operations for each character of the text, and a line with a ! may have few: past that it draws nonsense.  This is as
# far as the shortest lines can go in Chrome, with some to spare.
FREE_STEPS_LOG2 = 9
FREE_ROOM = 48

# With !! there's no such limit.  But HarfBuzz gives up on a rule that has made the line some 64 glyphs longer, and so
# on the loop.  Then it's set off again, so many times.
RESTARTS = 64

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
    put_stop_sign(layout)
    rewind(layout)
    pack_dots(layout)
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
    # A step uses up a tick for each dot, or, with a !, room for each new cell.  With !! it uses up nothing.
    wind = layout.expand({typed["."]: [dot, tick], typed["!"]: [room] * FREE_ROOM + [bang, clock_end]})
    wind_last = layout.expand({typed["."]: [dot, tick, clock_end], typed["!"]: [typed["!"], clock_end]})
    no_limits = layout.replace({typed["!"]: two_bangs})
    a_rule = {*rule_next.values(), *rule_next_halts.values(), *rule_none.values()}
    layout.run(layout.rules(
        Rule([{typed[":"]}], do=[(0, read)], before=[a_rule]),
        Rule([{typed[s] for s in SYMBOLS} | {typed[">"]}], do=[(0, read)], before=[{colon_read} | CELLS]),
        Rule([{typed["!"]}], do=[(0, no_limits)], before=[{colon_read, tick} | CELLS], after=[{typed["!"]}]),
        Rule([{typed["!"]}], do=[(0, wind_last)], before=[{two_bangs}]),
        Rule([{typed["."]}], do=[(0, wind)], before=[{colon_read, tick} | CELLS], after=[{typed["."], typed["!"]}]),
        Rule([{typed["."]}], do=[(0, wind_last)], before=[{colon_read, tick} | CELLS]),
        Rule([{typed["!"]}], do=[(0, wind)], before=[{colon_read, tick} | CELLS]),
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
    on_a_symbol, on_the_start = {seeking[symbol] for symbol in SYMBOLS}, {seeking[START]}
    tops = {top: {right_top[top]} for top in [*TAPE_SYMBOLS, EMPTY]}
    move = layout.class_rules(
        [
            # (When it leaves a cell behind, that's in the second place, and the right top in the third.)
            Rule([on, tops[top]], do=[(0, then), (0, tape.read[read_as(top)]), (place, tape.pop_right)])
            for on, then, place in [(on_a_symbol, pass_over, 2), (on_the_start, start, 1)]
            for top in tops
        ],
        match_classes=[on_a_symbol, on_the_start, *tops.values()],
        skip_marks=True,
    )
    layout.run(layout.forever(move, TAPE_LOG2, at=set(seeking.values())))


# ---- Running

def run_machine(layout, tape):
    """Take a step for each tick; and then, with a !, till the machine halts, or it has had its share; or, with !!,
    till the machine halts.

    By a tick or a ! the line must not get longer as it runs: HarfBuzz gives up on a rule once the lookups in it have added some 64
    glyphs, and the outermost of a loop adds up all its steps.  So a step by a tick deletes the tick, and one by a !
    deletes a room if the tape has grown.

    And HarfBuzz has only so much work done for a text.  Nearly all of what it counts is to move along the line: from
    the head to where a rule has something changed, on to the end of what the rule matched, and back.  So a rule that
    matches more than the head changes the head first and the far end last, and what else there is to do at the head is
    for another.  And as the ticks are past all of the tape, they're taken 16 at a time, for as many steps; the last few
    one by one.
    """
    fetch = fetch_rule(layout)
    use_up = layout.expand({tick: [], room: []})
    change_right, change_left = carry_out_rule(layout, tape, use_up)
    step = layout.rules(Rule([HEADS], do=[(0, fetch), (0, change_right), (0, change_left)]))

    # Of the dots, those that the machine has no use for as it has halted are not to be seen.  Their ticks may be used up
    # already, with the others of the 16.  So where a step or more of those is left out, as many dots are taken back.
    leave_over = layout.replace({dot: dot_over})

    def take_back(dots):
        return layout.rules(
            Rule([HALTED, RIGHT_TOPS, *[{dot}] * dots], do=[(place, leave_over) for place in range(2, 2 + dots)]),
            see_only={dot},
        )

    # (Halted right after the fetch, it had no rule, so this wasn't a step.)
    step_by_dot = layout.rules(Rule([HEADS], do=[(0, fetch), (0, take_back(1)), (0, change_right), (0, change_left)]))

    # Without enough ticks left the head pauses: it turns into another glyph, so that the loop is over.
    pause = layout.replace({head[on]: paused[on] for on in head})
    resume = layout.replace({paused[on]: head[on] for on in head})
    for ticks_log2, loop, times_log2 in [
        (BATCH_LOG2, layout.forever, STEPS_LOG2 - BATCH_LOG2),
        (0, layout.loop, BATCH_LOG2),
    ]:
        ticks = 2 ** ticks_log2
        # (The last one first: once a lookup has deleted a glyph, HarfBuzz takes the place after it to be gone.)
        use_up_all = [(place, use_up) for place in reversed(range(2, 2 + ticks))]
        take_ticks = layout.rules(
            Rule([HEADS, RIGHT_TOPS, *[{tick}] * ticks], do=use_up_all),
            Rule([HEADS], do=[(0, pause)]),
            skip_marks=True,
        )
        steps = layout.loop(step_by_dot, ticks_log2, at=HEADS, after_half=take_back)
        steps_by_ticks = layout.rules(Rule([HEADS], do=[(0, take_ticks), (0, steps)]))
        layout.run(loop(steps_by_ticks, times_log2, at=HEADS))
        layout.run(resume)
    layout.run(layout.rules(Rule([{dot}], do=[(0, leave_over)], after=[{tick}])))       # and those with their ticks

    half = layout.loop(step, FREE_STEPS_LOG2 - 1, at=HEADS)
    # The last doubling takes in the right top too.  After a rule HarfBuzz goes on from the end of what it matched,
    # and if the line has got shorter that could be the head again, to run it all once more.
    layout.run(layout.rules(Rule([HEADS, RIGHT_TOPS], do=[(0, half), (0, half)], after=[{room, bang}]), skip_marks=True))

    till_it_halts = layout.forever(half, STEPS_LOG2 - (FREE_STEPS_LOG2 - 1), at=HEADS)
    for _ in range(RESTARTS):
        layout.run(layout.rules(Rule([HEADS, RIGHT_TOPS], do=[(0, till_it_halts)], after=[{two_bangs}]), skip_marks=True))


def fetch_rule(layout):
    """The head turns into its rule: what to write, which way to move, and what's next.

    The rule is somewhere before it, among all the others.  There are two lookups for each situation, that see
    the glyphs of that rule only, so to them they're right before the head: one for what's next, and one for the rest.  But
    for what they see they're the same for all situations, and share their subtables.
    """
    # That's 52 rules to try at most, and then 20, where in one lookup it would be 1,040.  For each that it tries HarfBuzz looks
    # back past all the typed rules in between, which takes time.  In three it would be fewer yet, but a rule that matches uses up
    # some of HarfBuzz's budget, by how far back it is, and one that doesn't match doesn't.
    nexts = {
        (state, after): {(rule_next if after == GOES_ON else rule_next_halts)[at, state] for at in SITUATIONS}
        for state, after in NEXTS
    }
    moves = {m: {rule_move[at, m] for at in SITUATIONS} for m in MOVES}
    writes = {w: {rule_write[at, w] for at in SITUATIONS} for w in SYMBOLS}
    any_next, with_next = frozenset().union(*nexts.values()), set(fetched_next.values())
    fetch_next = {to: layout.replace({on: fetched_next[to] for on in HEADS}) for to in NEXTS}
    fetch_rest = {(w, m): layout.replace({fetched_next[to]: fetched[(w, m, *to)] for to in NEXTS}) for w in SYMBOLS for m in MOVES}
    parts = [
        layout.class_subtable(
            [Rule([HEADS], before=[nexts[to]], do=[(0, fetch_next[to])]) for to in NEXTS],
            match_classes=[HEADS], before_classes=nexts.values(),
        ),
        layout.class_subtable(
            [Rule([with_next], before=[writes[w], moves[m], any_next], do=[(0, fetch_rest[w, m])]) for m in MOVES for w in SYMBOLS],
            match_classes=[with_next], before_classes=[*writes.values(), *moves.values(), any_next],
        ),
    ]
    fetch = {}
    for at in SITUATIONS:
        this_rule = {
            *(rule_write[at, w] for w in SYMBOLS), *(rule_move[at, m] for m in MOVES),
            *(rule_next[at, state] for state in STATES), *(rule_next_halts[at, state] for state in STATES),
        }
        fetch[at] = [(0, layout.rules(part, see_only=this_rule)) for part in parts]

    # Still a head after that: there's no such rule, and the machine halts.
    no_rule = layout.replace({head[on]: halted[on] for on in head})
    return layout.class_rules(
        [Rule([{head[at[0], at[1]]}], do=[*fetch[at], (0, no_rule)]) for at in SITUATIONS],
        match_classes=[{head[at[0], at[1]]} for at in SITUATIONS],
    )


def carry_out_rule(layout, tape, use_up):
    """Write and move: a push onto the stack on one side, and a pop off the other.

    Two lookups, to run one after the other: all of a move right, and what a move left does to the right stack; and
    then the rest of a move left.
    """
    tops = {symbol: {right_top[symbol]} for symbol in SYMBOLS}
    nothing_there = {right_top[EMPTY]}

    # Past the end of the tape there's a new cell, blank.  With a single ! that takes a room, and if there's none left the head
    # stays as it is, not reading, which ends the run.
    new_cell = layout.rules(
        Rule([ARRIVING, RIGHT_TOPS, {room}], do=[(0, tape.read[BLANK]), (2, use_up)]),
        Rule([ARRIVING], after=[RIGHT_TOPS, {bang}]),
        Rule([ARRIVING], do=[(0, tape.read[BLANK])]),
        skip_marks=True,
    )

    # Right: the symbol written goes on the left stack, right after the head, and the right stack's top is read.  (That
    # is then in the third place.)
    going_right = {fetched[(w, RIGHT, *to)] for w in SYMBOLS for to in NEXTS}
    write_and_leave = layout.expand({fetched[(w, RIGHT, *to)]: [arriving[to], cell[w]] for w in SYMBOLS for to in NEXTS})
    move_right = [
        Rule([going_right, tops[top]], do=[(0, write_and_leave), (0, tape.read[top]), (2, tape.pop_right)]) for top in SYMBOLS
    ]
    move_right_past_the_end = Rule([going_right], do=[(0, write_and_leave), (0, new_cell)], after=[nothing_there])

    # Left: the symbol written goes on the right stack, and the head takes the left stack's first cell, and reads it.
    going_left = {w: {fetched[(w, LEFT, *to)] for to in NEXTS} for w in SYMBOLS}
    write_left = [
        Rule([going_left[w], top], do=[(1, tape.push_right[w])]) for w in SYMBOLS for top in [*tops.values(), nothing_there]
    ]
    leave = layout.replace({fetched[(w, LEFT, *to)]: arriving[to] for w in SYMBOLS for to in NEXTS})
    pop_left = layout.join({
        (arriving[state, after], cell[symbol]): (head if after == GOES_ON else halted)[state, symbol]
        for state, after in NEXTS for symbol in SYMBOLS
    })
    move_left = Rule([set().union(*going_left.values())], do=[(0, leave), (0, pop_left), (0, new_cell)])

    change_right = layout.class_rules(
        [*move_right, *write_left],
        match_classes=[going_right, *going_left.values(), *tops.values(), nothing_there],
        otherwise=move_right_past_the_end,
        skip_marks=True,
    )
    change_left = layout.rules(move_left)
    return change_right, change_left


# ---- Showing

def put_stop_sign(layout):
    """If the machine has halted, there's a sign of it after the clock.  If it hasn't, and there's a !!, there's one of that:
    it was cut off, as HarfBuzz has given up on the loop each time."""
    layout.run(layout.expand({tick: [], room: []}))         # those that are left, to have the clock's end next to the tape
    stopped = HALTED | {arriving[state, HALTS] for state in STATES}
    stop = layout.replace({clock_end: stop_sign})
    layout.run(layout.rules(
        *(
            Rule([stopped, RIGHT_TOPS, *bangs, {clock_end}], do=[(2 + len(bangs), stop)])
            for bangs in ([], [{bang}], [{two_bangs}, {typed["!"]}])
        ),
        Rule([{clock_end}], before=[{two_bangs}, {typed["!"]}], do=[(0, layout.replace({clock_end: cut_off}))]),
        skip_marks=True,
    ))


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
    done = layout.replace({colon_base: colon})
    move = layout.class_rules(
        [
            # (Once it's put after the colon, the head is in the third place.)
            Rule([{colon_base}, any_head, {lifted[symbol]}], do=[(0, put[symbol]), (2, take), (2, lift_next)])
            for symbol in SYMBOLS
        ],
        match_classes=[{colon_base}, any_head, *({lifted[symbol]} for symbol in SYMBOLS)],
        otherwise=Rule([{colon_base}], do=[(0, done)]),
        skip_marks=True,
    )
    layout.run(layout.forever(move, TAPE_LOG2, at={colon_base}))


def pack_dots(layout):
    """Nine dots to a glyph, and one for those that are left."""
    layout.run(layout.join({(dot,) * count: dots[count] for count in dots}))


def show(layout):
    """Everything as it was typed, but the tape, in tiles."""
    layout.run(layout.replace({
        **{glyph: typed[symbol] for (_, symbol), glyph in rule_write.items()},
        **{glyph: typed[move] for (_, move), glyph in rule_move.items()},
        **{glyph: typed[state] for (_, state), glyph in [*rule_next.items(), *rule_next_halts.items()]},
        **{glyph: typed["-"] for glyph in rule_none.values()},
        rule_underscore: typed["_"],
        colon_read: typed[":"], colon: typed[":"], colon_base: typed[":"],
        dot_over: nothing, bang: typed["!"], two_bangs: typed["!"], tick: nothing, room: nothing, clock_end: nothing,
        **{cell[symbol]: tile[symbol] for symbol in SYMBOLS}, cell[START]: nothing,
        **{right_top[symbol]: tile[symbol] for symbol in SYMBOLS}, right_top[START]: nothing, right_top[EMPTY]: nothing,
        **{head[on]: head_tile[on] for on in head},
        **{halted[on]: halted_tile[on] for on in halted},
        **{arriving[state, after]: (head_tile if after == GOES_ON else halted_tile)[state, BLANK] for state, after in NEXTS},
    }))

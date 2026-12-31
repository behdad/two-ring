"""The Turing machine, in morx: Apple's state machines, in place of OpenType's lookups.

One of these goes over the line once, and knows only the state it's in.  So a step of the Turing machine takes two:

    ask     goes backwards, from the clock.  It takes a tick, reads the cell the head is on and the head's state, and
            goes on to the rules with those two in mind, to choose the rule that's for them.
    answer  goes forwards, from the rules.  It picks up the chosen rule, and goes on to the head with that in mind, to
            write, and to move.

A move to the right is done there and then.  One to the left goes against its way, so the next to ask does it first.

Each subtable runs once, and HarfBuzz takes 1,024 of them: these two are in the font 480 times.

HarfBuzz also counts the glyphs that a machine passes with something in mind, and gives up when they're too many.
Passing them in the START state is free, if it's to do nothing.  So that's where each goes back to when it's done, and
where it is on the empty tape to the right.  To the left, between the rules and the head, there's never much of that.
"""
from aat_glyphs import *
from morx import END, OTHER, START, Contextual, Insertion, morx

STEPS = 480
STEPS_PER_REFILL = 10
MOST_INSERTED = 31                                         # that's morx's limit, for each action

SPACE = "space"


def to(glyph, glyphs):
    """Replace any of these with this one."""
    return dict.fromkeys(glyphs, glyph)


def turing_machine(glyph_id):
    some_steps = [refill(), *[ask(), answer()] * STEPS_PER_REFILL]
    return morx([
        find_line(), add_head(), set_up(), add_room(),
        *some_steps * (STEPS // STEPS_PER_REFILL),
        last_look(), show(),
    ], glyph_id)


# ---- Setting up

def find_line():
    """Read the line, and count its rules to tag them; and if all of it is as it should be, set the colon.

    In other text the colon stays as it is, and the machine doesn't run.  Some of it may be tagged; it's not to be seen.
    """
    machine = Contextual({
        "digit": digits, "move": [typed[move] for move in MOVES], SPACE: [SPACE],
        "state": [typed[state] for state in STATES if state not in MOVES],
        **{character: [typed[character]] for character in "-_:>.!"},
    })

    def only(state, *expected):
        """Anything else in this state, and it's no such line; but the next word may be one."""
        for class_ in ["digit", "move", "state", SPACE, *"-_:>.!", OTHER]:
            if class_ not in expected:
                machine.on(state, class_, START if class_ == SPACE else "no")

    def rule_at(row, column):
        return START if (row, column) == (0, 0) else (row, column)

    for row, state in enumerate(STATES):
        for column, symbol in enumerate([*SYMBOLS, None]):
            here, then = rule_at(row, column), rule_at(row, column + 1)
            expected = [":"]
            machine.on(here, ":", "tape", mark=True)
            if row + 1 < len(STATES):
                machine.on(here, "_", rule_at(row + 1, 0))
                expected.append("_")
            if symbol:
                machine.on(here, "digit", (here, "1"), current={typed[write]: rule[symbol, write] for write in SYMBOLS})
                machine.on((here, "1"), "move", (here, "1R"), current={typed[move]: rule_move[state, move] for move in MOVES})
                machine.on((here, "1R"), "move", then)
                machine.on((here, "1R"), "state", then)
                machine.on(here, "-", (here, "-"), current={typed["-"]: no_rule[state]} if column == 0 else None)
                machine.on((here, "-"), "-", (here, "--"))
                machine.on((here, "--"), "-", then)
                only((here, "1"), "move")
                only((here, "1R"), "move", "state")
                only((here, "-"), "-")
                only((here, "--"), "-")
                expected += ["digit", "-"]
            only(here, *expected)

    machine.on("tape", ">", "tape after >")
    for state, expected in [("tape", ["digit", ".", "!"]), ("tape after >", ["digit", ".", "!"]), ("clock", [".", "!"])]:
        for class_ in expected:
            machine.on(state, class_, "clock" if class_ in ".!" else state)
        for class_ in (END, SPACE):
            machine.on(state, class_, "done", marked={typed[":"]: colon})
        only(state, *expected, SPACE, *([">"] if state == "tape" else []))
    machine.on("no", SPACE, START)
    machine.on("done", OTHER)
    return machine


def add_head():
    """Without a > the head starts on the first cell; and a tape has at least the cell it's on."""
    blank, start = typed[SYMBOLS[0]], typed[">"]
    machine = Insertion({colon: [colon], "cell": digits, ">": [start], "clock": [typed["."], typed["!"]], SPACE: [SPACE]})
    machine.on(START, colon, "empty", mark=True)
    machine.on("empty", "cell", "no head yet")
    for state in ("empty", "no head yet"):
        machine.on(state, ">", "at the head")
    machine.on("at the head", "cell", START)
    for end in (END, "clock", SPACE):
        machine.on("empty", end, START, after_marked=[start, blank])
        machine.on("no head yet", end, START, after_marked=[start])
        machine.on("at the head", end, START, before=[blank])
    return machine


def set_up():
    machine = Contextual({colon: [colon], "typed": [*digits, *(typed[character] for character in ">.!")], SPACE: [SPACE]})
    machine.on(START, colon, "set")
    machine.on("set", "typed", current={
        **{typed[symbol]: tile[symbol] for symbol in SYMBOLS},
        typed[">"]: head[STATES[0]], typed["."]: tick, typed["!"]: bang,
    })
    machine.on("set", SPACE, START)
    return machine


def add_room():
    """To the right of the tape, a cell for each step there's to be: the head can't go further than that."""
    machine = Insertion({colon: [colon], tick: [tick], bang: [bang], SPACE: [SPACE]})
    machine.on(START, colon, "tape")
    for clock in (tick, bang):
        machine.on("tape", clock, "clock", mark=True, stay=True)
    for end in (END, SPACE):
        machine.on("tape", end, START, before=[no_clock])
    machine.on("clock", tick, before_marked=[room])
    # A ! has all of them.  The machine doesn't advance until it's done.
    machine.on("clock", bang, ("more", 0), stay=True)
    for so_far in range(0, STEPS, MOST_INSERTED):
        now = min(MOST_INSERTED, STEPS - so_far)
        done = so_far + now == STEPS
        machine.on(("more", so_far), bang, START if done else ("more", so_far + now), stay=not done, before_marked=[room] * now)
    machine.on("clock", SPACE, START)
    return machine


def refill():
    """To the left, enough for the steps till the next refill."""
    machine = Insertion({
        colon: [colon], "cell": cells, "head": [*head.values(), *asked.values()], "to left": to_left.values(),
    })
    machine.on(START, colon, 0, mark=True)
    enough = STEPS_PER_REFILL + 1
    for there in range(enough):
        machine.on(there, "cell", there + 1 if there + 1 < enough else START)
        machine.on(there, "to left", START, after_marked=[room] * (enough - there))
        machine.on(there, "head", START, after_marked=[room] * (enough - 1 - there))
        machine.on(there, OTHER, START)
    return machine


# ---- A step

def ask():
    """Backwards.  It comes to the clock, then the cells to the right of the head, and the head; then those to its left,
    and the rules, last ones first, and each of them from its end.

    Its states: START, when there's no reason not to go; then the symbol of the cell it has just read; then the head's
    state with it; and in that state's row of the rules, the symbol alone.
    """
    machine = Contextual({
        tick: [tick], spent: [spent, no_clock], bang: [bang], room: [room],
        **{("cell", symbol): [tile[symbol]] for symbol in SYMBOLS},
        **{("head", state): [head[state]] for state in STATES},
        **{("to left", state): [to_left[state]] for state in STATES},
        **{("rule in", state): [rule_move[state, move] for move in MOVES] for state in STATES},
        **{("rule on", symbol): [rule[symbol, write] for write in SYMBOLS] for symbol in SYMBOLS},
        "halted": halted.values(), "_": [typed["_"]], SPACE: [SPACE],
    }, backwards=True)

    # The clock.  Dots are spent from the last to the first.
    machine.on(START, spent, "clock")
    for state in (START, "clock"):
        machine.on(state, tick, "ticked", current={tick: spent})
    machine.on("clock", bang, START)
    machine.on("clock", room, "stop")
    machine.on("ticked", bang, START)
    machine.on("ticked", room, START)

    # The tape.  Without a tick there's only a move to the left to do, if it's due.
    blank = SYMBOLS[0]
    for state in STATES:
        machine.on("stop", ("head", state), START)
        machine.on("stop", ("to left", state), ("arrive", state), mark=True)
        machine.on("clock", ("head", state), START)
        arrive(machine, ("arrive", state), lambda symbol: START, head[state])
        arrive(machine, ("arrive and ask", state), lambda symbol: state + symbol, asked[state])
    for symbol in SYMBOLS:
        machine.on("clock", ("cell", symbol), "stop")
        for reading in (START, "ticked", *SYMBOLS):
            machine.on(reading, ("cell", symbol), symbol)
    for reading in (START, "ticked", *SYMBOLS):
        for state in STATES:
            read = reading if reading in SYMBOLS else blank                             # (it was only room, till now)
            machine.on(reading, ("head", state), state + read, current={head[state]: asked[state]})
            machine.on(reading, ("to left", state), ("arrive and ask", state), mark=True)
        machine.on(reading, "halted", START)
    machine.on("stop", "halted", START)

    # The rules.
    for symbol in SYMBOLS:
        for state in STATES:
            machine.on(state + symbol, ("rule in", state), ("row", symbol))
            machine.on(state + symbol, SPACE, START)
        machine.on(("row", symbol), ("rule on", symbol), START,
                   current={rule[symbol, write]: chosen[symbol, write] for write in SYMBOLS})
        for end in ("_", SPACE):
            machine.on(("row", symbol), end, START)
    return machine


def arrive(machine, here, then, new_head, **more):
    """The head, which is marked, and the cell to its left change places."""
    for symbol in SYMBOLS:
        machine.on(here, ("cell", symbol), then(symbol), marked=to(tile[symbol], to_left.values()), current={tile[symbol]: new_head}, **more)
    machine.on(here, room, then(SYMBOLS[0]), marked=to(tile[SYMBOLS[0]], to_left.values()), current={room: new_head}, **more)


def answer():
    """Forwards.  Its states: START, then what to write, then the move too, then the next state too; and after the head,
    what's left to do at the cell that comes after it.
    """
    machine = Contextual({
        **{("chosen", write): [chosen[read, write] for read in SYMBOLS] for write in SYMBOLS},
        **{("move", move): [rule_move[state, move] for state in STATES] for move in MOVES},
        **{("state", state): [typed[state]] for state in STATES},
        "head": asked.values(), "cell": cells,
    })
    machine.on(START, "head", current={asked[state]: halted[state] for state in STATES})
    for write in SYMBOLS:
        machine.on(START, ("chosen", write), write, current={chosen[read, write]: rule[read, write] for read in SYMBOLS})
        for move in MOVES:
            machine.on(write, ("move", move), write + move)
            for state in STATES:
                rule_ = write + move + state
                machine.on(write + move, ("state", state), rule_)
                if move == RIGHT:
                    machine.on(rule_, "head", ("head", state), current=to(tile[write], asked.values()))
                else:
                    machine.on(rule_, "head", ("write", write), current=to(to_left[state], asked.values()))
        machine.on(("write", write), "cell", START, current=to(tile[write], cells))
    for state in STATES:
        machine.on(("head", state), "cell", START, current=to(head[state], cells))
    return machine


# ---- When it's done

def last_look():
    """Backwards: do the last move to the left, if it's still to do; and if there are no rules for the state, it has halted."""
    machine = Contextual({
        room: [room], **{("cell", symbol): [tile[symbol]] for symbol in SYMBOLS},
        **{("head", state): [head[state]] for state in STATES},
        **{("to left", state): [to_left[state]] for state in STATES},
        **{("rules for", state): [no_rule[state], *(rule_move[state, move] for move in MOVES)] for state in STATES},
        SPACE: [SPACE],
    }, backwards=True)
    for state in STATES:
        machine.on(START, ("head", state), ("look for", state), mark=True)
        machine.on(START, ("to left", state), ("arrive", state), mark=True)
        arrive(machine, ("arrive", state), lambda symbol: ("look for", state), head[state], mark=True)
        machine.on(("look for", state), ("rules for", state), START)
        for end in (END, SPACE):
            machine.on(("look for", state), end, START, marked={head[state]: halted[state]})
    return machine


def show():
    """The head goes onto its cell; and all that was typed is again as it was."""
    machine = Contextual({
        "typed": look_typed, room: [room], **{("cell", symbol): [tile[symbol]] for symbol in SYMBOLS},
        **{("head", state): [head[state]] for state in STATES}, **{("halted", state): [halted[state]] for state in STATES},
    })
    machine.on(START, "typed", current=look_typed)
    for kind, heads, tiles in [("head", head, head_tile), ("halted", halted, halted_tile)]:
        for state in STATES:
            machine.on(START, (kind, state), (kind, state, "on"), current={heads[state]: nothing})
            machine.on((kind, state, "on"), room, START, current={room: tiles[state, SYMBOLS[0]]})
            for symbol in SYMBOLS:
                machine.on((kind, state, "on"), ("cell", symbol), START, current={tile[symbol]: tiles[state, symbol]})
    return machine

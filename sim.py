"""The same machine in plain Python, to check the font against."""
import re
from collections import namedtuple

from glyphs import BLANK, DOTS, RIGHT, STATES, SYMBOLS, dots, halted_tile, head_tile, stop_sign, tile, typed

# What a ! is good for, so many steps and so many new cells; the same for !!; and the most steps the font can take.
NO_LIMIT = float("inf")
# And whether it tidies the clock: the dots twelve to a glyph, without those that a machine had no use for, and after them
# a stop sign once it has halted.
Limits = namedtuple("Limits", "free_steps free_room endless_steps most_steps tidies")
GSUB = Limits(512, 48, NO_LIMIT, NO_LIMIT, True)
AAT = Limits(480, NO_LIMIT, 480, 480, False)

Result = namedtuple("Result", "tape position state halted steps")       # tape: {position: symbol}


def parse(line):
    """The rules, the tape and the clock of a line."""
    rules, rest = line.split(":")
    clock = re.search(r"[.!]*$", rest).group()
    return rules, rest[:len(rest) - len(clock)], clock


def rule_table(rules):
    """{(state, symbol read): "1RB", or None for ---}"""
    return {
        (state, symbol): None if rule == "---" else rule
        for state, row in zip(STATES, rules.split("_"))
        for symbol, rule in zip(SYMBOLS, re.findall("...", row))
    }


def run(line, limits=GSUB, patience=NO_LIMIT):
    """The machine after the steps the line asks for, or after so many of our patience: with !! it may never halt."""
    rules, tape, clock = parse(line)
    table = rule_table(rules)
    position = tape.index(">") if ">" in tape else 0
    tape = dict(enumerate(tape.replace(">", "")))
    tape.setdefault(position, BLANK)
    free_steps = limits.endless_steps if "!!" in clock else limits.free_steps if "!" in clock else 0
    steps_left = min(clock.count(".") + free_steps, limits.most_steps, patience)
    room = limits.free_room if "!" in clock and "!!" not in clock else NO_LIMIT

    state, halted, steps = STATES[0], False, 0
    while steps < steps_left and not halted:
        rule = table.get((state, tape[position]))
        if rule is None:
            halted = True
            break
        tape[position], move, state = rule
        position += 1 if move == RIGHT else -1
        steps += 1
        halted = (state, BLANK) not in table             # a state without rules
        if position not in tape:
            tape[position] = BLANK
            if room == 0:
                break
            room -= 1
    return Result(tape, position, state, halted, steps)


def counter(bits, clock="!!"):
    """A machine that counts in binary, up from 0, till so many bits are full.  Many steps, on a tape that doesn't grow."""
    return f"1RB0LA---_0RB1RB2LA:2{'0' * (bits - 1)}>02{clock}"


def expected_glyphs(line, limits=GSUB):
    """What the font should make of the line."""
    rules, _, clock = parse(line)
    result = run(line, limits)
    head = (halted_tile if result.halted else head_tile)
    steps = clock.count(".")
    if limits.tidies:
        steps = min(steps, result.steps) if result.halted else steps
        shown_dots = [dots[DOTS]] * (steps // DOTS) + ([dots[steps % DOTS]] if steps % DOTS else [])
    else:
        shown_dots = [typed["."]] * steps
    return [
        *(typed[character] for character in rules + ":"),
        *(
            head[result.state, symbol] if position == result.position else tile[symbol]
            for position, symbol in sorted(result.tape.items())
        ),
        *shown_dots,
        *(typed["!"] for _ in range(clock.count("!"))),
        *([stop_sign] if limits.tidies and result.halted and clock else []),
    ]

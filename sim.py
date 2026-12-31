"""The same machine in plain Python, to check the font against."""
import re
from collections import namedtuple

from glyphs import BLANK, RIGHT, STATES, SYMBOLS, halted_tile, head_tile, tile, typed

FREE_STEPS, FREE_ROOM = 512, 48          # what a ! is good for: so many steps, and so many new cells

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


def run(line):
    rules, tape, clock = parse(line)
    table = rule_table(rules)
    position = tape.index(">") if ">" in tape else 0
    tape = dict(enumerate(tape.replace(">", "")))
    tape.setdefault(position, BLANK)
    steps_left = clock.count(".") + (FREE_STEPS if "!" in clock else 0)
    room = FREE_ROOM if "!" in clock else float("inf")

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


def expected_glyphs(line):
    """What the font should make of the line."""
    rules, _, clock = parse(line)
    result = run(line)
    head = (halted_tile if result.halted else head_tile)
    return [
        *(typed[character] for character in rules + ":"),
        *(
            head[result.state, symbol] if position == result.position else tile[symbol]
            for position, symbol in sorted(result.tape.items())
        ),
        *(typed[character] for character in clock),
    ]

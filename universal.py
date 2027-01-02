"""A small universal Turing machine to type in Two Ring, and what to put on its tape.

The machine is the one of 9 states and 3 symbols in Turlough Neary and Damien Woods, "Four Small Universal Turing Machines",
Fundamenta Informaticae 91 (2009), https://mural.maynoothuniversity.ie/id/eprint/12416/.  Its program is a bi-tag system,
which is a list of symbols, and what to do with the ones at its front:

- a data symbol goes to the back, as it is;
- a state, with the data symbol after it, is replaced by one or two data symbols and a state, at the back.

It stops when the last of its states gets to the front.  Going round and round its data like that, it can do what any Turing
machine does; the paper has the proof.

The machine's here in the mirror, L for R and its tape turned round, as a step takes the font longer the more tape there is
to the left of the head, and the program is the long part.

    python3 universal.py 01             # the line that adds one to 1
    python3 universal.py 011 4000       # and to 3, with more 0s at the end, as it takes more steps: see ROOM
"""
import sys
from collections import namedtuple

# Its symbols are c, the blank, b and d (a delta in the paper): 0, 1 and 2.  Table 4 of the paper, a row for each symbol read.
SYMBOLS = "cbd"
RULES = """
bR1 cL3 cL3 bL9 cR6 bL4 dL4 cR7 bL5
cL2 cL2 bL4 bL4 --- bR6 bR7 cR9 cR8
dR3 dL2 dR1 dL4 dL8 dR6 dR7 dR8 cR1
"""

# How many data symbols and how many states, both numbered from 1, and {(state, symbol): (symbol, state)}, or two symbols
# and a state.
Program = namedtuple("Program", "symbols states rules")

# Adds one to a number in binary, last digit first; symbol 1 is the digit 0, and 2 is 1.  In state 1 there's one to add:
# a 0 becomes a 1, and it's done; a 1 becomes a 0, and it goes on to the next digit.  It's as short as can be: nothing marks
# where the number starts, and the data goes round, so the answer is in its place only if the carry gets to the first digit.
ADD_ONE = Program(2, 2, {(1, 1): (2, 2), (1, 2): (1, 1)})

# 0s for the far end of the tape.  The machine has no use for them, but the longer the line the more work HarfBuzz allows it.
# Chrome 158 needs 1,750 to add one to 01.  Anything that takes more steps needs more: 4,000 are enough for 011.
ROOM = 2100


def mirrored_rules():
    def rule(text):
        return text if text == "---" else f"{SYMBOLS.index(text[0])}{'L' if text[1] == 'R' else 'R'}{chr(ord('A') + int(text[2]) - 1)}"
    return "_".join("".join(map(rule, state)) for state in zip(*map(str.split, RULES.strip().split("\n"))))


def write_symbol(symbol):
    return "b" * (4 * symbol - 1) + "d"


def write_state(program, state):
    return "b" * (4 * state * program.symbols)


def write_rule(program, replacement):
    *symbols, state = replacement
    start = "dccdd" if len(symbols) == 1 else "dd"
    return start + "c" * (8 * state * program.symbols + 2) + "".join("d" + "c" * (8 * symbol) for symbol in reversed(symbols))


def write_program(program):
    """Equation 4 of the paper: the rules, last first, and then each data symbol's, which is to stay as it is."""
    symbols = range(program.symbols, 0, -1)
    rules = [write_rule(program, program.rules[state, symbol]) for state in range(program.states - 1, 0, -1) for symbol in symbols]
    return "bccbc" + "dcc".join(rules) + "".join("dccdcc" + "ddccd" + "c" * (8 * symbol) for symbol in symbols) + "dcc" * 3


def machine(program, data, room=ROOM):
    """The line, but for its clock, to run the program from its first state on two data symbols or more."""
    assert len(data) > 1, "with only one it would take the blank tape for data"
    left = write_program(program)
    right = write_state(program, 1) + "".join(map(write_symbol, data))
    digits = str.maketrans(SYMBOLS, "012")
    return f"{mirrored_rules()}:{right[:0:-1]}>{right[0]}{left[::-1]}".translate(digits) + "0" * room


def add_one_to(number, room=ROOM):
    """The number's in binary, as it's usually written: a 0, and then only 1s."""
    assert number[0] == "0" and set(number[1:]) == {"1"}, "see ADD_ONE"
    return machine(ADD_ONE, [int(digit) + 1 for digit in reversed(number)], room)


if __name__ == "__main__":
    number, room = (sys.argv[1:] + ["01", str(ROOM)][len(sys.argv) - 1:])[:2]
    print(add_one_to(number, int(room)) + "!!")

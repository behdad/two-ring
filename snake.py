"""Snake as a Turing machine to type in Two Ring.  The game is played over from the start each time the line is drawn.

The board is on the tape, a row after the other, with walls all round.  The moves come after it, a symbol each, and then a
symbol that says there are no more.  The machine goes right to the first move, wipes it, and takes it back to the snake's
head, in one of four states.  Left and right are the next cell, and up and down a row's length away, with a state for each
cell on the way.  If the cell there is free, or has an orange, the head goes there, and the machine goes for the next move.
If not it halts there, and whatever moves are left are never read.

The snake's tail stays where it is, so it gets longer with each move, as in Blockade, of 1976.

    python3 snake.py [llurrd]           # the line, with some oranges and those moves
"""
import random
import sys

COLUMNS, ROWS, ORANGES = 7, 6, 5                    # without the walls
WIDTH = COLUMNS + 2
FREE, HEAD, BODY, ORANGE, WALL, NO_MORE = 0, 1, 2, 3, 7, 6
MOVES = {"l": 4, "r": 5, "u": 8, "d": 9}
STEP = {"l": -1, "r": 1, "u": -WIDTH, "d": WIDTH}
CELLS = [WIDTH * row + column for row in range(1, ROWS + 1) for column in range(1, COLUMNS + 1)]
START = WIDTH * 3 + 4


def snake():
    """{(state, symbol): (symbol, direction, state)}, and the states in order."""
    up, down = ([f"{way}{i}" for i in range(1, WIDTH)] for way in ("up", "down"))
    first = {"l": ("L", "there"), "r": ("R", "there"), "u": ("L", up[0]), "d": ("R", down[0])}
    rules = {}
    for symbol in range(10):
        rules["next move", symbol] = (symbol, "R", "Z" if symbol == NO_MORE else "next move")
        for move, code in MOVES.items():
            rules["next move", code] = (WALL, "L", move)
            rules[move, symbol] = (BODY, *first[move]) if symbol == HEAD else (symbol, "L", move)
        for way, direction in (up, "L"), (down, "R"):
            for state, following in zip(way, [*way[1:], "there"]):
                rules[state, symbol] = (symbol, direction, following)
        rules["there", symbol] = (HEAD, "R", "next move") if symbol in (FREE, ORANGE) else (symbol, "R", "hit")
        rules["hit", symbol] = (symbol, "L", "Z")   # back, to halt where it was
    return rules, ["next move", *MOVES, *up, *down, "there", "hit"]


def machine():
    """The rules as they're typed."""
    rules, states = snake()
    letters = {state: chr(ord("A") + i) for i, state in enumerate(states)} | {"Z": "Z"}
    assert len(states) <= 25
    return "_".join("".join("%d%s%s" % (*rules[state, symbol][:2], letters[rules[state, symbol][2]]) for symbol in range(10)) for state in states)


def board(oranges, start=START):
    """The board as it's typed, with the machine's own head at the snake's."""
    cells = [str(FREE if cell in CELLS else WALL) for cell in range(WIDTH * (ROWS + 2))]
    for cell in oranges:
        cells[cell] = str(ORANGE)
    cells[start] = f">{HEAD}"
    return "".join(cells)


def game(oranges, moves, start=START):
    return f"{machine()}:{board(oranges, start)}{''.join(str(MOVES[move]) for move in moves)}{NO_MORE}!!"


def play(oranges, moves, start=START):
    """The same game played in Python: the cells at its end, and where it was lost, if it was."""
    cells = [FREE if cell in CELLS else WALL for cell in range(WIDTH * (ROWS + 2))]
    for cell in oranges:
        cells[cell] = ORANGE
    cells[start] = HEAD
    for move in moves:
        cells[start] = BODY
        start += STEP[move]
        if cells[start] not in (FREE, ORANGE):
            return cells, start
        cells[start] = HEAD
    return cells, None


def long_game(start=START):
    """Moves that fill the whole board."""
    def fill(at, taken):
        if len(taken) == len(CELLS):
            return ""
        free = lambda cell: [move for move in MOVES if cell + STEP[move] in CELLS and cell + STEP[move] not in taken]
        for move in sorted(free(at), key=lambda move: len(free(at + STEP[move]))):
            rest = fill(at + STEP[move], taken | {at + STEP[move]})
            if rest is not None:
                return move + rest
        return None
    return fill(start, {start})


if __name__ == "__main__":
    print(game(random.sample([cell for cell in CELLS if cell != START], ORANGES), "".join(sys.argv[1:])))

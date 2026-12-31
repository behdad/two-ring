"""Conway's Game of Life as a Turing machine to type in Two Ring, with a glider on its tape.

Life needs a board, and there's only a tape, so the tape is wound round a tube, WIDTH cells to a turn.  The neighbours of a
cell are then the ones 1, WIDTH - 1, WIDTH and WIDTH + 1 cells away from it, on both sides.

A cell's symbol says whether it's alive, and how many living neighbours have been counted, up to 4: ten symbols.  In a
generation the head goes over the tape twice.  On the way right each living cell adds one to its neighbours after it, and on
the way back to the ones before it.  By then all that a cell will get it has got, so on the way back it's set to 0 or 1, dead
or alive in the next generation.

There's no symbol left for a wall at each end, so it's a dead cell with four living neighbours.  A real one is never right
after a dead cell that has none, as at most three of its neighbours aren't neighbours of that one too; and a wall is.

It takes 26 states, all there are.  A wider tube takes four more for each cell.

    python3 life.py                     # the line, with a glider
"""
import random

WIDTH = 5
DEAD, ALIVE = [0, 8, 2, 4, 5], [1, 3, 9, 7, 6]      # by how many neighbours have been counted
WALL = DEAD[4]
GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]   # row and column


def life():
    """{(state, symbol): (symbol, direction, state)}, and the states in order."""
    one_more = {cells[count]: cells[min(count + 1, 4)] for cells in (DEAD, ALIVE) for count in range(5)}
    next_one = {cells[count]: int(count == 3 or cells is ALIVE and count == 2) for cells in (DEAD, ALIVE) for count in range(5)}
    # To the neighbours on each side and back again, a state for each cell on the way.
    after = [f"after{i}" for i in range(1, WIDTH + 2)], [f"from after{i}" for i in range(2, WIDTH + 1)]
    before = [f"before{i}" for i in range(1, WIDTH + 2)], [f"from before{i}" for i in range(2, WIDTH + 1)]
    rules = {}
    for symbol in DEAD + ALIVE:
        alive = symbol in ALIVE
        rules["right", symbol] = (symbol, "R", after[0][0]) if alive else (symbol, "L", "wall?") if symbol == WALL else (symbol, "R", "right")
        rules["left", symbol] = (next_one[symbol], "L", before[0][0]) if alive else (symbol, "L", "left wall?") if symbol == WALL else (next_one[symbol], "L", "left")
        rules["wall?", symbol] = (symbol, "R", "skip") if alive else rules["left", symbol]
        rules["left wall?", symbol] = (symbol, "R", "skip" if symbol == 0 else "no wall")
        rules["skip", symbol] = (symbol, "R", "right")
        rules["no wall", symbol] = (0, "L", "left")
        for (away, home), there, here, sweep in ((after, "R", "L", "right"), (before, "L", "R", "left")):
            for i, state in enumerate(away, 1):
                written = one_more[symbol] if i in (1, WIDTH - 1, WIDTH, WIDTH + 1) else symbol
                rules[state, symbol] = (written, there, away[i]) if i <= WIDTH else (written, here, home[-1])
            for i, state in enumerate(home):
                rules[state, symbol] = (symbol, here, home[i - 1] if i else sweep)
    return rules, ["right", *after[0], *after[1], "wall?", "skip", "left", *before[0], *before[1], "left wall?", "no wall"]


def machine():
    """The rules as they're typed."""
    rules, states = life()
    letters = {state: chr(ord("A") + i) for i, state in enumerate(states)}
    assert len(states) <= 26
    return "_".join("".join("%d%s%s" % (*rules[state, symbol][:2], letters[rules[state, symbol][2]]) for symbol in range(10)) for state in states)


def tape(cells):
    """Two walls with the cells between them.  The six cells next to a wall should be dead, and stay so."""
    return f"0{WALL}>" + "".join(map(str, cells)) + str(WALL) + "0" * (WIDTH + 3)


def with_glider(before=15 + 10 + 1, length=83):
    """As on the page, which shows seven rows of 25, each five cells after the last, and has 15 cells before them and 13 after,
    as what's drawn there may grow.  The glider starts at the top of the middle five columns, 10 cells on.  A generation of the glider takes 272 steps, two for each cell and some for its own."""
    places = {before + row * WIDTH + column for row, column in GLIDER}
    return tape([int(i in places) for i in range(length)])


def generations(cells, count):
    """The machine run in Python: [(steps so far, cells)], for each generation."""
    rules, _ = life()
    line = [int(symbol) for symbol in tape(cells).replace(">", "")]
    head, state, steps, found = 2, "right", 0, []
    while len(found) < count:
        line[head], direction, following = rules[state, line[head]]
        head += 1 if direction == "R" else -1
        steps += 1
        if (state, head) == ("skip", 2):            # at the start again
            found.append((steps, line[2:2 + len(cells)]))
        state = following
    return found


def next_generation(cells):
    """The rules of Life themselves, to check it against."""
    around = [sign * i for sign in (1, -1) for i in (1, WIDTH - 1, WIDTH, WIDTH + 1)]
    counts = [sum(cells[i + away] for away in around if 0 <= i + away < len(cells)) for i in range(len(cells))]
    return [int(count == 3 or count == 2 and cell) for cell, count in zip(cells, counts)]


def check(boards=2000):
    for seed in range(boards):
        chance = random.Random(seed)
        crowd = chance.choice([.15, .3, .5, .8, 1])
        cells = [0] * 8 + [int(chance.random() < crowd) for _ in range(chance.choice([12, 20, 35, 50]))] + [0] * 8
        assert generations(cells, 1)[0][1] == next_generation(cells), cells


if __name__ == "__main__":
    check()
    print(f"{machine()}:{with_glider()}")

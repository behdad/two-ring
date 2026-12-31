"""The same machine in plain Python, to check the font against, and what a line should look like when shaped."""
import re
Q = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"; RAW = {"0":"zero","1":"one","2":"two","3":"three","4":"four","5":"five","6":"six","7":"seven","8":"eight","9":"nine","-":"hyphen","_":"underscore",":":"colon",">":"greater",".":"period","!":"exclam"}
FREE, ROOM = 512, 64                           # what ! is good for: steps, and new cells

def run(line):
    rules, tape = line.split(":"); clock = re.search(r"[.!]*$", tape).group(); tape = tape[:len(tape) - len(clock)]
    table = {}
    for i, row in enumerate(rules.split("_")):
        for s in range(len(row) // 3):
            t = row[s*3:s*3+3]; table[Q[i], s] = None if t == "---" else (int(t[0]), t[1], t[2])
    pos = tape.index(">") if ">" in tape else 0
    cells = dict(enumerate(int(x) for x in tape.replace(">", ""))); cells.setdefault(pos, 0)
    q, halted, left = "A", False, clock.count(".") + (FREE if "!" in clock else 0); steps = 0; room = ROOM if "!" in clock else 1e9
    while left and not halted:
        left -= 1; r = table.get((q, cells[pos]))
        if r is None: halted = True; break
        steps += 1; cells[pos] = r[0]; pos += 1 if r[1] == "R" else -1; q = r[2]
        halted = (q, 0) not in table
        if pos not in cells:
            cells[pos] = 0
            if not room: break
            room -= 1
    return cells, pos, q, halted, steps, rules, clock

def expect(line):
    cells, pos, q, halted, _, rules, clock = run(line)
    return [RAW.get(x, x) for x in rules + ":"] + [(("done." if halted else "head.") + q if i == pos else "tile.") + str(v) for i, v in sorted(cells.items())] + [RAW[x] for x in clock]

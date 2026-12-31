"""Writes a morx table: Apple's way to say what a font does with its text, by state machines.

A subtable is a state machine that goes over the glyphs once, forwards or backwards.  At each glyph its state and
the glyph's class say what to do, and which state is next:

    Contextual   replaces the glyph it's at, the one it marked earlier, or both
    Insertion    adds glyphs before or after either

A font's subtables run one after the other, each once.  The same machine can be there many times: its tables are
written once, and shared.
"""
import struct

END, OTHER = "end of the text", "any other glyph"          # classes that are always there
START = "start"                                            # the state each machine starts in
NONE = 0xFFFF
DELETED = 0xFFFF                                           # replace a glyph by this one, and it's gone

SET_MARK, DONT_ADVANCE = 0x8000, 0x4000
CURRENT_BEFORE, MARKED_BEFORE = 0x0800, 0x0400

BACKWARDS, ALL_DIRECTIONS = 0x40000000, 0x20000000
DEFAULT_FEATURE = 1


class Machine:
    """classes: {class: its glyphs}.  Where nothing else is said, a machine stays in its state and goes on."""

    def __init__(self, classes, backwards=False):
        self.classes = {name: list(glyphs) for name, glyphs in classes.items()}
        self.backwards = backwards
        self.rows = {START: {}}
        every = [glyph for glyphs in self.classes.values() for glyph in glyphs]
        assert len(every) == len(set(every)), "a glyph has one class"

    def on(self, state, class_, go=None, mark=False, stay=False, **action):
        """In this state, at a glyph of this class: act, then go to the next state.

        mark: mark this glyph.  stay: don't advance (Apple's DontAdvance), so the next state sees this glyph too.
        """
        assert class_ in self.classes or class_ in (END, OTHER), class_
        row = self.rows.setdefault(state, {})
        assert class_ not in row, f"{state} at {class_} is there already"
        row[class_] = (state if go is None else go, mark, stay, self.action(**action))

    def compile(self, glyph_id):
        """Its tables, and where in them each of the header's offsets points."""
        class_names = [END, OTHER, "deleted glyph", "end of line", *self.classes]
        # HarfBuzz checks the rows up to the highest state it has seen named, and starts over when those name a higher
        # one.  So the last state is one that the first row names, and it's done the second time.
        others = [state for state in self.rows if state != START]
        last = next((state for state, *_ in self.rows[START].values() if state != START), None)
        others.sort(key=lambda state: state == last)
        states = [START, "start of line", *others]
        state_number = {state: number for number, state in enumerate(states)}
        entries, state_array = {}, []
        for state in states:
            row = self.rows.get(state, {}) if state != "start of line" else self.rows[START]
            for class_ in class_names:
                next_state, mark, stay, action = row.get(class_, (state, False, False, self.no_action))
                flags = (SET_MARK if mark else 0) | (DONT_ADVANCE if stay else 0) | action[0]
                assert next_state in state_number, f"no state {next_state}"
                entry = struct.pack(">4H", state_number[next_state], flags, *action[1:])
                state_array.append(entries.setdefault(entry, len(entries)))
        class_of = {
            glyph_id(glyph): number
            for number, name in enumerate(class_names) if name in self.classes
            for glyph in self.classes[name]
        }
        return Tables(
            class_count=len(class_names), more_checks=2 * len(class_names) + len(states) + 9 * len(entries) + 200,
            parts=[
                lookup(class_of),
                struct.pack(f">{len(state_array)}H", *state_array),
                b"".join(entries),
                self.compile_actions(glyph_id),
            ],
        )


class Contextual(Machine):
    TYPE = 1
    no_action = (0, NONE, NONE)

    def __init__(self, classes, backwards=False):
        super().__init__(classes, backwards)
        self.replacements = {}

    def action(self, marked=None, current=None):
        """marked, current: {glyph: what to replace it with}, for the marked glyph and for the one it's at."""
        return 0, self.replacement(marked), self.replacement(current)

    def replacement(self, glyphs):
        if not glyphs:
            return NONE
        return self.replacements.setdefault(tuple(sorted(glyphs.items(), key=str)), len(self.replacements))

    def compile_actions(self, glyph_id):
        lookups = [
            lookup({glyph_id(old): new if new == DELETED else glyph_id(new) for old, new in glyphs})
            for glyphs in self.replacements
        ]
        offsets, position = [], 4 * len(lookups)
        for data in lookups:
            offsets.append(position)
            position += len(data)
        return struct.pack(f">{len(offsets)}L", *offsets) + b"".join(lookups)


class Insertion(Machine):
    TYPE = 5
    no_action = (0, NONE, NONE)

    def __init__(self, classes, backwards=False):
        super().__init__(classes, backwards)
        self.glyphs = []

    def action(self, before_marked=(), after_marked=(), before=(), after=()):
        """Glyphs to add, up to 31 in a place."""
        marked, current = before_marked or after_marked, before or after
        assert not (before_marked and after_marked) and not (before and after) and len(marked) < 32 and len(current) < 32
        flags = len(current) << 5 | len(marked)
        flags |= (MARKED_BEFORE if before_marked else 0) | (CURRENT_BEFORE if before else 0)
        return flags, self.insert(current), self.insert(marked)

    def insert(self, glyphs):
        if not glyphs:
            return NONE
        self.glyphs += glyphs
        return len(self.glyphs) - len(glyphs)

    def compile_actions(self, glyph_id):
        return struct.pack(f">{len(self.glyphs)}H", *map(glyph_id, self.glyphs))


class Tables:
    def __init__(self, class_count, more_checks, parts):
        self.class_count, self.data, self.offsets = class_count, b"", []
        for part in parts:
            self.offsets.append(len(self.data))
            self.data += part + b"\0" * (-len(part) % 4)
        self.checks = len(self.data) + more_checks             # what HarfBuzz counts for them, or somewhat more


def lookup(values):
    """An AAT lookup, {glyph ID: value}: by segments of glyphs with the same value, or one by one, if that's shorter."""
    segments = []
    for glyph, value in sorted(values.items()):
        if segments and segments[-1][1] == glyph - 1 and segments[-1][2] == value:
            segments[-1][1] = glyph
        else:
            segments.append([glyph, glyph, value])
    if len(segments) * 6 < len(values) * 4:
        return searched(2, [struct.pack(">3H", last, first, value) for first, last, value in segments], 6)
    return searched(6, [struct.pack(">2H", glyph, value) for glyph, value in sorted(values.items())], 4)


def searched(format_, units, size):
    log2 = max(len(units), 1).bit_length() - 1
    header = struct.pack(">6H", format_, size, len(units), size << log2, log2, size * (len(units) - (1 << log2)))
    return header + b"".join(units) + b"\xff" * size


SUBTABLE_HEADER, MACHINE_HEADER = 12, 20
CHECKS_PER_BYTE = 64


def morx(machines, glyph_id):
    """The table that runs these machines in this order.  A machine may be in the list many times.

    The subtables are only headers.  What their offsets point to comes after the last of them, once for each machine.
    (To HarfBuzz an offset may lead out of its subtable.  Other shapers may think otherwise.)
    """
    headers_length = (SUBTABLE_HEADER + MACHINE_HEADER) * len(machines)
    compiled, position, data = {}, headers_length, []
    for machine in machines:
        if id(machine) not in compiled:
            tables = machine.compile(glyph_id)
            compiled[id(machine)] = position, tables
            data.append(tables.data)
            position += len(tables.data)

    # HarfBuzz checks a font before it uses it, and gives up when that's more work than 64 for each byte of the table.
    # It checks the shared tables again each time they're used, so there have to be more bytes: zeros, at the end.
    checks = sum(compiled[id(machine)][1].checks for machine in machines)
    padding = max(0, checks // (CHECKS_PER_BYTE - 4) - position + 3 & ~3)
    data.append(b"\0" * padding)

    headers = []
    for number, machine in enumerate(machines):
        here = number * (SUBTABLE_HEADER + MACHINE_HEADER)
        where, tables = compiled[id(machine)]
        last = number == len(machines) - 1
        headers.append(struct.pack(
            ">8L",
            SUBTABLE_HEADER + MACHINE_HEADER + (position - headers_length + padding if last else 0),
            ALL_DIRECTIONS | (BACKWARDS if machine.backwards else 0) | machine.TYPE,
            DEFAULT_FEATURE,
            tables.class_count,
            *(where + offset - here - SUBTABLE_HEADER for offset in tables.offsets),
        ))
    chain = b"".join(headers + data)
    return struct.pack(">HHL", 2, 0, 1) + struct.pack(">4L", DEFAULT_FEATURE, 16 + len(chain), 0, len(machines)) + chain

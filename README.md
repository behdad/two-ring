# Two Ring

A universal Turing machine that is a font: type a Turing machine, and the
font runs it.  Try it: <https://behdad.org/two-ring/>

By [Behdad Esfahbod](https://behdad.org/).  In 2015 I showed that fonts can do this, in my talk
[Universal Shaping][talk].  That was a proof on slides.  This is the font, made with Claude.

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:000000000000>00000!

Set in Two Ring, that line is a four-state Busy Beaver, and its tape as the
machine leaves it, 107 steps later.  Change the rules and it's another
machine.  It's all in the font's `GSUB` table, a part of OpenType Layout, which
HarfBuzz runs as it shapes the text.  (There's a second font, Two Ring AAT, that is [a simulator
in `morx`](#a-simulator-in-aats-morx), a table of Apple Advanced Typography: any machine, but 480
steps and no more.)

It's universal as the machine isn't in the font, but in the text, and as it runs
for as long as that machine does: nothing in the font ends the loop.  It has
room for 26 states and 10 symbols, and there are [universal machines][small]
of 15 states and 2 symbols, or of 6 and 4, so a machine that's too big to type
can still be run, on the tape of one of those.

One of those is on the page: 9 states and 3 symbols, by Turlough Neary and Damien Woods, from the same paper.  It
runs a program on its tape that adds one to 1, and stops with 2 after 23,825 steps, in Chrome and Firefox too.
`universal.py` has the machine, and writes such tapes.

The page also has [Conway's Game of Life](https://behdad.org/two-ring/#life), and
[Snake](https://behdad.org/two-ring/#snake) to play.  Those are machines too, and the font runs them.

[What limits it](#what-limits-it) is not the font but the shaper: HarfBuzz, like
others, stops a font that asks for too much work, on purpose, so that none can
hang a program or use up its memory.

(The name, 2️⃣💍, is from the talk too: IUC 39, 2015.)

[small]: https://mural.maynoothuniversity.ie/id/eprint/12416/
[talk]: https://behdad.org/doc/?slide=31#universal-shaping
[format]: https://www.sligocki.com/2022/10/09/standard-tm-format.html

## What to type

- **Rules**, in the [Standard TM Text Format][format], the one Busy Beaver hunters
  share their machines in, so one from [bbchallenge.org](https://bbchallenge.org/)
  can be pasted as it is, with `:!` after it.  `1RB` is write 1, move
  right, go on in state B.  A state is its rule for each symbol, 0 first;
  `_` goes between states.  It starts in A.  A state with no rules of its own
  stops the machine, as does a rule `---`.  Beyond the standard, a state can leave out the
  rules at its end if they'd all be `---`, and Z can have rules too.
- **`:`**, then the tape, 0 to 9, blank (0) as far as it has to go; a `>`
  goes before the cell to start on.
- **The clock:** each `.` at the end is one step.  They're shown nine to a glyph, three
  by three, and those that are left when the machine has stopped aren't.  After it there's a
  green square then.  `!` runs till the machine
  stops, or for 512 steps, or till it has used 48 cells past the tape typed.
  `!!` runs till the machine stops, and that's all.  If it never does, or not
  before HarfBuzz has had enough, what's drawn is nonsense.
  (In the AAT font both are 480 steps, and as many cells as they need.)

## How it works

This is the `GSUB` font, so OpenType Layout.

1. Each typed rule is tagged with the state and symbol it's for.
2. The colon puts in the head and two stacks: the tape left of the head,
   nearest cell first, and the tape right of it.  A move is a push on one
   and a pop off the other, so all of a step starts at the head.
3. A step looks back from the head for its rule.  All that's typed is marks,
   and there are two lookups for each state and symbol whose mark filtering set
   has only that rule's glyphs, so they see no other: one for the next state, and
   one for the rest.  They share their subtables.
4. The loop is a lookup that takes 65,536 steps, and then calls itself.  It has no
   end but the machine's: once the head has stopped, no rule matches.  The 65,536
   are by a lookup that calls the one below it twice, and so on down.  (Calling
   itself for each step would do, but HarfBuzz nests 64 deep at most.)
   The dots are used up on the way, 16 at a time.  A single `!` has a loop of
   its own, of 512 steps.  The loops that go along the tape are made the same way.
5. The left stack is put back in order, and all of it turned into tiles.  The dots are put
   together by nine, which is one pass over the line, however many there are.  Those that the
   machine had no use for are hidden: as they're taken 16 at a time, each doubling of those 16
   takes back as many as its second half would have been, if the machine stopped in the first.

## What limits it

The shaper does, on purpose.  A font can come from anywhere, and a web page
brings its own, so shapers guard against those that would keep them busy for
ever (denial of service) or use up the memory.  In HarfBuzz:

- **Lookups nest 64 deep at most.**  Go deeper, and the whole line fails.  Hence the
  doubling.
- **A rule is given up on once the lookups nested in it have added some 64
  glyphs,** and the outermost one of a loop adds up every step.  So the line
  must not grow as the loop runs: a dot is deleted for each step, and with `!`
  a new cell uses up one of 48 glyphs put there for it.  With `!!` it does grow,
  and when the loop has been given up on it's set off again, up to 64 times.  (That's only for
  a shaper that gives up.  With one that doesn't, the first loop goes on till the machine stops.)
- **There's a budget of operations** for each character of the text.  A machine
  that takes too many steps runs out of it, and nonsense is drawn.  Nearly all
  of it goes to move along the line, from the head to where something is to be
  changed, and back.  So a rule changes the head first and the far end last,
  and the dots, which are past all of the tape, are taken 16 at a time.

Steps by dots that come out right:

|                                                | Chrome 158 | HarfBuzz 15.2 |
|------------------------------------------------|-----------:|--------------:|
| on a short tape, or running left               |    12,000+ |       48,000+ |
| running right on new tape, or from end to end  |      3,000 |        16,000 |

And by `!!`, a machine that counts in binary, on a tape that doesn't grow.  A longer line
is allowed more work, so 0s at the end of the tape help:

| `1RB0LA---_0RB1RB2LA:20000000>02!!`, with more bits | Chrome 158 | HarfBuzz 15.2 |
|-----------------------------------------------------|-----------:|--------------:|
| as it is                                            |      1,012 |        16,368 |
| with 400 more 0s                                    |     16,368 |       131,053 |

**In Safari** it's Core Text that runs the font, with limits of its own.  They haven't been measured,
so the numbers here aren't for it: it may get less far, or further.  It does run the universal machine
of `universal.py` to its end, 23,825 steps.

**Without those limits** the font has none of its own.  To see that, HarfBuzz 15.2 was built
with them out of the way: `HB_MAX_NESTING_LEVEL`, `HB_MAX_CONTEXT_LENGTH`, `HB_BUFFER_MAX_OPS_*`
and `HB_BUFFER_MAX_LEN_MIN` raised, and `max_ops`, an `int`, made a `long long`.  There the same
file ran `1RB2LA1RA1RA_1LB1LA3RB1RZ:!!`, the Busy Beaver of two states and four symbols, to
its end: 3,932,964 steps, and 2,050 cells, all as they should be.

## A simulator in AAT's `morx`

Two Ring AAT takes the same lines, and any machine, but only for 480 steps.  They're in the font one
by one, so **it isn't universal**: with all of HarfBuzz's limits lifted it would still end there.

A `morx` subtable is a state machine that goes over the text once, forwards or
backwards.  It knows its state and the glyph it's at, and can replace that glyph or
one it has marked on its way.  No subtable sets off another.  So:

1. The first subtables check the line, tag its rules, put the head before its cell,
   and make room at both ends of the tape, which stays as it's typed.
2. A step is two subtables.  The first goes backwards: it takes a dot, sees the cell
   and the head's state, and with those two in mind goes on to the rules, to mark
   the one that's for them.  The second goes forwards, picks up that rule, and brings
   it to the head.  (A move to the left is finished by the next one to come back.)
3. There's no loop: these two are in the font 480 times.  They share their tables, so
   that takes 32 bytes each.

What limits it, again in HarfBuzz:

- **A font has 1,024 subtables at most.**  Hence the 480 steps.
- **Checking the font is limited too,** to 64 operations for each byte of the table, and
  shared tables are checked each time they're used.  So the table has a megabyte of
  zeros at its end.  They're gone when it's compressed.
- **The budget** is spent on the glyphs that a state machine passes with something in
  mind.  On empty tape to the right it has nothing in mind, and to the left there are
  only ever some 10 cells of that.  In HarfBuzz 15.2 the budget is enough for any line.
  Before that, about 7% of random machines with a `!` run out of it.  The font then shows
  how far it got: the head is next to its cell, and not on it.

**Where it runs:** in HarfBuzz.  Chrome and Firefox drop `morx` from web fonts, and have no
setting for it, but not from installed ones: with `dist/TwoRingAAT.ttf` installed, both run it.
Whether Apple's Core Text takes it hasn't been tried; its shared tables lie outside the
subtables, which HarfBuzz allows and others may not.

**Why it can't be made universal:** `morx` isn't Turing complete, by its design, limits or no limits.
No subtable sets off another, so an endless loop has to be inside one.  Of the five kinds four
never make the text longer, so they have finitely many configurations.  The fifth, insertion, can
put glyphs in ahead of itself, and with `DontAdvance` read them next: a stack.  What it puts in at
its mark is behind it, and never read again.  So it's no more than a finite state machine with one
stack, a pushdown automaton, for which halting can be decided; and so it can for a fixed list of
them, one after another.  (It's less, as the text is on that same stack: once it gets to the next
glyph typed, all it put on top is gone, and only its state is left.)  A Turing machine needs two stacks.

In 2018 [I tweeted][tweet] that I had just proved `morx` Turing complete.  That doesn't
hold.  The idea was `DontAdvance` for the loop and insertion for the memory, and both work, but that's one
stack.  It would hold if a mark stayed with its glyph as others are put in before it: they'd go in at the far
end and be read at the near one, and such a queue is as good as two stacks.  But a mark is a place in the
text: mark `c`, put `a b` in before it, and then `X` at the mark, and HarfBuzz makes it `X a b c`, not
`a b X c`.  Core Text is assumed to do the same; it hasn't been tried.

[tweet]: https://x.com/behdadesfahbod/status/958065026262183936

## Next to llama.ttf and the like

Two Ring is a standard OpenType font, and needs nothing but a shaper that does OpenType Layout.
`ots-sanitize`, of the [OpenType Sanitizer](https://github.com/khaledhosny/ots), passes it with all of its
tables, `GSUB` included.  (Chrome lets that one through unchecked, so that the font works there wouldn't tell.)

[llama.ttf](https://github.com/fuglede/llama.ttf) and
[translate.ttf](https://bjia56.github.io/ai/translate-ttf-a-translation-engine-in-your-font) do a lot more, but
with a program: they have WebAssembly code in a `Wasm` table, for a shaper in HarfBuzz that's experimental, in
no standard, and not there unless HarfBuzz is built with it.  For this exercise that would be cheating.

## Before this

My talk of 2015 has a Turing machine written in `GSUB` rules, one machine at a
time, that never stops.  This font reads the machine from the text, stops when it
does, and runs in HarfBuzz as it is.

The [Addition Font](https://litherum.blogspot.com/2019/03/addition-font.html) of
2019, known as "[Proving the Turing Completeness of Fonts][hn]", makes the case
that `GSUB` has what it takes.  What it shows is a font that adds two numbers, in
a HarfBuzz with its limit on depth taken out, and adding takes much less than a Turing
machine.

[hn]: https://news.ycombinator.com/item?id=19358255

## The code

It's Python, and writes the tables with [fontTools](https://github.com/fonttools/fonttools).

| | |
|---|---|
| `machine.py` | the Turing machine, as `GSUB` rules: the one to read |
| `glyphs.py`  | the glyphs it works with, and how the line looks as it runs |
| `layout.py`  | a small vocabulary to write `GSUB` rules in |
| `tiles.py`   | the drawings and colours of the tape |
| `aat_machine.py` | the simulator, as `morx` state machines |
| `aat_glyphs.py`  | the glyphs that one works with |
| `morx.py`    | writes a `morx` table |
| `build.py`   | puts it all in PT Mono, and saves the fonts in `dist/` |
| `sim.py`     | the same machine in plain Python, for the tests |
| `universal.py` | a small universal machine to type, and programs for its tape |
| `life.py`    | Conway's Game of Life as a machine to type, with a glider |
| `snake.py`   | Snake, the game, as a machine to type, with the moves on its tape |

    python build.py [PTM55FT.ttf]            # needs fontTools, woff2_compress
    python test.py -n 600 hb-shape           # random machines, against sim.py
    python test-chrome.py                    # Chrome's pixels, against sim.py; needs Pillow

Tried in HarfBuzz 11.5 and 15.2, Chrome and Firefox, and in Safari, whose shaper
(Core Text) is another.  The tests are for HarfBuzz and Chrome only.

## License

The code is under the [MIT license](LICENSE).  The font is made from [PT Mono](https://fonts.google.com/specimen/PT+Mono)
by ParaType, and under its license, the [SIL Open Font License](OFL.txt).  PT Mono's name is reserved,
so this one has its own.

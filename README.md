# Two Ring

A universal Turing machine that is a font: type a Turing machine, and the
font runs it.  Try it: <https://behdad.org/two-ring/>

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:000000000000>00000!

Set in Two Ring, that line is a four-state Busy Beaver, and its tape as the
machine leaves it, 107 steps later.  Change the rules and it's another
machine.  It's all in the font's `GSUB` table, which HarfBuzz runs as it
shapes the text.

It's universal as the machine isn't in the font, but in the text.  It has
room for 26 states and 10 symbols, and there are [universal machines][small]
of 15 states and 2 symbols, or of 6 and 4, so a machine that's too big to type
can still be run, on the tape of one of those.

[What limits it](#what-limits-it) is not the font but the shaper: HarfBuzz, like
others, stops a font that asks for too much work, on purpose, so that none can
hang a program or use up its memory.

(The name: 2️⃣💍, from the talk [Universal Shaping][talk], IUC 39, 2015,
where `GSUB` was shown to be Turing complete.)

[small]: https://mural.maynoothuniversity.ie/id/eprint/12416/
[talk]: https://behdad.org/doc/universal-shaping-slides.pdf

## What to type

- **Rules**, as the Busy Beaver people write them: `1RB` is write 1, move
  right, go on in state B.  A state is its rule for each symbol, 0 first;
  `_` goes between states.  It starts in A.  A state with no rules of its own
  stops the machine, as does a rule `---`.
- **`:`**, then the tape, 0 to 9, blank (0) as far as it has to go; a `>`
  goes before the cell to start on.
- **The clock:** each `.` at the end is one step.  `!` runs till the machine
  stops, or for 512 steps, or till it has used 48 cells past the tape typed.

## How it works

1. Each typed rule is tagged with the state and symbol it's for.
2. The colon puts in the head and two stacks: the tape left of the head,
   nearest cell first, and the tape right of it.  A move is a push on one
   and a pop off the other, so all of a step starts at the head.
3. A step looks back from the head for its rule.  All that's typed is marks,
   and there's a lookup for each state and symbol whose mark filtering set
   has only that rule's glyphs, so it sees no other.  They share a subtable.
4. The loop is a lookup that calls the one below it twice, and so on down: up
   to 65,536 steps, though each is only taken while the head hasn't stopped.
   (A lookup calling itself would do, but HarfBuzz nests 64 deep at most.)
   The dots are used up on the way, 16 at a time.
5. The left stack is put back in order, and all of it turned into tiles.

## What limits it

The shaper does, on purpose.  A font can come from anywhere, and a web page
brings its own, so shapers guard against those that would keep them busy for
ever (denial of service) or use up the memory.  In HarfBuzz:

- **Lookups nest 64 deep at most.**  Hence the doubling.
- **A rule is given up on once the lookups nested in it have added some 64
  glyphs,** and the outermost one of a loop adds up every step.  So the line
  must not grow as the loop runs: a dot is deleted for each step, and with `!`
  a new cell uses up one of 48 glyphs put there for it.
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

(The font's own doublings end at 65,536 steps and 16,384 cells.)

## Before this

The talk of 2015 has a Turing machine written in `GSUB` rules, one machine at a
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
| `machine.py` | the Turing machine, as GSUB rules: the one to read |
| `glyphs.py`  | the glyphs it works with, and how the line looks as it runs |
| `layout.py`  | a small vocabulary to write GSUB rules in |
| `tiles.py`   | the drawings and colours of the tape |
| `build.py`   | puts it all in PT Mono, and saves the font in `dist/` |
| `sim.py`     | the same machine in plain Python, for the tests |

    python build.py [PTM55FT.ttf]            # needs fontTools, woff2_compress
    python test.py -n 600 hb-shape           # random machines, against sim.py
    python test-chrome.py                    # Chrome's pixels, against sim.py; needs Pillow

Tried in HarfBuzz 11.5 and 15.2, Chrome and Firefox.  Not in Safari, whose shaper
(CoreText) is another.

## License

The code is under the [MIT license](LICENSE).  The font is made from [PT Mono](https://fonts.google.com/specimen/PT+Mono)
and under its license, the [SIL Open Font License](OFL.txt).

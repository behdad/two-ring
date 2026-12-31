# Two Ring

A font that runs the Turing machine you type: <https://behdad.org/two-ring/>

    1RB1LB_1LA0LC_1RZ1LD_1RD0RA:000000000000>00000!

Set in Two Ring, that line is a four-state Busy Beaver, its tape, and the
tape as the machine leaves it, 107 steps later.  Change the rules and it's
another machine.  It's all in the font's `GSUB` table, which HarfBuzz runs
as it shapes the text.

(The name: 2️⃣💍, from the talk [Universal Slides][talk], IUC 39, 2015,
where `GSUB` was shown to be Turing complete.)

[talk]: https://behdad.org/doc/universal-shaping-slides.pdf

## What to type

- **Rules**, as the Busy Beaver people write them: `1RB` is write 1, move
  right, go on in state B.  A state is its rule for each symbol, 0 first;
  `_` goes between states.  Up to 26 states and 10 symbols.  A state with no
  rules of its own stops the machine, as does a rule `---`.
  (There are universal machines smaller than that, of [15 states and 2
  symbols, or 6 and 4](https://mural.maynoothuniversity.ie/id/eprint/12416/).)
- **`:`**, then the tape, 0 to 9, blank (0) as far as it has to go; a `>`
  goes before the cell to start on.
- **The clock:** each `.` at the end is one step.  `!` runs till the machine
  stops, or for 512 steps, or till it has used 64 cells past the tape typed.

## How it works

1. Each typed rule is tagged with the state and symbol it's for.
2. The colon puts in the head and two stacks: the tape left of the head,
   nearest cell first, and the tape right of it.  A move is a push on one
   and a pop off the other, so all of a step starts at the head.
3. A step looks back from the head for its rule.  All that's typed is marks,
   and there's a lookup for each state and symbol whose mark filtering set
   has only that rule's glyphs, so it sees no other.  They share a subtable.
4. The loop is a lookup that calls the one below it twice, sixteen deep: up
   to 65,536 steps, though each is only taken while the head hasn't stopped.
   (A lookup calling itself would do, but HarfBuzz nests 64 deep at most.)
5. The left stack is put back in order, and all of it turned into tiles.

The line must not grow as the loop runs: HarfBuzz gives up on a rule once
the lookups nested in it have added some 64 glyphs, and the outermost adds up
every step.  So a step deletes its dot's tick, and with `!` a new cell uses
up one of 64 put there for it.

HarfBuzz allows so many operations for each character of the text, so a
machine that needs very many steps over a long tape runs out, and draws
nonsense.  Dots bring their own allowance: type those rather than `!`.

## Build and test

    python build.py [PTM55FT.ttf]            # needs fontTools; dist/
    python test.py 600 hb-shape              # random machines, against sim.py
    python test-chrome.py                    # Chrome's pixels, against sim.py

Tried in HarfBuzz 11.5 and 15.2, Chrome and Firefox.  Not in Safari, whose shaper
(CoreText) is another.

## License

The code is under the [MIT license](LICENSE).  The font is made from [PT Mono](https://fonts.google.com/specimen/PT+Mono)
and under its license, the [SIL Open Font License](OFL.txt).

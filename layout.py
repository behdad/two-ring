"""A small vocabulary to write GSUB rules in, on top of fontTools.

    layout = Layout(glyph_order, marks)
    swap = layout.replace({"a": "b"})
    layout.run(layout.rules(Rule([{"a"}], do=[(0, swap)], after=[{"c"}])))      # a before c turns into b

replace, expand, join and rules each make a lookup, and return its number.  A lookup does nothing by itself: it's
run on the whole line of text, in the order of the calls to run(), or by the rule of another lookup, at one place.
"""
from collections import namedtuple

from fontTools.otlLib.builder import buildLigatureSubstSubtable
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables

SINGLE, MULTIPLE, LIGATURE, CHAINING_CONTEXT = 1, 2, 4, 6      # lookup types
IGNORE_MARKS, USE_MARK_FILTERING_SET = 0x08, 0x10              # lookup flags


class Rule(namedtuple("Rule", "match do before after")):
    """Where the glyphs of match are, with those of before and after around them, do lookups, in order.

    match, before and after are lists with a set of glyphs for each place, in the order of the text.
    do is a list of (place in match, lookup).  A lookup that makes one glyph two, or two one, moves the places after it.
    """
    def __new__(cls, match, do=(), before=(), after=()):
        return super().__new__(cls, match, do, before, after)


class Layout:
    def __init__(self, glyph_order, marks):
        self.glyph_order = glyph_order
        self.glyph_id = {glyph: i for i, glyph in enumerate(glyph_order)}
        self.marks = set(marks)
        self.lookups = []
        self.passes = []            # the numbers of those run on the whole line
        self.mark_sets = []

    # ---- Lookups

    def replace(self, mapping):
        """One glyph by another: {glyph: glyph}."""
        subtable = otTables.SingleSubst()
        subtable.mapping = mapping
        return self._add(SINGLE, subtable)

    def expand(self, mapping):
        """One glyph by several, or by none: {glyph: [glyph, ...]}."""
        subtable = otTables.MultipleSubst()
        subtable.mapping = mapping
        return self._add(MULTIPLE, subtable)

    def join(self, mapping):
        """Several glyphs by one: {(glyph, ...): glyph}."""
        return self._add(LIGATURE, buildLigatureSubstSubtable(mapping))

    def rules(self, *rules, skip_marks=False, see_only=None):
        """The first of the rules that matches.

        With skip_marks, marks are passed over in matching, as if they weren't there; with see_only, all marks are
        but these.
        """
        return self._add(CHAINING_CONTEXT, *map(self._rule, rules), skip_marks=skip_marks, see_only=see_only)

    def class_rules(self, rules, match_classes, before_classes=(), otherwise=None, skip_marks=False):
        """The same as rules(), in a form that's small and fast for many of them (ChainContextSubst format 2).

        Every set in the rules' match and before has to be one of these classes, which don't overlap.  Where none of
        them matches, there can be another rule for it, otherwise.

        It's fast as it finds the glyphs to match once, for all of the rules, where rules() does for each.
        """
        subtables = [self.class_subtable(rules, match_classes, before_classes)]
        if otherwise:
            subtables.append(self._rule(otherwise))
        return self._add(CHAINING_CONTEXT, *subtables, skip_marks=skip_marks)

    def loop(self, body, times_log2, at, after_half=None):
        """Run body up to 2 ** times_log2 times, at one of these glyphs, while it is one of them.

        Each lookup runs the one before it twice.  One that runs itself would be simpler, but HarfBuzz nests lookups
        64 deep at most; this way 16 deep is 65,536 times.  Once body has made the glyph another, none of them match,
        and it's over at once.

        after_half(times) is a lookup for between the two halves, when so many times are still to come.  So if body has
        ended it by then, those are the times that it won't be run.
        """
        for so_far in range(times_log2):
            between = [(0, after_half(2 ** so_far))] if after_half else []
            body = self.rules(Rule([at], do=[(0, body), *between, (0, body)]))
        return body

    def forever(self, body, times_log2, at):
        """Run body for as long as there's one of these glyphs.  Nothing here puts an end to it but body.

        This is a lookup that runs body, and then itself.  HarfBuzz as it is would allow that some 60 times, so it's not
        body but a block of 2 ** times_log2 of it each time, by doubling.
        """
        block = self.loop(body, times_log2, at)
        itself = len(self.lookups)
        added = self.rules(Rule([at], do=[(0, block), (0, itself)]))
        assert added == itself
        return itself

    def run(self, lookup):
        """Run a lookup on the whole line, after those run() before."""
        self.passes.append(lookup)

    # ---- How they're put in otTables

    def _add(self, lookup_type, *subtables, skip_marks=False, see_only=None):
        lookup = otTables.Lookup()
        lookup.LookupType = lookup_type
        lookup.LookupFlag = IGNORE_MARKS if skip_marks else 0
        lookup.SubTable = list(subtables)
        lookup.SubTableCount = len(subtables)
        if see_only is not None:
            glyphs = self._sorted(see_only)
            if glyphs not in self.mark_sets:
                self.mark_sets.append(glyphs)
            lookup.LookupFlag |= USE_MARK_FILTERING_SET
            lookup.MarkFilteringSet = self.mark_sets.index(glyphs)
        self.lookups.append(lookup)
        return len(self.lookups) - 1

    def _rule(self, rule):
        """A rule as a subtable of its own; or a subtable, as it is."""
        if not isinstance(rule, Rule):
            return rule
        subtable = otTables.ChainContextSubst()
        subtable.Format = 3
        subtable.BacktrackCoverage = [self._coverage(glyphs) for glyphs in reversed(rule.before)]
        subtable.InputCoverage = [self._coverage(glyphs) for glyphs in rule.match]
        subtable.LookAheadCoverage = [self._coverage(glyphs) for glyphs in rule.after]
        subtable.BacktrackGlyphCount = len(rule.before)
        subtable.InputGlyphCount = len(rule.match)
        subtable.LookAheadGlyphCount = len(rule.after)
        self._set_actions(subtable, rule)
        return subtable

    def class_subtable(self, rules, match_classes, before_classes=()):
        """The subtable of class_rules(), for lookups to share: as a rule of rules()."""
        match_classes, before_classes = list(map(frozenset, match_classes)), list(map(frozenset, before_classes))
        match_number = {glyphs: i for i, glyphs in enumerate(match_classes, 1)}
        before_number = {glyphs: i for i, glyphs in enumerate(before_classes, 1)}

        rules_by_first = {}
        for rule in rules:
            compiled = otTables.ChainSubClassRule()
            first, *rest = [match_number[frozenset(glyphs)] for glyphs in rule.match]
            compiled.Backtrack = [before_number[frozenset(glyphs)] for glyphs in reversed(rule.before)]
            compiled.Input = rest
            compiled.LookAhead = []
            compiled.BacktrackGlyphCount = len(rule.before)
            compiled.InputGlyphCount = len(rule.match)
            compiled.LookAheadGlyphCount = 0
            self._set_actions(compiled, rule)
            rules_by_first.setdefault(first, []).append(compiled)

        subtable = otTables.ChainContextSubst()
        subtable.Format = 2
        subtable.Coverage = self._coverage(set().union(*(rule.match[0] for rule in rules)))
        subtable.BacktrackClassDef = self._class_def(before_classes)
        subtable.InputClassDef = self._class_def(match_classes)
        subtable.LookAheadClassDef = self._class_def([])
        subtable.ChainSubClassSet = []
        for number in range(max(rules_by_first) + 1):
            rule_set = None
            if number in rules_by_first:
                rule_set = otTables.ChainSubClassSet()
                rule_set.ChainSubClassRule = rules_by_first[number]
                rule_set.ChainSubClassRuleCount = len(rules_by_first[number])
            subtable.ChainSubClassSet.append(rule_set)
        subtable.ChainSubClassSetCount = len(subtable.ChainSubClassSet)
        return subtable

    def _set_actions(self, compiled, rule):
        compiled.SubstLookupRecord = []
        for place, lookup in rule.do:
            record = otTables.SubstLookupRecord()
            record.SequenceIndex, record.LookupListIndex = place, lookup
            compiled.SubstLookupRecord.append(record)
        compiled.SubstCount = len(compiled.SubstLookupRecord)

    def _sorted(self, glyphs):
        return sorted(set(glyphs), key=self.glyph_id.__getitem__)

    def _coverage(self, glyphs):
        coverage = otTables.Coverage()
        coverage.glyphs = self._sorted(glyphs)
        return coverage

    def _class_def(self, classes):
        class_def = otTables.ClassDef()
        class_def.classDefs = {glyph: number for number, glyphs in enumerate(classes, 1) for glyph in glyphs}
        return class_def

    # ---- Tables

    def gsub(self):
        """The GSUB table, of one feature: ccmp, which is always on."""
        # A feature's lookups run in the order of their numbers, whatever order it lists them in.  So the passes go
        # first, in theirs, and then all the lookups again, for rules to run.
        shift = len(self.passes)
        moved = set()
        for lookup in self.lookups:
            for subtable in lookup.SubTable:
                if id(subtable) not in moved:                   # (some are shared)
                    moved.add(id(subtable))
                    for record in self._records(subtable):
                        record.LookupListIndex += shift
        lookups = [self.lookups[number] for number in self.passes] + self.lookups

        table = newTable("GSUB")
        gsub = table.table = otTables.GSUB()
        gsub.Version = 0x00010000
        gsub.LookupList = otTables.LookupList()
        gsub.LookupList.Lookup = lookups
        gsub.LookupList.LookupCount = len(lookups)

        feature = otTables.FeatureRecord()
        feature.FeatureTag = "ccmp"
        feature.Feature = otTables.Feature()
        feature.Feature.FeatureParams = None
        feature.Feature.LookupListIndex = list(range(shift))
        feature.Feature.LookupCount = shift
        gsub.FeatureList = otTables.FeatureList()
        gsub.FeatureList.FeatureRecord = [feature]
        gsub.FeatureList.FeatureCount = 1

        gsub.ScriptList = otTables.ScriptList()
        gsub.ScriptList.ScriptRecord = [self._script("DFLT"), self._script("latn")]
        gsub.ScriptList.ScriptCount = 2
        return table

    @staticmethod
    def _records(subtable):
        """All the "do" of a contextual subtable."""
        yield from getattr(subtable, "SubstLookupRecord", None) or []
        for rule_set in getattr(subtable, "ChainSubClassSet", None) or []:
            for rule in rule_set.ChainSubClassRule if rule_set else []:
                yield from rule.SubstLookupRecord

    @staticmethod
    def _script(tag):
        record = otTables.ScriptRecord()
        record.ScriptTag = tag
        record.Script = otTables.Script()
        record.Script.LangSysRecord = []
        record.Script.LangSysCount = 0
        language = record.Script.DefaultLangSys = otTables.DefaultLangSys()
        language.LookupOrder = None
        language.ReqFeatureIndex = 0xFFFF
        language.FeatureIndex = [0]
        language.FeatureCount = 1
        return record

    def gdef(self):
        """The GDEF table: which glyphs are marks, and the sets of them for see_only."""
        table = newTable("GDEF")
        gdef = table.table = otTables.GDEF()
        gdef.Version = 0x00010002
        gdef.GlyphClassDef = otTables.GlyphClassDef()
        gdef.GlyphClassDef.classDefs = {glyph: 3 if glyph in self.marks else 1 for glyph in self.glyph_order[1:]}
        gdef.AttachList = gdef.LigCaretList = gdef.MarkAttachClassDef = None
        gdef.MarkGlyphSetsDef = otTables.MarkGlyphSetsDef()
        gdef.MarkGlyphSetsDef.MarkSetTableFormat = 1
        gdef.MarkGlyphSetsDef.Coverage = [self._coverage(glyphs) for glyphs in self.mark_sets]
        gdef.MarkGlyphSetsDef.MarkSetCount = len(self.mark_sets)
        return table

#!/usr/bin/env python3
"""Prove that a reorganised contract lost no sentence.

    python3 contract-no-loss.py OLD NEW [PAGE ...] [--dropped FILE] [--min-words N]

OLD is the contract before the change (for example `git show main:CLAUDE.md > old.md`). NEW is the
contract after. Each PAGE is a file a rule may have moved to; NEW must name it (its path or file name
appears in NEW), or the page is refused: a rule on a page the contract never points at is lost.

Every sentence of OLD must appear word for word in NEW or in a PAGE. Whitespace, line wrapping, list
markers, quote markers and table bars are ignored; nothing else is. Headings are not checked.

--dropped FILE lists sentences removed on purpose, one per line as `sentence  # why`. A line with no
reason is refused, and so is a line that matches nothing in OLD.
--min-words N (default 3) skips fragments shorter than N words (table labels, "Yes.").

Exit 0: nothing lost. Exit 1: sentences missing (each printed with its line in OLD). Exit 2: bad use.
The last line is `RESULT: ...`.

What this does not prove: that a moved rule is still read. A rule on a page an agent must choose to
open is weaker than one it is handed. It also cannot tell a rule from a story, and it does not notice
a sentence whose meaning changed because the words around it did. Keep OLD as a saved copy and run
this from a test, so a later edit that drops a sentence fails.
"""
import re
import sys

LEAD = re.compile(r"^\s*(?:>\s*)*(?:[-*+]\s+|\d+[.)]\s+)?")
SPLIT = re.compile(r"(?<=[.!?])[\"')\]*_`]*\s+(?=[\"'(\[*_`]*[A-Z0-9<])")


def norm(text):
    return re.sub(r"\s+", " ", text.replace("|", " ")).strip()


def blocks(text):
    """Yield (first line number, text) for each paragraph, list item or table row; skip headings,
    code fences' markers, rules and table separator rows."""
    cur, start, fenced = [], 0, False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line.lstrip().startswith("```"):
            fenced = not fenced
            if cur:
                yield start, " ".join(cur)
                cur = []
            continue
        stripped = line.strip()
        blank = not stripped
        heading = not fenced and stripped.startswith("#")
        rule = not fenced and re.fullmatch(r"[-*_=|:\s]{3,}", stripped or "x") is not None
        new_item = not fenced and re.match(r"^\s*(?:>\s*)*(?:[-*+]\s+|\d+[.)]\s+)", line) is not None
        table = not fenced and stripped.startswith("|")
        if blank or heading or rule or new_item or table or fenced:
            if cur:
                yield start, " ".join(cur)
                cur = []
        if blank or heading or rule:
            continue
        if fenced or table:
            yield n, LEAD.sub("", line) if not fenced else line
            continue
        if not cur:
            start = n
        cur.append(LEAD.sub("", line) if new_item or not cur else re.sub(r"^\s*(?:>\s*)*", "", line))
    if cur:
        yield start, " ".join(cur)


def sentences(text, min_words):
    for n, block in blocks(text):
        for cell in (block.split("|") if "|" in block else [block]):
            for s in SPLIT.split(norm(cell)):
                s = s.strip()
                if len(re.findall(r"\w+", s)) >= min_words:
                    yield n, s


def corpus(text):
    return norm(" ".join(b for _, b in blocks(text)))


def main(argv):
    args, dropped_file, min_words = [], None, 3
    it = iter(argv)
    for a in it:
        if a == "--dropped":
            dropped_file = next(it, None)
        elif a == "--min-words":
            try:
                min_words = int(next(it, ""))
            except ValueError:
                min_words = 0
        elif a.startswith("-"):
            args = []
            break
        else:
            args.append(a)
    if len(args) < 2 or min_words < 1 or (dropped_file is None and "--dropped" in argv):
        print(__doc__.strip().split("\n\n")[1].strip())
        print("RESULT: not run (usage)")
        return 2
    try:
        old, new = (open(p, encoding="utf-8").read() for p in args[:2])
        pages = [(p, open(p, encoding="utf-8").read()) for p in args[2:]]
        dropped_lines = open(dropped_file, encoding="utf-8").read().splitlines() if dropped_file else []
    except OSError as e:
        print("cannot read: %s" % e)
        print("RESULT: not run (a file could not be read)")
        return 2

    for p, _ in pages:
        name = p.replace("\\", "/")
        if name not in new and name.rsplit("/", 1)[-1] not in new:
            print("%s is not named anywhere in %s: a rule moved there is one no reader is sent to." % (p, args[1]))
            print("RESULT: not run (a page the new contract does not name)")
            return 2

    old_sents = list(sentences(old, min_words))
    old_set = {s for _, s in old_sents}
    dropped = set()
    for i, line in enumerate(dropped_lines, 1):
        if not line.strip():
            continue
        sent, _, why = line.partition("  # ")
        sent = norm(LEAD.sub("", sent))
        if not why.strip():
            print("%s line %d has no reason (`sentence  # why`)." % (dropped_file, i))
            print("RESULT: not run (a dropped sentence without a reason)")
            return 2
        if sent not in old_set:
            print("%s line %d matches no sentence in %s: %s" % (dropped_file, i, args[0], sent[:80]))
            print("RESULT: not run (a dropped sentence that is not in the old contract)")
            return 2
        dropped.add(sent)

    where = [(args[1], corpus(new))] + [(p, corpus(t)) for p, t in pages]
    kept = moved = 0
    missing = []
    for n, s in old_sents:
        if s in dropped:
            continue
        if s in where[0][1]:
            kept += 1
        elif any(s in c for _, c in where[1:]):
            moved += 1
        else:
            missing.append((n, s))
    for n, s in missing:
        print("LOST  %s:%d  %s" % (args[0], n, s))
    summary = "%d sentences checked: %d kept, %d moved to a named page, %d dropped with a reason, %d lost" % (
        len(old_sents), kept, moved, len(dropped), len(missing))
    if missing:
        print("RESULT: FAIL (%s)" % summary)
        return 1
    print("RESULT: nothing lost (%s). Not proved: that a moved rule is still read." % summary)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

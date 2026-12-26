#!/usr/bin/env python3
"""INDICATORS — the key-indicator tool of the Ego · Boundaries ·
Empathy edition. NEW code, built for this edition.

WHAT IT DOES: reads the wearer's own journal (JSONL: one entry
per line, {"date": ..., "text": ..., "marks": [...]}) and
surfaces the wearer's repeated NEGATIVE KEY WORDS — the words
that appear across at least `threshold` separate entries —
with counts and quoted contexts. A surfaced word is a
CANDIDATE indicator. It becomes BOTTLENECK-CLASS only when
the wearer marks it so in their own entries ("blocks:<word>");
a word the wearer marks "habit:<word>" reads HABIT-ONLY.
The tool places nothing on a spectrum by itself: a placement
stands only where the wearer recorded one ("spectrum:left" /
"spectrum:middle" / "spectrum:right" in a mark), else the
report prints UNPLACED. It renders no verdict on anyone's
worth — a stuck point is a location, not a sentence.

THE DESIGN LAW: this tool reads the wearer's own words only.
A journal file must declare whose it is (a first-line record
{"journal_of": "<name>"}), and the declaration must match the
--wearer name (or the person.name in wearer-config.json).
Any other file is REFUSED, with the reason stated: someone
else's words are not material for this instrument, because
understanding starts with your own code. Lines inside an
entry that quote another person (marked in the entry text
with a leading "> " per line) are context, never counted.

Usage:
  indicators.py analyze <journal.jsonl> --wearer "<name>"
                  [--config wearer-config.json] [--threshold N]
Exit 0 = report printed · 2 = refused · 1 = usage/io error.
"""
import json
import re
import sys
from collections import defaultdict

NEGATIVE_WORDS = {
    "afraid", "always", "angry", "ashamed", "blame", "blamed",
    "broken", "can't", "cannot", "coward", "cruel", "despise",
    "disgusting", "embarrassed", "enraged", "fail", "failed",
    "failure", "fake", "fear", "feared", "furious", "guilt",
    "guilty", "hate", "hated", "hatred", "hopeless", "humiliated",
    "idiot", "impossible", "inferior", "jealous", "lazy", "liar",
    "loser", "lying", "never", "pathetic", "rage", "regret",
    "resent", "resented", "ridiculous", "shame", "shamed",
    "stuck", "stupid", "suffocating", "trapped", "ugly",
    "unfair", "unwanted", "useless", "victim", "weak",
    "worthless", "worse", "worst",
}

WORD = re.compile(r"[a-z']+")


def load_config(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_journal(path):
    """Return (journal_of, entries). Raises ValueError on a
    malformed file."""
    entries = []
    journal_of = None
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"line {lineno} is not JSON")
            if "journal_of" in rec:
                journal_of = rec["journal_of"]
                continue
            if "text" not in rec:
                raise ValueError(f"line {lineno} has no text field")
            entries.append(rec)
    return journal_of, entries


def own_words(text):
    """Strip quoted-other lines (leading '> ') — context,
    never counted."""
    return "\n".join(l for l in text.splitlines()
                     if not l.lstrip().startswith(">"))


def analyze(entries, threshold, extra_words=()):
    lexicon = NEGATIVE_WORDS | {w.lower() for w in extra_words}
    per_word_entries = defaultdict(set)
    per_word_count = defaultdict(int)
    contexts = defaultdict(list)
    blocks = set()
    habits = set()
    spectra = {}
    for idx, entry in enumerate(entries):
        text = own_words(entry.get("text", ""))
        words = WORD.findall(text.lower())
        for w in words:
            if w in lexicon:
                per_word_entries[w].add(idx)
                per_word_count[w] += 1
        for w in lexicon:
            if w in words and len(contexts[w]) < 2:
                for sent in re.split(r"(?<=[.!?])\s+", text.replace("\n", " ")):
                    if w in WORD.findall(sent.lower()):
                        contexts[w].append(sent.strip())
                        break
        for mark in entry.get("marks", []):
            if mark.startswith("blocks:"):
                blocks.add(mark.split(":", 1)[1].lower())
            elif mark.startswith("habit:"):
                habits.add(mark.split(":", 1)[1].lower())
            elif mark.startswith("spectrum:"):
                parts = mark.split(":")
                if len(parts) == 3:
                    spectra[parts[2].lower()] = parts[1].lower()
    out = []
    for w in sorted(per_word_entries):
        n_entries = len(per_word_entries[w])
        if n_entries < threshold:
            continue
        if w in habits:
            cls = "HABIT-ONLY (marked by you)"
        elif w in blocks:
            cls = "BOTTLENECK-CLASS (marked by you)"
        else:
            cls = "CANDIDATE"
        out.append({
            "word": w,
            "entries": n_entries,
            "total": per_word_count[w],
            "class": cls,
            "spectrum": spectra.get(w, "UNPLACED"),
            "contexts": contexts[w],
        })
    return out


def main(argv):
    if len(argv) < 3 or argv[1] != "analyze":
        print("usage: indicators.py analyze <journal.jsonl> "
              "--wearer \"<name>\" [--config PATH] [--threshold N]")
        return 1
    path = argv[2]
    wearer = None
    config_path = None
    threshold = None
    i = 3
    while i < len(argv):
        if argv[i] == "--wearer" and i + 1 < len(argv):
            wearer = argv[i + 1]; i += 2
        elif argv[i] == "--config" and i + 1 < len(argv):
            config_path = argv[i + 1]; i += 2
        elif argv[i] == "--threshold" and i + 1 < len(argv):
            threshold = int(argv[i + 1]); i += 2
        else:
            print(f"unknown argument: {argv[i]}")
            return 1
    try:
        config = load_config(config_path)
    except Exception as e:
        print(f"REFUSED — config unreadable: {e}")
        return 2
    if wearer is None:
        wearer = (config.get("person") or {}).get("name")
    if threshold is None:
        threshold = (config.get("indicators") or {}).get(
            "repeat_threshold_entries", 3)
    extra = (config.get("indicators") or {}).get(
        "extra_negative_words", [])
    try:
        journal_of, entries = read_journal(path)
    except Exception as e:
        print(f"REFUSED — journal unreadable: {e}")
        return 2
    if journal_of is None:
        print("REFUSED — this journal declares no owner. The tool "
              "reads the wearer's own words only: a journal must "
              "open with {\"journal_of\": \"<your name>\"}.")
        return 2
    if wearer is None or journal_of.strip().lower() != wearer.strip().lower():
        print(f"REFUSED — this journal is declared as "
              f"{journal_of!r}, not the wearer's own. This tool "
              f"reads your own words only, by design: someone "
              f"else's text is not material for your indicators, "
              f"because understanding starts with your own code.")
        return 2
    results = analyze(entries, threshold, extra)
    print(f"INDICATORS — journal of {journal_of} · "
          f"{len(entries)} entries · threshold {threshold} entries")
    if not results:
        print("No negative key word repeats across enough "
              "entries to surface. That is a reading too: "
              "nothing is named, and nothing is invented.")
        return 0
    for r in results:
        print(f"\n{r['word']} — in {r['entries']} entries, "
              f"{r['total']} times · {r['class']} · "
              f"spectrum: {r['spectrum']}")
        for c in r["contexts"]:
            print(f"  in your words: \"{c}\"")
    print("\nA surfaced word is a candidate, not a conclusion. "
          "You mark what blocks; you place it; the tool only "
          "counts what you wrote.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

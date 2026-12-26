#!/usr/bin/env python3
"""Suite for indicators.py — the Ego · Boundaries · Empathy
edition's indicator tool. Proves: repetition surfaces a word ·
a single appearance does not · bottleneck class comes only
from the wearer's own mark · habit mark reads HABIT-ONLY ·
quoted-other lines are never counted · another person's
journal is REFUSED · an undeclared journal is REFUSED ·
spectrum stands UNPLACED unless the wearer placed it."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "indicators.py")


def journal(rows):
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    with os.fdopen(fd, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    return path


def run(path, wearer):
    return subprocess.run(
        [sys.executable, TOOL, "analyze", path,
         "--wearer", wearer],
        capture_output=True, text=True)


class IndicatorsTest(unittest.TestCase):

    def test_repeated_word_surfaces_as_candidate(self):
        p = journal([
            {"journal_of": "Sam"},
            {"date": "d1", "text": "I feel stuck here.", "marks": []},
            {"date": "d2", "text": "Stuck again today.", "marks": []},
            {"date": "d3", "text": "Still stuck, honestly.", "marks": []},
        ])
        r = run(p, "Sam")
        self.assertEqual(r.returncode, 0)
        self.assertIn("stuck", r.stdout)
        self.assertIn("CANDIDATE", r.stdout)
        self.assertIn("UNPLACED", r.stdout)

    def test_single_appearance_does_not_surface(self):
        p = journal([
            {"journal_of": "Sam"},
            {"date": "d1", "text": "I feel stuck here.", "marks": []},
            {"date": "d2", "text": "A fine day, all told.", "marks": []},
            {"date": "d3", "text": "Another fine day.", "marks": []},
        ])
        r = run(p, "Sam")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("CANDIDATE", r.stdout)

    def test_bottleneck_class_only_from_wearer_mark(self):
        p = journal([
            {"journal_of": "Sam"},
            {"date": "d1", "text": "Trapped at this desk.", "marks": []},
            {"date": "d2", "text": "Trapped in this meeting.", "marks": []},
            {"date": "d3", "text": "Trapped and quiet.",
             "marks": ["blocks:trapped", "spectrum:right:trapped"]},
        ])
        r = run(p, "Sam")
        self.assertIn("BOTTLENECK-CLASS", r.stdout)
        self.assertIn("spectrum: right", r.stdout)

    def test_habit_mark_reads_habit_only(self):
        p = journal([
            {"journal_of": "Sam"},
            {"date": "d1", "text": "I never win these.", "marks": []},
            {"date": "d2", "text": "Never on time, me.", "marks": []},
            {"date": "d3", "text": "Never mind, going anyway.",
             "marks": ["habit:never"]},
        ])
        r = run(p, "Sam")
        self.assertIn("HABIT-ONLY", r.stdout)

    def test_quoted_other_lines_never_counted(self):
        p = journal([
            {"journal_of": "Sam"},
            {"date": "d1", "text": "A calm day.\n> You are hopeless and weak.", "marks": []},
            {"date": "d2", "text": "Another calm day.\n> Hopeless, honestly weak.", "marks": []},
            {"date": "d3", "text": "Calm again.\n> Weak and hopeless, you.", "marks": []},
        ])
        r = run(p, "Sam")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("hopeless", r.stdout)
        self.assertNotIn("weak", r.stdout)

    def test_other_persons_journal_refused(self):
        p = journal([
            {"journal_of": "Someone Else"},
            {"date": "d1", "text": "I feel stuck.", "marks": []},
        ])
        r = run(p, "Sam")
        self.assertEqual(r.returncode, 2)
        self.assertIn("REFUSED", r.stdout)
        self.assertIn("your own words only", r.stdout)

    def test_undeclared_journal_refused(self):
        p = journal([
            {"date": "d1", "text": "I feel stuck.", "marks": []},
        ])
        r = run(p, "Sam")
        self.assertEqual(r.returncode, 2)
        self.assertIn("declares no owner", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)

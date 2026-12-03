"""P14 friction fixes from the p2-release-drift-pilot run: E114 word boundary, E115 formula scope, archive lint
scope, retained runs (E31), volatile git files in dataset hashes (E104) and owner rehash of a dataset."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402,F401

rosqa = rosctl.rosqa


class TestGenomicTriggerWordBoundary(unittest.TestCase):
    MSG = "genomic work must pin reference genome/annotation versions [E114]"

    def blocked(self, text):
        return any(self.MSG in b for b in rosqa.check_protocol_requirements(text)[0])

    def test_words_containing_sequenc_do_not_trigger(self):
        for text in ("As a consequence, older releases fail.", "Consequences are reported.",
                     "consequent pairs are compared", "the subsequence of releases"):
            self.assertFalse(self.blocked(text), text)

    def test_real_sequencing_still_triggers(self):
        for text in ("We sequenced 40 accessions.", "RNA sequencing of leaves", "Sequence reads were aligned."):
            self.assertTrue(self.blocked(text), text)


if __name__ == "__main__":
    unittest.main()

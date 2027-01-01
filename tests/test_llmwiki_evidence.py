"""Offline recovery and integrity tests for a vault with curated sources."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.llmwiki import snapshot


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.vault = self.root / 'vault'
        self.raw = self.vault / 'raw/note.md'
        self.raw.parent.mkdir(parents=True)
        self.raw.write_text('original')
        (self.raw.parent / 'dump.md').write_text('external')
        self.note = self.vault / 'library/review.md'
        self.note.parent.mkdir()
        self.note.write_text('[source](../raw/note.md)')
        self.data = dict(version=1, frozen={'raw/note.md':hashlib.sha256(b'original').hexdigest()},
                         required=['library/review.md'], links={'library/review.md':['raw/note.md']})
        self.manifest = self.vault / 'evidence.json'
        self.save()

    def save(self):
        self.manifest.write_text(json.dumps(self.data))

    def backup(self, label='first'):
        with patch.object(snapshot, '_free_bytes', return_value=100*snapshot.GB):
            return snapshot.run(self.vault, self.root/'home', self.root/'dest', keep=1, label=label)

    def test_only_named_sources_restore(self):
        out = self.backup() / 'vault'
        self.assertEqual((out/'raw/note.md').read_text(),'original')
        self.assertFalse((out/'raw/dump.md').exists())
        self.assertEqual((out/'library/review.md').read_bytes(), self.note.read_bytes())

    def test_drift_does_not_prune_previous_backup(self):
        old = self.backup()
        self.raw.write_text('modified')
        with self.assertRaisesRegex(ValueError,'digest'):
            self.backup('next')
        self.assertTrue(old.exists())

    def test_missing_required_file(self):
        self.note.unlink()
        with self.assertRaisesRegex(ValueError,'missing'):
            self.backup()

    def test_reject_escape(self):
        self.data['required'].append('../outside')
        self.save()
        with self.assertRaisesRegex(ValueError,'path'):
            self.backup()

    def test_reject_symlink(self):
        self.raw.unlink()
        self.raw.symlink_to(self.note)
        with self.assertRaisesRegex(ValueError,'path'):
            self.backup()

    def test_lost_citation(self):
        self.note.write_text('source removed')
        with self.assertRaisesRegex(ValueError,'citation'):
            self.backup()

    def test_failed_snapshot_preserves_last_good(self):
        old = self.backup()
        self.data['required'].append('index.md')
        (self.vault/'index.md').write_text('excluded')
        self.save()
        with self.assertRaisesRegex(ValueError,'missing'):
            self.backup('next')
        self.assertTrue(old.exists())

    def test_lost_manifest_stops_rotation(self):
        old = self.backup()
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, 'manifest'):
            self.backup('next')
        self.assertTrue(old.exists())

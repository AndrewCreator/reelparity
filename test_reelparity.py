import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import reelparity as rp


class Verification(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = [Path(temp.name, label).resolve() for label in ('card', 'ssd', 'nas')]
        self.name = 'DCIM/Клип 01.mov'
        for root in self.paths:
            (root / 'DCIM').mkdir(parents=True)
            (root / self.name).write_bytes(b'video')
        self.copy = self.paths[1] / self.name

    def test_match_and_extra(self):
        (self.paths[2] / 'notes').touch()
        report = rp.verify(self.paths)
        self.assertTrue(report['ok'])
        self.assertEqual(report['backups'][1]['extra'], ['notes'])

    def test_damage(self):
        for data, reason in [(b'Video', 'content'), (b'vid', 'size'), (None, 'missing')]:
            if data is None:
                self.copy.unlink()
            else:
                self.copy.write_bytes(data)
            report = rp.verify(self.paths)
            self.assertFalse(report['ok'])
            self.assertEqual(report['backups'][0]['issues'][0]['reason'], reason)
            self.assertEqual(report['backups'][1]['matched'], 1)

    def test_overlap(self):
        for path in [self.paths[0], self.paths[0] / 'DCIM']:
            with self.assertRaises(ValueError):
                rp.verify([self.paths[0], path])

    def test_empty(self):
        (self.paths[0] / self.name).unlink()
        with self.assertRaises(ValueError):
            rp.verify(self.paths)

    def test_link(self):
        self.copy.unlink()
        self.copy.symlink_to(self.paths[0] / self.name)
        with self.assertRaises(ValueError):
            rp.verify(self.paths)

    def test_hardlink(self):
        self.copy.unlink()
        os.link(self.paths[0] / self.name, self.copy)
        self.assertFalse(rp.verify(self.paths)['ok'])

    def test_change_after_read(self):
        digest = rp.digest
        def change(path, info):
            result = digest(path, info)
            if path == self.copy:
                self.copy.write_bytes(b'changed')
            return result
        with patch.object(rp, 'digest', change), self.assertRaises(ValueError):
            rp.verify(self.paths)

    def test_interruption_and_retry(self):
        with patch.object(rp, 'digest', side_effect=KeyboardInterrupt), \
                patch('sys.argv', ['rp', *map(str, self.paths)]):
            self.assertEqual(rp.main(), 130)
        self.assertTrue(rp.verify(self.paths)['ok'])

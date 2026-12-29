"""Synthetic export regressions. Never use a device or a real backup."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from wifi_migrate.core import normalize
from wifi_migrate.errors import MigrationError
from wifi_migrate.outputs import export_run
from wifi_migrate.pdf import export_pdf


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / 'result'
        self.rows = normalize([
            {'ssid': 'DEMO', 'password': 'SYNTHETIC-1', 'security_types': [2]},
            {'ssid': 'DEMO', 'password': 'SYNTHETIC-2', 'security_types': [2], 'hidden': True},
            {'ssid': 'DEMO-3', 'security_types': [6]},
        ])

    def export(self):
        return export_run(self.rows, self.run, 'a' * 64, 'synthetic')

    def test_manifest_and_inline_codes_match_actual_files(self):
        self.assertEqual(self.export()['qr_written'], 2)
        manifest = json.loads((self.run / 'manifest.json').read_text(encoding='utf-8'))
        actual = {p.relative_to(self.run).as_posix() for p in self.run.rglob('*') if p.is_file()}
        self.assertEqual({item['path'] for item in manifest}, actual - {'manifest.json'})
        for item in manifest:
            data = (self.run / item['path']).read_bytes()
            self.assertEqual(item['bytes'], len(data))
            self.assertEqual(item['sha256'], hashlib.sha256(data).hexdigest())
        page = (self.run / 'review.html').read_text(encoding='utf-8')
        self.assertNotIn('SYNTHETIC-', page)
        items = json.loads(re.search(r'const items=(.*), storageKey=', page).group(1))
        self.assertEqual(len(items), 3)
        for item, source in zip(items[:2], self.rows):
            self.assertEqual(item['hidden'], source['hidden'])
            self.assertEqual(base64.b64decode(item['image']),
                             (self.run / 'qr' / (source['id'] + '.png')).read_bytes())
        self.assertFalse(items[2]['image'])

    def test_missing_png_dependency_is_recoverable(self):
        with patch.dict('sys.modules', {'png': None}):
            result = self.export()
        self.assertEqual(result['qr_written'], 0)
        self.assertIn('pypng', result['qr_warning'])
        self.assertIn('qr_dependency_missing', (self.run / 'wifi.csv').read_text(encoding='utf-8-sig'))

    def test_bad_qr_payload_skips_only_affected_record(self):
        from wifi_migrate import outputs
        generate = outputs._qr_bytes

        def generated(data, *args):
            if 'SYNTHETIC-1' in data:
                raise ValueError('bad payload')
            return generate(data, *args)

        with patch.object(outputs, '_qr_bytes', side_effect=generated):
            result = self.export()
        self.assertEqual(result['qr_written'], 1)
        self.assertIn('qr_generation_failed', (self.run / 'wifi.csv').read_text(encoding='utf-8-sig'))
        self.assertTrue((self.run / 'networks.json').is_file())

    def test_io_failure_cannot_publish_partial_results(self):
        original = Path.open

        def failing(path, *args, **kwargs):
            if path.suffix == '.png':
                raise OSError('simulated write failure')
            return original(path, *args, **kwargs)

        with patch.object(Path, 'open', failing), self.assertRaises(OSError):
            self.export()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_invalid_filename_cannot_escape_staging_area(self):
        self.rows[0]['id'] = '../../outside'
        with self.assertRaises(MigrationError):
            self.export()
        self.assertEqual(list(self.root.iterdir()), [])

    @unittest.skipUnless(importlib.util.find_spec('reportlab'), 'optional PDF dependency')
    def test_pdf_subset_and_existing_output(self):
        self.export()
        target = self.root / 'nested' / 'demo.pdf'
        result = export_pdf(self.run, target, selected=(r['id'] for r in self.rows[1:]))
        self.assertEqual((result['qr_count'], result['pages']), (1, 1))
        content = target.read_bytes()
        self.assertTrue(content.startswith(b'%PDF-'))
        with self.assertRaises(MigrationError):
            export_pdf(self.run, target)
        self.assertEqual(content, target.read_bytes())

    @unittest.skipUnless(importlib.util.find_spec('reportlab'), 'optional PDF dependency')
    def test_pdf_save_failure_cleans_staged_data(self):
        self.export()
        target = self.root / 'demo.pdf'

        def fail(pdf):
            Path(pdf._filename).write_bytes(b'partial')
            raise OSError('simulated PDF failure')

        with patch('reportlab.pdfgen.canvas.Canvas.save', fail), self.assertRaises(OSError):
            export_pdf(self.run, target)
        self.assertEqual(list(self.root.iterdir()), [self.run])

    @unittest.skipUnless(importlib.util.find_spec('reportlab'), 'optional PDF dependency')
    def test_concurrent_pdf_creation_is_not_overwritten(self):
        self.export()
        target = self.root / 'demo.pdf'

        def race(pdf):
            Path(pdf._filename).write_bytes(b'generated')
            target.write_bytes(b'other file')

        with patch('reportlab.pdfgen.canvas.Canvas.save', race), self.assertRaises(MigrationError):
            export_pdf(self.run, target)
        self.assertEqual(target.read_bytes(), b'other file')

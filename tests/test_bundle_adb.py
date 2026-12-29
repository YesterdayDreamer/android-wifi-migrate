"""The local Windows preview includes only the reviewed ADB triplet when opted in."""
import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
spec = importlib.util.spec_from_file_location('build_windows', SCRIPTS / 'build_windows.py')
builder = importlib.util.module_from_spec(spec)
with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
    spec.loader.exec_module(builder)


class BundleAdbTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.app = self.root / '验收 Test' / builder.NAME
        self.app.mkdir(parents=True)
        self.source = self.root / '示例 sdk'
        self.source.mkdir()
        self.names = ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll')
        self.assertEqual(set(builder.ADB_HASHES), set(self.names))
        digests = {}
        for name in self.names:
            data = f'fake file {name}'.encode()
            (self.source/name).write_bytes(data)
            digests[name] = hashlib.sha256(data).hexdigest()
        # Never execute or ship fixture bytes. Only the tests override the reviewed hashes.
        pins = patch.dict(builder.ADB_HASHES, digests)
        pins.start()
        self.addCleanup(pins.stop)

    def test_opt_in_copies_only_three_files_and_checks_installed_bytes(self):
        (self.source/'private-note.txt').write_bytes(b'ignored')
        (self.source/'other').mkdir()
        (self.source/'other'/'adb.exe').write_bytes(b'ignored')
        builder.bundle_adb(self.source, self.app)
        target = self.app/'platform-tools'
        self.assertEqual({p.name for p in target.iterdir()}, set(self.names))
        for name in self.names:
            self.assertEqual((target/name).read_bytes(), (self.source/name).read_bytes())
        (target/'adb.exe').write_bytes(b'tampered')
        with self.assertRaises(ValueError):
            builder.verify_adb(target)

    def test_bad_input_is_rejected_before_any_copy(self):
        (self.source/'AdbWinApi.dll').write_bytes(b'unreviewed')
        with self.assertRaises(ValueError):
            builder.bundle_adb(self.source, self.app)
        self.assertFalse((self.app/'platform-tools').exists())
        (self.source/'AdbWinApi.dll').unlink()
        with self.assertRaises(ValueError):
            builder.bundle_adb(self.source, self.app)

    def test_links_are_not_accepted_even_if_bytes_match(self):
        target = self.source/'adb.exe'
        try:
            os.link(target, self.root/'linked.exe')
        except OSError:
            self.skipTest('Hard links unavailable')
        with self.assertRaises(ValueError):
            builder.bundle_adb(self.source, self.app)

    def test_directory_links_rejected(self):
        link = self.root/'link'
        try:
            link.symlink_to(self.source, target_is_directory=True)
        except OSError:
            self.skipTest('Directory symlinks unavailable')
        with self.assertRaises(ValueError):
            builder.bundle_adb(link, self.app)

    def test_smoke_test_strips_external_adb_configuration(self):
        env = dict(os.environ, PATH='bogus', LOCALAPPDATA='bogus', ADB_PATH='bogus',
                   ANDROID_HOME='bogus', ANDROID_SDK_ROOT='bogus')
        exe = self.app/'WiFi-Migrate.exe'
        with patch.dict(os.environ, {'SystemRoot': str(self.root)}), \
                patch.object(builder.subprocess, 'run') as run:
            builder.smoke_test(exe, self.root, env)
            self.assertEqual(run.call_args.args[0], [exe,'--self-test'])
            clean = run.call_args.kwargs['env']
            self.assertNotIn('bogus', clean['PATH'])
            self.assertNotEqual(clean['LOCALAPPDATA'], env['LOCALAPPDATA'])
            for key in ('ADB_PATH','ANDROID_HOME','ANDROID_SDK_ROOT'):
                self.assertNotIn(key, clean)
            self.assertEqual(env['ADB_PATH'], 'bogus')

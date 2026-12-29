"""Exercise Windows provisioning on every OS without a network, ADB or a phone."""

from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

from wifi_migrate import adb_runtime as runtime
from wifi_migrate.errors import MigrationError


class WindowsProvisionTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.project = self.root / '便携 App'
        self.project.mkdir()
        self.state = self.root / 'prefs'
        self.archive = self.root / 'platform-tools_r35.0.2-win.zip'
        self.files = {
            name: ('fixture ' + name).encode()
            for name in ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll', 'NOTICE.txt')
        }
        with zipfile.ZipFile(self.archive, 'w') as package:
            for name, data in self.files.items():
                package.writestr('platform-tools/' + name, data)
            package.writestr('platform-tools/fastboot.exe', b'not requested')
        self.data = self.archive.read_bytes()
        stack.enter_context(patch.object(runtime, 'ADB_NAME', 'adb.exe'))
        stack.enter_context(patch.object(runtime, 'WINDOWS_SHA256', hashlib.sha256(self.data).hexdigest()))
        self.version = stack.enter_context(patch.object(runtime, 'adb_version', return_value='ADB test'))
        self.download = stack.enter_context(patch.object(runtime, 'urlopen'))
        self.progress = Mock()

    def install(self, archive=None):
        return runtime.install_windows_adb(
            self.progress, archive=archive, project=self.project, state=self.state
        )

    def serve(self, data):
        response = io.BytesIO(data)
        response.headers = {'Content-Length': str(len(data))}
        self.download.return_value = response

    def assert_not_installed(self):
        self.version.assert_not_called()
        self.assertFalse((self.state / 'adb.json').exists())
        self.assertFalse((self.project / 'platform-tools').exists())
        self.assertFalse((self.state / 'tools/platform-tools').exists())

    def test_offline_import_selects_only_adb_and_notice_and_follows_a_move(self):
        path, version = self.install(self.archive)
        self.download.assert_not_called()
        self.assertEqual((path, version), (self.project / 'platform-tools/adb.exe', 'ADB test'))
        self.assertEqual({f.name: f.read_bytes() for f in path.parent.iterdir()}, self.files)
        saved = json.loads((self.state / 'adb.json').read_text(encoding='utf-8'))
        self.assertEqual(saved, {'source': 'bundled'})
        moved = self.project.rename(self.root / '新版')
        self.assertEqual(runtime.discover(moved, self.state), moved / 'platform-tools/adb.exe')

    def test_online_download_uses_pinned_url_and_reports_progress(self):
        self.serve(self.data)
        path, version = self.install()
        self.download.assert_called_once_with(runtime.WINDOWS_URL, timeout=25)
        self.progress.assert_any_call(len(self.data), len(self.data))
        self.assertEqual((path.read_bytes(), version), (self.files['adb.exe'], 'ADB test'))

    def test_changed_archive_is_never_executed_or_saved(self):
        # A trailing byte changes the digest while leaving a readable ZIP.
        changed = self.data + b'!'
        self.archive.write_bytes(changed)
        for archive in (self.archive, None):
            with self.subTest(offline=archive is not None):
                self.serve(changed)
                with self.assertRaises(MigrationError):
                    self.install(archive)
                self.assert_not_installed()

    def test_cancelling_download_leaves_no_installation(self):
        self.serve(self.data)
        self.progress.side_effect = MigrationError('已取消下载。')
        with self.assertRaisesRegex(MigrationError, '取消'):
            self.install()
        self.assert_not_installed()

    def test_occupied_directory_falls_back_to_cache_without_replacing_files(self):
        target = self.project / 'platform-tools'
        target.mkdir()
        existing = target / 'AdbWinApi.dll'
        existing.write_bytes(b'keep')
        path, _ = self.install(self.archive)
        self.assertEqual(list(target.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b'keep')
        self.assertEqual(path, self.state / 'tools/platform-tools/adb.exe')
        self.assertEqual(runtime.discover(self.project, self.state), path)

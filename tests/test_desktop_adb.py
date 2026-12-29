"""Portable ADB selection and Windows command dispatch. No device calls."""

import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from wifi_migrate.adb_runtime import ADB_NAME, adb_version, discover, remember
from wifi_migrate.errors import MigrationError

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    tk = None


class PortableSelection(unittest.TestCase):
    def test_bundle_wins_over_parent_and_follows_an_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            first, second = folder / 'first', folder / 'second'
            state = folder / 'prefs'
            for base in (folder, first, second):
                (base / 'platform-tools').mkdir(parents=True)
                (base / 'platform-tools' / ADB_NAME).touch()
            other = folder / 'platform-tools' / ADB_NAME
            with (
                patch.dict(os.environ, {'ADB_PATH': ''}),
                patch('wifi_migrate.adb_runtime.adb_version', return_value='ADB test'),
            ):
                self.assertEqual(discover(first, state), first / 'platform-tools' / ADB_NAME)
                remember(other, state, project=first)
                self.assertEqual(discover(first, state), other)
                remember(first / 'platform-tools' / ADB_NAME, state, project=first)
                self.assertEqual(json.loads((state / 'adb.json').read_text()), {'source': 'bundled'})
                self.assertEqual(discover(second, state), second / 'platform-tools' / ADB_NAME)
                other.unlink()
                (state / 'adb.json').write_text(json.dumps({'path': str(other)}))
                self.assertEqual(discover(second, state), second / 'platform-tools' / ADB_NAME)

    def test_version_checks_client_only_and_displays_build(self):
        result = SimpleNamespace(
            returncode=0,
            stdout='Android Debug Bridge version 1.0.41\nVersion 35.0.2-12147458\nInstalled as C:/test',
        )
        with patch('wifi_migrate.adb_runtime.subprocess.run', return_value=result) as run:
            self.assertEqual(adb_version(ADB_NAME), 'ADB 35.0.2-12147458')
            self.assertEqual(run.call_args.args[0], [ADB_NAME, 'version'])
            result.stdout = 'unknown'
            with self.assertRaises(MigrationError):
                adb_version(ADB_NAME)


@unittest.skipIf(tk is None, 'Tk unavailable')
class SettingsTests(unittest.TestCase):
    def setUp(self):
        from wifi_migrate.gui import Workbench

        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('No GUI')
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.tool = Path('fake-bin') / ADB_NAME
        for name, value in [
            ('wifi_migrate.gui.discover', self.tool),
            ('wifi_migrate.adb_ui.bundled_adb', self.tool),
            ('wifi_migrate.adb_ui.adb_version', 'ADB 35.0.2'),
        ]:
            m = patch(name, return_value=value)
            self.version = m.start()
            self.addCleanup(m.stop)
        self.app = Workbench(self.root)
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(args)

    def wait(self):
        deadline = time.monotonic() + 5
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.005)
        self.assertFalse(self.app.busy)
        self.assertFalse(self.errors)

    def test_sidebar_mouse_press_and_release_opens_settings_once(self):
        self.root.geometry('1120x748')
        self.root.deiconify()
        self.root.update()
        button = self.app.adb_tool
        self.assertTrue(button.winfo_ismapped())
        for event in ('<Enter>', '<ButtonPress-1>', '<ButtonRelease-1>'):
            button.event_generate(event, x=button.winfo_width() // 2, y=button.winfo_height() // 2)
            self.root.update()
        self.wait()
        dialog = self.app.adb_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.winfo_viewable())
        self.assertEqual(dialog.badge['text'], '内置 ADB')
        self.assertEqual(dialog.version['text'], 'ADB 35.0.2')
        self.version.assert_called_once()
        dialog.finish.invoke()
        self.assertIsNone(self.app.adb_dialog)

    def test_settings_opens_from_both_phone_pages_and_sidebar(self):
        self.version.assert_not_called()
        with patch('wifi_migrate.gui.Adb') as client, patch('wifi_migrate.adb_ui.remember') as save:
            for button in [self.app.adb_tool, *self.app.adb_buttons.values()]:
                button.invoke()
                self.wait()
                dlg = self.app.adb_dialog
                self.assertEqual(dlg.version['text'], 'ADB 35.0.2')
                self.assertEqual(dlg.path['text'], str(self.tool))
                self.assertEqual(dlg.badge['text'], '内置 ADB')
                self.assertTrue(dlg.builtin.instate(['disabled']))
                self.assertIs(self.app.configure_adb(), dlg)
                dlg.finish.invoke()
                self.assertIsNone(self.app.adb_dialog)
            client.assert_not_called()
            save.assert_not_called()

    @unittest.skipUnless(os.name == 'nt', 'Windows portable setup')
    def test_first_use_needs_consent_and_can_import_offline(self):
        self.app.adb_path.set('')
        with (
            patch('wifi_migrate.adb_ui.bundled_adb', return_value=None) as included,
            patch('wifi_migrate.adb_ui.messagebox.askokcancel', return_value=False) as ask,
            patch('wifi_migrate.adb_ui.install_platform_tools') as download,
            patch('wifi_migrate.adb_ui.filedialog.askopenfilename', return_value='tools.zip'),
            patch('wifi_migrate.adb_ui.install_windows_adb', return_value=(self.tool, 'ADB test')) as offline,
        ):
            dialog = self.app.configure_adb()
            self.assertEqual(dialog.builtin['text'], '一键配置…')
            dialog.builtin.invoke()
            ask.assert_called_once()
            download.assert_not_called()
            self.assertFalse(self.app.busy)
            self.assertFalse(self.app.adb_path.get())
            included.return_value = self.tool
            dialog.offline_button.invoke()
            self.wait()
            self.assertEqual(offline.call_args.kwargs['archive'], 'tools.zip')
            self.assertEqual(self.app.adb_path.get(), str(self.tool))
            self.assertEqual(dialog.badge['text'], '内置 ADB')
            self.assertTrue(dialog.builtin.instate(['disabled']))
            dialog.close()

    def test_failed_check_keeps_path_and_retry_works(self):
        self.version.side_effect = [MigrationError('无法启动'), 'ADB 35.0.2']
        with patch('wifi_migrate.gui.log_failure'), patch('wifi_migrate.gui.messagebox.showerror') as modal:
            dlg = self.app.configure_adb()
            self.wait()
            self.assertEqual(self.app.adb_path.get(), str(self.tool))
            self.assertIn('无法启动', dlg.info['text'])
            self.assertIn('异常', self.app.adb_buttons['source']['text'])
            dlg.test_button.invoke()
            self.wait()
            self.assertIn('检查通过', dlg.info['text'])
            modal.assert_not_called()

    def test_switching_tools_invalidates_device_only_on_real_change(self):
        app = self.app
        app.device_ids['target'].set('demo')
        dlg = app.configure_adb()
        self.wait()
        self.assertEqual(app.device_ids['target'].get(), 'demo')
        other = Path('custom') / ADB_NAME
        with (
            patch('wifi_migrate.adb_ui.filedialog.askopenfilename', return_value=str(other)),
            patch(
                'wifi_migrate.adb_ui.remember',
                side_effect=[(other, 'ADB custom'), (self.tool, 'ADB bundled')],
            ),
        ):
            dlg.choose_button.invoke()
            self.wait()
            self.assertFalse(app.device_ids['target'].get())
            self.assertEqual(dlg.path['text'], str(other))
            dlg.builtin.invoke()
            self.wait()
            self.assertEqual(dlg.path['text'], str(self.tool))

    def test_windows_menu_survives_until_delayed_command(self):
        from wifi_migrate.skin import popup

        anchor = ttk.Button(self.root)
        called = Mock()

        def delayed(menu, *_):
            self.root.after_idle(lambda: menu.invoke(0))

        with patch.object(tk.Menu, 'tk_popup', delayed):
            for n in range(3):
                popup(anchor, [('选择本机文件', called)])
                self.root.update()
                self.assertFalse(self.errors)
                self.assertEqual(called.call_count, n + 1)
                self.assertEqual(len(anchor.winfo_children()), 1)
        anchor.destroy()

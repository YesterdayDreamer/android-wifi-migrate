"""Locate an existing ADB or install Google's Platform Tools on demand."""

import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen
import zipfile

from .errors import MigrationError

PROJECT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, 'frozen', False)
    else Path(__file__).resolve().parents[2]
)
OFFICIAL_PAGE = 'https://developer.android.com/tools/releases/platform-tools#downloads'
GOOGLE_DOWNLOAD = 'https://dl.google.com/android/repository/platform-tools-latest-'
WINDOWS_URL = 'https://dl.google.com/android/repository/platform-tools_r35.0.2-win.zip'
WINDOWS_SHA256 = '2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9'
WINDOWS_FILES = ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll', 'NOTICE.txt')
ADB_NAME = 'adb.exe' if os.name == 'nt' else 'adb'


def app_data():
    if os.name == 'nt':
        return (
            Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / 'AndroidWiFiBackupToolkit'
        )
    return Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'AndroidWiFiBackupToolkit'


def bundled_adb(project=None):
    path = Path(project or PROJECT) / 'platform-tools' / ADB_NAME
    return path.resolve() if path.is_file() else None


def discover(project=PROJECT, state=None):
    project = Path(project)
    state = Path(state) if state is not None else app_data()
    bundled = bundled_adb(project)
    try:
        settings = json.loads((state / 'adb.json').read_text(encoding='utf-8'))
        if isinstance(settings, dict) and settings.get('source') == 'bundled' and bundled:
            return bundled
        saved = settings.get('path') if isinstance(settings, dict) else None
    except (OSError, ValueError):
        saved = None
    candidates = [saved, os.environ.get('ADB_PATH'), bundled]
    nearby = (project, project.parent, project.parent.parent)
    candidates += [root / 'platform-tools' / ADB_NAME for root in nearby[1:]]
    candidates += [root / folder / ADB_NAME for root in nearby for folder in ('tools/adb', '工具/adb', 'adb')]
    candidates += [state / 'tools/platform-tools' / ADB_NAME, shutil.which('adb')]
    for name in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        if os.environ.get(name):
            candidates.append(Path(os.environ[name]) / 'platform-tools' / ADB_NAME)
    candidates += [
        root / 'platform-tools' / ADB_NAME
        for root in (
            Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / 'Android/Sdk',
            Path.home() / 'Android/Sdk',
            Path.home() / 'Library/Android/sdk',
        )
    ]
    for candidate in candidates:
        if not isinstance(candidate, (str, Path)):
            continue
        try:
            if Path(candidate).is_file():
                return Path(candidate).resolve()
        except (ValueError, OSError, RuntimeError):
            continue
    return None


def adb_version(path):
    try:
        result = subprocess.run(
            [str(path), 'version'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=10,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise MigrationError('ADB 无法运行，请选择完整的 Platform Tools 目录中的程序。') from error
    if result.returncode or 'Android Debug Bridge version' not in result.stdout:
        raise MigrationError('所选程序未通过 adb version 校验。')
    lines = result.stdout.splitlines()
    package = next((line.split(' ', 1)[1] for line in lines if line.startswith('Version ')), None)
    return f'ADB {package}' if package else lines[0]


def remember(path, state=None, *, project=None):
    path = Path(path).resolve()
    version = adb_version(path)
    state = Path(state) if state is not None else app_data()
    state.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=state, delete=False) as stream:
        temp = Path(stream.name)
        # An explicit choice of the portable copy should follow a moved or upgraded app.
        data = {'source': 'bundled'} if path == bundled_adb(project) else {'path': str(path)}
        json.dump(data, stream, ensure_ascii=False)
    try:
        temp.replace(state / 'adb.json')
    finally:
        temp.unlink(missing_ok=True)
    return path, version


def unpack_platform_tools(archive, destination):
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if not entries or sum(entry.file_size for entry in entries) > 256 * 1024 * 1024:
            raise MigrationError('Platform Tools ZIP 的内容或大小不符合预期。')
        for entry in entries:
            parts = entry.filename.rstrip('/').split('/')
            if parts[0] != 'platform-tools' or any(
                p in ('', '.', '..') or ':' in p or '\\' in p for p in parts
            ):
                raise MigrationError('Platform Tools ZIP 中有无效路径。')
        package.extractall(destination)
        for entry in entries:
            if not entry.is_dir():
                path = destination / entry.filename
                if entry.external_attr >> 16 & 0o111:
                    path.chmod(path.stat().st_mode | 0o111)
    executable = destination / 'platform-tools' / ADB_NAME
    if not executable.is_file():
        raise MigrationError('下载包缺少 ADB 程序。')
    return executable


def _windows_package(progress, archive):
    # Authenticate the exact bytes subsequently opened by ZipFile, even for local imports.
    data = io.BytesIO()
    try:
        with Path(archive).open('rb') if archive is not None else urlopen(WINDOWS_URL, timeout=25) as stream:
            total = 0 if archive is not None else int(stream.headers.get('Content-Length') or 0)
            for chunk in iter(lambda: stream.read(256 * 1024), b''):
                if data.tell() + len(chunk) > 16 * 1024 * 1024:
                    raise MigrationError('文件过大，请选择 Windows Platform Tools 35.0.2 官方 ZIP。')
                data.write(chunk)
                progress(data.tell(), total)
    except OSError as error:
        message = (
            '无法打开 ZIP，请检查文件。' if archive else '无法连接 Google，可导入离线 ZIP 或选择本地文件。'
        )
        raise MigrationError(message) from error
    if hashlib.sha256(data.getbuffer()).hexdigest() != WINDOWS_SHA256:
        raise MigrationError('校验未通过。请使用未修改的 platform-tools_r35.0.2-win.zip。')
    return data


def install_windows_adb(progress, *, archive=None, project=None, state=None):
    """Prepare a portable ADB after explicit consent, without replacing a user's SDK."""
    state = Path(state) if state is not None else app_data()
    if project is None and getattr(sys, 'frozen', False):
        project = PROJECT
    data = _windows_package(progress, archive)
    with zipfile.ZipFile(data) as package:
        files = {name: package.read('platform-tools/' + name) for name in WINDOWS_FILES}
    locations = [state / 'tools']
    if project is not None:
        locations.insert(0, Path(project))
    for parent in locations:
        target = parent / 'platform-tools'
        try:
            if target.exists() or target.is_symlink():
                # Reuse only if every required file still matches the verified archive.
                if any(
                    not (target / name).is_file()
                    or (target / name).stat().st_size != len(content)
                    or (target / name).read_bytes() != content
                    for name, content in files.items()
                ):
                    continue
            else:
                parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=parent, prefix='.adb-') as tmp:
                    stage = Path(tmp) / 'platform-tools'
                    stage.mkdir()
                    for name, content in files.items():
                        (stage / name).write_bytes(content)
                    stage.rename(target)
        except OSError:
            continue
        return remember(target / 'adb.exe', state, project=project)
    raise MigrationError('目录不可写或已有其他版本。请改用「选择本地文件」指定已有的 adb.exe。')


def install_platform_tools(progress, state=None):
    state = Path(state) if state is not None else app_data()
    if sys.platform == 'win32':
        return install_windows_adb(progress, state=state)
    platform = {'darwin': 'darwin', 'linux': 'linux'}.get(sys.platform)
    if platform is None:
        raise MigrationError('当前平台请手动选择 ADB。')
    tools = state / 'tools'
    tools.mkdir(parents=True, exist_ok=True)
    target = tools / 'platform-tools'
    if target.exists():
        return remember(target / ADB_NAME, state)
    with tempfile.TemporaryDirectory(prefix='.download-', dir=tools) as folder:
        stage = Path(folder)
        archive = stage / 'platform-tools.zip'
        try:
            with (
                urlopen(GOOGLE_DOWNLOAD + platform + '.zip', timeout=25) as response,
                archive.open('wb') as stream,
            ):
                total = int(response.headers.get('Content-Length') or 0)
                received = 0
                for chunk in iter(lambda: response.read(256 * 1024), b''):
                    received += len(chunk)
                    if received > 128 * 1024 * 1024:
                        raise MigrationError('Platform Tools 下载超过预期大小。')
                    stream.write(chunk)
                    progress(received, total)
            if total and received != total:
                raise MigrationError('下载不完整，请重试。')
            executable = unpack_platform_tools(archive, stage)
        except (OSError, zipfile.BadZipFile, RuntimeError) as error:
            raise MigrationError('Google 下载或 ZIP 校验失败。可重试，或手动选择已解压的 ADB。') from error
        adb_version(executable)
        try:
            executable.parent.rename(target)
        except OSError:
            if not (target / ADB_NAME).is_file():
                raise
    return remember(target / ADB_NAME, state)

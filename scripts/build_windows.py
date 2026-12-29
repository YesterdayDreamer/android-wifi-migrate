"""Package and smoke-test the Windows x64 desktop app from a clean virtualenv."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

from package_release import EXAMPLES, source_files

ROOT = Path(__file__).resolve().parents[1]
NAME = 'WiFi-Migrate'

# Keep the signed 35.0.2 binaries, matching source, instructions and notices together.
# These pins apply only to packaging. Users can select or rebuild their own ADB.
ADB_HASHES = {
    'adb.exe': '0e606318957baac81b997ccd8ee4bcdff79964a9921da07c716aea3e8d856af7',
    'AdbWinApi.dll': 'db92f418f6c384faeebccadbc592fb339af3d51ecfec3ec04bd3572080247bae',
    'AdbWinUsbApi.dll': '3ba13420d47c60d958e0d5b333440f9895704879bb7c983b55f195717f621a3e',
    'NOTICE.txt': '51fad5f1496aad5b898f3e2526c433fd6a996d7a11e78a3b35879f4807e3ae00',
    'ADB-NOTICE.txt': '9e097c628332c9f60d958f4477b5a301c95e7342c0afbc513c61b8b6145f4c40',
    'USB-NOTICE.txt': 'c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4',
    'LGPL-2.1.txt': '5df07007198989c622f5d41de8d703e7bef3d0e79d62e24332ee739a452af62a',
    'LGPL-3.0.txt': 'e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118',
    'GPL-3.0.txt': '3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986',
    'README.txt': '16eb2b3f2ea62373aff921c143c635f88faac972f2d380bebebce6b95934b944',
    'adb-35.0.2-sources.zip': 'c0d913962f46fbb6535df5cadaccd9211bcfa69081c674d5020e8f6abb20cdd9',
}


def verify_adb(folder):
    folder = Path(os.path.abspath(folder))
    if not folder.is_dir() or folder.is_symlink() or folder.resolve() != folder:
        raise ValueError('Expected a local platform-tools directory without links.')
    for name, expected in ADB_HASHES.items():
        file = folder/name
        if not file.is_file() or file.is_symlink() or file.resolve() != file or file.stat().st_nlink != 1:
            raise ValueError('Missing or linked ADB component: ' + name)
        if getattr(file.stat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Unexpected ADB reparse point: ' + name)
        digest = hashlib.sha256()
        with file.open('rb') as stream:
            for chunk in iter(lambda: stream.read(256 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError('Unreviewed ADB component: ' + name)


def bundle_adb(folder, app):
    verify_adb(folder)
    target = app/'platform-tools'
    target.mkdir()
    for name in ADB_HASHES:
        shutil.copyfile(folder/name, target/name)
    verify_adb(target)


def license_files(target):
    import png
    import tkinter

    target.mkdir()
    base = Path(sys.base_prefix)
    python_license = next(f for f in (base/'LICENSE.txt', base/'LICENSE_PYTHON.txt', base/'LICENSE') if f.is_file())
    shutil.copyfile(python_license, target/'Python.txt')
    tcl = Path(tkinter.Tcl().eval('info library'))
    tk = tcl.parent / f'tk{tkinter.TkVersion}'
    shutil.copyfile(tk/'license.terms', target/'Tcl-Tk.txt')
    if (tcl/'license.terms').exists():
        shutil.copyfile(tcl/'license.terms', target/'Tcl.txt')
    # PyPNG publishes the MIT notice in the source header.
    header = Path(png.__file__).read_text(encoding='utf-8').split('"""', 1)[0]
    if 'Permission is hereby granted' not in header:
        raise RuntimeError('Missing PyPNG license header.')
    (target/'PyPNG.txt').write_text(header, encoding='utf-8')
    for package in ('qrcode', 'pycryptodome', 'pyinstaller', 'pillow', 'reportlab',
                    'charset-normalizer', 'colorama'):
        dist = metadata.distribution(package)
        files = [f for f in dist.files if '.dist-info/' in str(f)
                 and f.name.lower().startswith(('license', 'copying', 'notice'))]
        if not files:
            raise RuntimeError(f'Missing license for {package}.')
        for entry in files:
            name = f'{package}-{dist.version}-{entry.stem}.txt'
            shutil.copyfile(dist.locate_file(entry), target/name)
    # Conda distributes the runtime DLLs as separate packages. Only publish their
    # public package metadata, never the environment manifest or install paths.
    notices = []
    for package in ('python', 'tk', 'openssl', 'zlib', 'bzip2', 'xz', 'libffi', 'expat'):
        for file in (base/'conda-meta').glob(package+'-*.json'):
            info = json.loads(file.read_text(encoding='utf-8'))
            if info['name'] == package:
                notices.append(f"{package} {info['version']}  {info['license']}")
    if notices:
        (target/'Runtime.txt').write_text('\n'.join(notices)+'\n', encoding='utf-8')


def smoke_test(exe, cwd, env):
    # Avoid silently resolving missing DLLs, Tcl or Python from the build environment.
    clean = env.copy()
    for key in ('PYTHONHOME', 'PYTHONPATH', 'TCL_LIBRARY', 'TK_LIBRARY', 'VIRTUAL_ENV',
                'ADB_PATH', 'ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        clean.pop(key, None)
    clean['LOCALAPPDATA'] = str(cwd/'isolated-appdata')
    clean['USERPROFILE'] = str(cwd/'isolated-user')
    windows = Path(os.environ['SystemRoot'])
    clean['PATH'] = os.pathsep.join([str(windows/'System32'), str(windows)])
    subprocess.run([exe, '--self-test'], cwd=cwd, env=clean, check=True, timeout=90)


def build(output, *, adb_dir):
    if sys.platform != 'win32' or sys.maxsize < 2**32 or platform.machine().upper() not in ('AMD64', 'X86_64'):
        raise RuntimeError('Requires x64 Python on Windows x64.')
    output = output.resolve()
    checksum = output.with_suffix('.zip.sha256')
    if (output.is_relative_to(ROOT) or output.suffix.lower() != '.zip'
            or output.exists() or checksum.exists()):
        raise ValueError('Choose a new .zip filename outside the source tree.')
    verify_adb(adb_dir)
    if (adb_dir / 'README.txt').read_bytes() != (ROOT / 'docs/adb-sources.md').read_bytes():
        raise ValueError('Regenerate ADB source materials before packaging.')
    allowed = set(source_files(ROOT))
    output.parent.mkdir(parents=True, exist_ok=True)
    work = ROOT/'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix='win-') as path:
        stage = Path(path)
        env = dict(os.environ, TEMP=path, TMP=path, PYINSTALLER_CONFIG_DIR=str(work/'pyinstaller-cache'))
        env.pop('PYTHONPATH', None)
        dlls = Path(sys.base_prefix)/'Library/bin'
        if dlls.is_dir():
            env['PATH'] = str(dlls) + os.pathsep + env['PATH']
        sys.path.insert(0, str(ROOT/'src'))
        from wifi_migrate.skin import glyph
        badge = stage/'wifi.ico'
        glyph('wifi','#FFFFFF',128,'#087F73').save(badge, sizes=[(n,n) for n in (16,24,32,48,64,128)])
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onedir', '--windowed',
                        '--noupx', '--log-level', 'WARN', '--name', NAME, '--icon', badge,
                        '--workpath', stage/'analysis', '--distpath', stage/'dist', '--specpath', stage,
                        '--paths', ROOT/'src', ROOT/'scripts/windows_app.py'], cwd=stage, env=env, check=True)
        app = stage/'dist'/NAME
        # No recursive copy from the project: runs, personal inputs and local settings stay behind.
        for rel in ['LICENSE', 'docs/toolkit.md', 'docs/adb-sources.md', 'docs/compatibility.md', 'docs/workflow.md',
                    *('examples/'+n for n in sorted(EXAMPLES))]:
            src = ROOT/rel
            if src not in allowed or src.is_symlink() or src.resolve() != src:
                raise ValueError('Unexpected public resource: ' + rel)
            (app/rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, app/rel)
        license_files(app/'licenses')
        bundle_adb(adb_dir, app)
        allowed_tools = {'platform-tools/' + name for name in ADB_HASHES}
        pending = stage/'windows.zip'
        with zipfile.ZipFile(pending, 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for file in sorted(app.rglob('*')):
                if not file.is_file():
                    continue
                relative = file.relative_to(app)
                if (file.is_symlink() or file.resolve() != file
                        or (relative.parts[0] not in {NAME+'.exe', '_internal', 'licenses', 'LICENSE', 'docs', 'examples'}
                            and relative.as_posix() not in allowed_tools)
                        or set(relative.parts).intersection({'runs', '.git', 'private', 'backups'})
                        or file.suffix.lower() in {'.adb', '.ab', '.log', '.tar', '.apk'}
                        or (file.suffix.lower() in {'.csv', '.json', '.xml'} and
                            (relative.parts[0] != 'examples' or file.name not in EXAMPLES))):
                    raise ValueError('Unexpected bundled file: ' + str(relative))
                z.write(file, file.relative_to(app.parent).as_posix())
        with zipfile.ZipFile(pending) as z:
            extracted = stage/'验收 Test'
            z.extractall(extracted)
        verify_adb(extracted/NAME/'platform-tools')
        smoke_test(extracted/NAME/(NAME+'.exe'), stage, env)
        with pending.open('rb') as src, output.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        with checksum.open('x', encoding='ascii') as f:
            f.write(f'{digest}  {output.name}\n')
        print(f'Windows x64 self-test passed. {digest}  {output.name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--adb-dir', type=Path, required=True,
                        help='Verified Windows bundle produced by scripts/prepare_adb.py.')
    args = parser.parse_args()
    build(args.out, adb_dir=args.adb_dir)

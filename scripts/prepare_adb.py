"""Prepare a verified Windows ADB distribution and its source + notice files."""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
from pathlib import Path, PurePosixPath
import tarfile
import time
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SDK_SHA = '2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9'
SOURCE_ZIP = 'adb-35.0.2-sources.zip'
GOOGLE_FILES = ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll', 'NOTICE.txt')
AOSP = 'https://android.googlesource.com/platform/'
TAG = 'refs/tags/platform-tools-35.0.2'
# Use the manifest for build 12147458, not the current tip of any project.
INPUTS = {
    'manifest.xml': (AOSP + f'manifest/+/{TAG}/default.xml?format=TEXT',
                     '2bd506c788ec71bc47212c18dfc71294ed93a8d23d68b1e0ec1cca4c83f08053'),
    'adb.tar.gz': (AOSP + f'packages/modules/adb/+archive/{TAG}.tar.gz',
                   'cbab46cb47b099713899ee4fa9eccee0bddbf24d7eeed2e62467a942e1d9a627'),
    'libusb.tar.gz': (AOSP + f'external/libusb/+archive/{TAG}.tar.gz',
                      'e587a49e2269b3f6c2687465af4089d34fef41fb252638aa3c26b31c4d0ac669'),
    'development-win.tar.gz': (AOSP + f'development/+archive/{TAG}/host/windows.tar.gz',
                               '3aea3b6a773350309666e0de9737c5f973b0e1b4a1ed153038ad5fad3a5a1243'),
    'howto_build_SDK.txt': (AOSP + f'sdk/+/{TAG}/docs/howto_build_SDK.txt?format=TEXT',
                            'c9db2e9f9046a62d36fc4d1637ce2bbba05ace5e02a0f503bc3cbcee75a197d1'),
    'plat_tools_source.prop_template': (AOSP + f'development/+/{TAG}/sdk/plat_tools_source.prop_template?format=TEXT',
                                        'a2abc4b12c27a0661ff872eb090c23bdc8d3cace2809359d21f30ff247153dfa'),
}


def checked(data, expected, name):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Unexpected input digest: ' + name)
    return data


def canonical_tar(data):
    """Gitiles changes tar timestamps on every request. Pin paths, modes, links and contents."""
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        raw = stream.read(32 * 1024 * 1024)
        if stream.read(1):
            raise ValueError('Oversized AOSP archive')
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as src, tarfile.open(fileobj=out, mode='w') as dst:
        for member in sorted(src, key=lambda item: item.name):
            if not (member.isfile() or member.isdir() or member.issym()):
                raise ValueError('Unexpected AOSP archive member')
            entry = tarfile.TarInfo(member.name)
            entry.type = member.type
            entry.mode = member.mode & 0o777
            entry.linkname = member.linkname
            entry.size = member.size
            dst.addfile(entry, src.extractfile(member) if member.isfile() else None)
    return out.getvalue()


def fetch(name, cache=None):
    url, digest = INPUTS[name]
    if cache is not None:
        data = (cache / name).read_bytes()
    else:
        for attempt in range(3):
            try:
                with urlopen(url, timeout=45) as stream:
                    data = stream.read(16 * 1024 * 1024)
                break
            except OSError as exc:
                if attempt == 2:
                    raise RuntimeError(f'Cannot retrieve {name} from {url}') from exc
                time.sleep(1 + attempt)
        if url.endswith('?format=TEXT'):
            data = base64.b64decode(data)
    if name.endswith('.tar.gz'):
        data = canonical_tar(data)
    return checked(data, digest, name)


def source_tree(data, prefix):
    # Copy file contents only. Never extract a tar member into the build host.
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if path.is_absolute() or '..' in path.parts or '\\' in member.name or ':' in member.name:
                raise ValueError('Unexpected source path')
            if not member.isfile():
                continue
            if prefix == 'packages/modules/adb':
                # Device signing fixtures, test APKs, diagrams and images do not build host ADB.
                if path.parts[0] == 'apex' or 'tests' in path.parts or path.parts[:2] == ('fastdeploy', 'testdata'):
                    continue
                if path.suffix in {'.png', '.dia'}:
                    continue
            elif path.parts[0] != 'usb' and member.name != 'Android.bp':
                continue
            file = archive.extractfile(member)
            files[prefix + '/' + str(path)] = file.read()
    return files


def source_zip(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)  # Fixed timestamps and no zlib-version differences.
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return output.getvalue()


def prepare(platform_tools, destination, cache=None):
    raw = checked(platform_tools.read_bytes(), SDK_SHA, platform_tools.name)
    with zipfile.ZipFile(io.BytesIO(raw)) as sdk:
        bundle = {name: sdk.read('platform-tools/' + name) for name in GOOGLE_FILES}
    inputs = {name: fetch(name, cache) for name in INPUTS}
    source = source_tree(inputs['adb.tar.gz'], 'packages/modules/adb')
    source.update(source_tree(inputs['development-win.tar.gz'], 'development/host/windows'))
    source['default.xml'] = inputs['manifest.xml']
    source['sdk/docs/howto_build_SDK.txt'] = inputs['howto_build_SDK.txt']
    source['development/sdk/plat_tools_source.prop_template'] = inputs['plat_tools_source.prop_template']
    # Preserve libusb in full, including symlinks and its upstream build metadata.
    source['external/libusb.tar'] = inputs['libusb.tar.gz']
    with tarfile.open(fileobj=io.BytesIO(inputs['libusb.tar.gz']), mode='r:') as usb:
        lgpl = usb.extractfile('COPYING').read()
    notices = {
        'README.txt': (ROOT / 'docs/adb-sources.md').read_bytes(),
        'ADB-NOTICE.txt': source['packages/modules/adb/NOTICE'],
        'USB-NOTICE.txt': source['development/host/windows/usb/NOTICE'],
        'LGPL-2.1.txt': lgpl,
        'GPL-3.0.txt': (ROOT / 'third_party/GPL-3.0.txt').read_bytes(),
        'LGPL-3.0.txt': (ROOT / 'third_party/LGPL-3.0.txt').read_bytes(),
    }
    bundle.update(notices)
    bundle[SOURCE_ZIP] = source_zip({**source, **notices})
    destination.mkdir(parents=True, exist_ok=False)
    for name, data in bundle.items():
        (destination / name).write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform-tools', type=Path, required=True, help='Original platform-tools_r35.0.2-win.zip')
    parser.add_argument('--out', type=Path, required=True, help='New directory outside the tracked source tree')
    parser.add_argument('--cache', type=Path, help='Use previously downloaded, decoded input files offline')
    args = parser.parse_args()
    prepare(args.platform_tools, args.out, args.cache)

"""Reproducible ADB source bundle checks, using only in-memory fixtures."""

import gzip
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import prepare_adb as prep


def fixture(tick, text=b'sample'):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as t:
        for name in ('client/main.cpp', 'fastdeploy/testdata/test.apk', 'apex/key.pk8', 'tls/tests/test.cpp'):
            info = tarfile.TarInfo(name)
            info.mtime = tick
            info.size = len(text)
            t.addfile(info, io.BytesIO(text))
    return gzip.compress(buf.getvalue(), mtime=tick)


class PrepareAdbTests(unittest.TestCase):
    def test_gitiles_timestamp_does_not_change_digest_but_source_edit_does(self):
        one = prep.canonical_tar(fixture(1))
        two = prep.canonical_tar(fixture(2))
        self.assertEqual(one, two)
        self.assertNotEqual(one, prep.canonical_tar(fixture(1, b'edited')))
        tree = prep.source_tree(one, 'packages/modules/adb')
        self.assertEqual(tree, {'packages/modules/adb/client/main.cpp': b'sample'})

    def test_bad_sdk_fails_before_other_downloads(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(prep, 'urlopen') as network:
            source = Path(tmp) / 'test.zip'
            source.write_bytes(b'not the reviewed package')
            with self.assertRaisesRegex(ValueError, 'digest'):
                prep.prepare(source, Path(tmp) / 'out')
            network.assert_not_called()
            self.assertFalse((Path(tmp) / 'out').exists())

    def test_source_zip_is_reproducible_and_keeps_file_contents(self):
        files = {'b/NOTICE': b'B', 'a/main.c': b'A'}
        data = prep.source_zip(files)
        self.assertEqual(data, prep.source_zip(dict(reversed(list(files.items())))))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual({n: z.read(n) for n in z.namelist()}, files)

    def test_cache_also_requires_reviewed_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'manifest.xml').write_bytes(b'unverified')
            with self.assertRaisesRegex(ValueError, 'digest'):
                prep.fetch('manifest.xml', folder)

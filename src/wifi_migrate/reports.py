"""Safely replace a JSON report, including when a Windows reader briefly holds it open."""
import json
from pathlib import Path
import tempfile
import time

from .errors import MigrationError


def write_report(path, document):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.report-', suffix='.tmp',
                                         mode='w', encoding='utf-8', delete=False) as stream:
            pending = Path(stream.name)
            stream.write(json.dumps(document, ensure_ascii=False, indent=2))
        for delay in (0.02, 0.05, 0.1, 0.2, None):
            try:
                pending.replace(path)
                return
            except PermissionError as error:
                if delay is None or getattr(error, 'winerror', None) not in (5, 32, 33):
                    raise MigrationError('无法更新进度文件。请关闭占用文件的程序，核对手机状态后再继续。') from error
                time.sleep(delay)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)

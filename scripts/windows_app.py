"""Windowed entry point for the portable Windows application."""
import os
from pathlib import Path
import sys
import tempfile


def smoke_test(root):
    """Exercise packaged Tcl/Tk, offline conversion and PDF generation. No device I/O."""
    import tkinter as tk
    from Crypto.Cipher import AES
    from wifi_migrate.gui import Workbench
    from wifi_migrate.workflow import convert_run, preview_run
    from wifi_migrate.pdf import export_pdf

    window = tk.Tk()
    window.withdraw()
    try:
        app = Workbench(window)
        app.read_done(preview_run(root/'examples/synthetic-settings.xml'))
        app.catalog.set_filter('qr')
        app.catalog.select_all()
        app.catalog.migrate()
        app.scan._reveal()
        if app.run_path is not None or app.scan._image is None or len(app.records) != 5:
            raise RuntimeError('In-memory scanning failed.')
        app.show_catalog()
        if app.scan._image is not None or len(app.catalog.checked) != 5:
            raise RuntimeError('Returning from scanning failed.')
        app.clear_result()
        with tempfile.TemporaryDirectory(dir=root, prefix='test-') as directory:
            output = Path(directory) / 'result'
            result = convert_run(root / 'examples/synthetic-settings.xml', output)
            app.read_done(result)
            window.update_idletasks()
            if (AES.block_size != 16 or len(result[0]) != 8 or result[2]['qr_written'] != 5
                    or len(list((output / 'qr').glob('*.png'))) != 5
                    or not (output / 'review.html').is_file()):
                raise RuntimeError('Sample conversion failed.')
            pdf = Path(directory) / 'synthetic.pdf'
            export_pdf(output, pdf)
            if not pdf.read_bytes().startswith(b'%PDF-'):
                raise RuntimeError('Sample PDF failed.')
    finally:
        window.destroy()


def main():
    root = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    os.chdir(root)
    if sys.argv[1:] == ['--self-test']:
        try:
            smoke_test(root)
        except Exception:
            import traceback
            if sys.stderr is not None:
                traceback.print_exc()
            return 1
        return 0
    from wifi_migrate.gui import launch
    launch()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

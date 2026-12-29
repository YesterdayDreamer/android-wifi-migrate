"""A4 QR handout generated from a run or an in-memory selection."""
import json
import os
from pathlib import Path
import tempfile

from .errors import MigrationError


def export_pdf(run, output, selected=None, *, preview=None):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas
    except ImportError as error:
        raise MigrationError('生成 PDF 需要安装 PDF 依赖（pip install ".[pdf]"）。') from error
    output = Path(output)
    if selected is not None:
        selected = set(selected)
    if preview is not None:
        import io
        from reportlab.lib.utils import ImageReader
        from .core import qr_payload
        from .outputs import _qr_bytes
        try:
            import png
            import qrcode
        except ImportError as error:
            raise MigrationError('预览转 PDF 需要安装 qrcode 和 pypng。') from error
        rows = [r for r in preview if (selected is None or r['id'] in selected) and qr_payload(r)[0]]

        def image_for(row):
            try:
                return ImageReader(io.BytesIO(_qr_bytes(qr_payload(row)[0], qrcode, png)))
            except (ValueError, qrcode.exceptions.DataOverflowError) as error:
                raise MigrationError('部分记录无法生成二维码，请缩小选择范围。') from error
    else:
        run = Path(run)
        rows = json.loads((run / 'networks.json').read_text(encoding='utf-8'))['networks']
        images = {path.stem: path for path in (run / 'qr').glob('*.png') if path.is_file() and not path.is_symlink()}
        rows = [r for r in rows if r['id'] in images and (selected is None or r['id'] in selected)]

        def image_for(row):
            return str(images[row['id']])
    if not rows:
        raise MigrationError('所选记录没有可打印的二维码。')
    if output.exists():
        raise MigrationError('PDF 已存在，请选择新的文件名。')
    font_path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/msyh.ttc'
    font = 'WiFiLabels' if font_path.is_file() else 'STSong-Light'
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(font_path)) if font_path.is_file() else UnicodeCIDFont(font))
    width, height = A4
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.wifi-pdf-', dir=output.parent) as tmp:
        pending = Path(tmp) / 'handout.pdf'
        pdf = canvas.Canvas(str(pending), pagesize=A4, pageCompression=1)
        pdf.setTitle('WiFi Migrate - QR handout')
        for page in range(0, len(rows), 12):
            pdf.setFont('Helvetica-Bold', 16)
            pdf.drawString(32, height - 40, 'WiFi Migrate')
            pdf.setFont(font, 10)
            pdf.drawString(32, height - 57, '使用系统相机扫码。二维码包含网络凭据，请妥善保管。')
            pdf.drawRightString(width - 32, 24, f'{page // 12 + 1} / {(len(rows) + 11) // 12}')
            for index, row in enumerate(rows[page:page + 12]):
                column, line = index % 3, index // 3
                x, y = 32 + (width - 64) / 3 * (column + 0.5), height - 211 - line * 160
                pdf.drawImage(image_for(row), x - 56, y + 18, 112, 112)
                label = row['ssid'].replace('\n', ' ').replace('\r', ' ')
                if pdfmetrics.stringWidth(label, font, 10) > 156:
                    low, high = 0, len(label)
                    while low + 1 < high:
                        mid = (low + high) // 2
                        if pdfmetrics.stringWidth(label[:mid] + '…', font, 10) <= 156:
                            low = mid
                        else:
                            high = mid
                    label = label[:low] + '…'
                pdf.drawCentredString(x, y + 5, label)
                pdf.setFont('Helvetica', 8)
                suffix = ' / WPA2 only' if set(row['security_types']) == {2, 4} else ''
                pdf.drawCentredString(x, y - 7, row['id'] + suffix)
                pdf.setFont(font, 10)
            pdf.showPage()
        pdf.save()
        # Windows rename is exclusive. POSIX rename would replace a file created
        # while we rendered, so atomically link the staged file there instead.
        try:
            if os.name == 'nt':
                pending.rename(output)
            else:
                os.link(pending, output)
        except FileExistsError as error:
            raise MigrationError('PDF 已存在，请选择新的文件名。') from error
    return {'pdf': str(output), 'qr_count': len(rows), 'pages': (len(rows) + 11) // 12}

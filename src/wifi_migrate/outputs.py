"""Create private run outputs and a portable, entirely offline QR review page."""
from __future__ import annotations
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
from . import __version__
from .core import app_record, qr_payload, summarize
from .errors import MigrationError


def _review(items, digest):
    payload = json.dumps(items, ensure_ascii=False).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    # Keep the old per-source progress key. Never interpolate arbitrary text in the script.
    if not re.fullmatch('[0-9a-fA-F]{24,}', digest):
        digest = hashlib.sha256(digest.encode()).hexdigest()
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>WiFi Migrate · 离线扫码清单</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f2f5f9;color:#1d2e43;font:16px/1.55 system-ui,sans-serif}
main{max-width:760px;margin:auto;padding:clamp(12px,3vw,28px)}
h1,h2,p{margin:0}h1{font-size:24px}h2{font-size:22px;overflow-wrap:anywhere;white-space:pre-wrap}
header,nav,.filters{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap}
#count,#status,footer,.tip{font-size:14px;color:#475971}
progress{width:100%;height:10px;accent-color:#176552;margin:6px 0}
input,select,button{border:1px solid #b9c7d5;background:white;color:inherit;border-radius:9px;padding:9px 12px;font:inherit}
input{flex:1;min-width:140px}button{cursor:pointer}button:disabled{cursor:default;opacity:.5}
input:focus-visible,button:focus-visible,select:focus-visible{outline:3px solid #2369ce;outline-offset:2px}
article{padding:16px;text-align:center;background:white;border-radius:14px;margin:14px 0;border:1px solid #dbe2ea}
img{width:min(100%,348px,46vh);image-rendering:pixelated;vertical-align:middle}
#state{padding:8px 0;min-height:40px;color:#845300}#state.confirmed{color:#176552}
nav{justify-content:center}#mark{background:#174ea5;color:white;border-color:#174ea5}
footer{margin-top:12px}#storage{font-weight:600}kbd{font:inherit}
@media(max-width:480px){input{flex-basis:100%}select{width:100%}nav{gap:6px}button{padding:9px 10px}#mark{order:-1;width:100%}}
</style>
<main><header><h1>离线扫码清单</h1><span id="count"></span></header>
<progress id="progress" aria-label="已确认的二维码"></progress>
<div class="filters">
<input id="search" type="search" autocomplete="off" spellcheck="false" placeholder="搜索网络名称或编号" aria-label="搜索网络名称或编号">
<select id="filter" aria-label="筛选记录"><option value="all">全部记录</option><option value="pending">待扫码</option>
<option value="saved">已确认</option><option value="unavailable">无二维码</option></select>
</div>
<article aria-live="polite" aria-atomic="true">
<div id="status"></div><h2 id="name" dir="auto"></h2>
<img id="qr" hidden alt="当前网络的 Wi-Fi 二维码"><p id="state"></p>
<button id="reset" hidden>显示全部记录</button>
<nav aria-label="扫码操作"><button id="prev">上一条</button><button id="mark">确认已保存</button><button id="next">下一条</button></nav>
</article>
<p class="tip">请用新手机扫码，在系统设置中核对保存结果后再确认。选择“待扫码”可在确认后自动进入下一条。</p>
<footer><p id="storage"></p>此页仅供本地使用，二维码含网络凭据，请勿分享。左右方向键切换，按 <kbd>/</kbd> 搜索。确认进度仅代表人工核对。</footer>
</main>
<script>
const items=__ITEMS__, storageKey='wifi-migrate-__DIGEST__';
const $=id=>document.getElementById(id);
const reason={
 unsupported_security:'此认证类型不适合扫码迁移。',
 owe_transition_requires_device_support:'开放网络与 OWE 过渡模式需要设备支持。',
 pure_sae_or_owe_requires_device_support:'纯 WPA3 或 OWE 网络需要设备支持。',
 missing_or_masked_key:'密钥缺失或已被隐藏，请检查备份。',
 unsupported_nul_character:'名称或密钥含不支持的空字符。',
 qr_generation_failed:'二维码生成失败，请检查原始记录。',
 qr_dependency_missing:'缺少二维码组件，请安装依赖后重新导出。',
 not_requested:'本次未生成二维码，请启用二维码导出后重试。'
};
const ready=items.filter(r=>r.image);
const saved=new Set();
let filtered=[], index=0;
function storageUnavailable(){$('storage').textContent='无法保存进度，关闭页面后本次确认可能丢失。'}
try{
 const previous=JSON.parse(localStorage.getItem(storageKey)||'{}');
 for(const row of ready)if(previous?.[row.id]===true)saved.add(row.id);
 $('storage').textContent='进度保存在当前浏览器中。';
}catch(e){storageUnavailable()}
function show(){
 const row=filtered[index];
 $('count').textContent='已确认 '+saved.size+' / '+ready.length+' · 无二维码 '+(items.length-ready.length);
 $('progress').max=ready.length||1;$('progress').value=saved.size;
 $('prev').disabled=!row||index===0;$('next').disabled=!row||index>=filtered.length-1;
 $('reset').hidden=!!row;$('mark').disabled=!row?.image;
 $('qr').hidden=!row?.image;
 if(row?.image)$('qr').src='data:image/png;base64,'+row.image;
 else $('qr').removeAttribute('src');
 const done=!!row&&saved.has(row.id);
 $('state').classList.toggle('confirmed',done);
 $('mark').textContent=done?'撤销此条确认':'确认已保存';
 if(!row){
  $('status').textContent='';$('state').textContent='';
  $('name').textContent=$('filter').value==='pending'&&ready.length&&saved.size===ready.length?'全部可扫码记录已确认':'没有匹配记录';
  return;
 }
 $('name').textContent=row.ssid;
 $('status').textContent=(index+1)+' / '+filtered.length+' · '+row.id+' · '+row.security+(row.hidden?' · 隐藏网络':'');
 $('state').textContent=row.image?((done?'已手动确认保存':'尚未确认')+(row.reason==='wpa2_compatibility_only'?' · 仅提供 WPA2 兼容项':'')):(reason[row.reason]||'此记录没有可用二维码。');
}
function refresh(position=0){
 const key=$('search').value.toLowerCase(), mode=$('filter').value;
 filtered=items.filter(r=>(!key||r.ssid.toLowerCase().includes(key)||r.id.includes(key))&&
  (mode==='all'||(mode==='saved'&&saved.has(r.id))||(mode==='pending'&&r.image&&!saved.has(r.id))||(mode==='unavailable'&&!r.image)));
 index=Math.max(0,Math.min(position,filtered.length-1));show();
}
$('search').oninput=$('filter').onchange=()=>refresh();
$('reset').onclick=()=>{$('search').value='';$('filter').value='all';refresh()};
$('prev').onclick=()=>{if(index>0){index--;show()}};
$('next').onclick=()=>{if(index<filtered.length-1){index++;show()}};
$('mark').onclick=()=>{
 const r=filtered[index];if(!r?.image)return;
 if(saved.has(r.id))saved.delete(r.id);else saved.add(r.id);
 try{
  localStorage.setItem(storageKey,JSON.stringify(Object.fromEntries([...saved].map(id=>[id,true]))));
  $('storage').textContent='进度保存在当前浏览器中。';
 }catch(e){storageUnavailable()}
 if(['pending','saved'].includes($('filter').value))refresh(index);else show();
};
document.onkeydown=e=>{
 if(e.isComposing||e.ctrlKey||e.metaKey||e.altKey||e.target.matches('input,select'))return;
 if(e.key==='/'){e.preventDefault();$('search').focus();$('search').select()}
 if(e.key==='ArrowLeft')$('prev').click();if(e.key==='ArrowRight')$('next').click();
};
refresh();
</script></html>'''.replace('__DIGEST__', digest[:24]).replace('__ITEMS__', payload)


def _qr_bytes(payload, qrcode, png):
    # Eight pixels per module means one packed byte per module. The matrix already
    # includes the four-module quiet zone. Reuse a scanline eight times.
    code = qrcode.QRCode(box_size=8, border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(payload)
    matrix = code.get_matrix()

    def packed_rows():
        for modules in matrix:
            line = bytes(0 if dark else 255 for dark in modules)
            for _ in range(8):
                yield line

    side = len(matrix) * 8
    stream = io.BytesIO()
    png.Writer(side, side, greyscale=True, bitdepth=1).write_packed(stream, packed_rows())
    return stream.getvalue()


def _manifest_entry(path, data):
    return {'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def export_run(records, output, digest, source_kind, make_qr=True, *, parse_seconds=None):
    output = Path(output)
    if output.exists():
        raise MigrationError('输出目录已存在，请选择新的目录。')
    if not records:
        raise MigrationError('没有可输出的网络记录。')
    qr_error = None
    requested_qr = make_qr
    if make_qr:
        try:
            import qrcode
            import png
        except ImportError:
            make_qr = False
            qr_error = '缺少二维码依赖 qrcode 或 pypng。可运行 python -m pip install -r requirements.txt。'
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.wifi-migrate-', dir=output.parent))
    manifest = []

    def write(relative, data):
        with (stage / relative).open('xb') as stream:
            stream.write(data)
        manifest.append(_manifest_entry(relative, data))

    def write_json(relative, obj):
        write(relative, json.dumps(obj, ensure_ascii=False, indent=2).encode('utf-8'))

    try:
        write_json('networks.json', {'schema': 1, 'networks': records})
        candidates = [item for row in records if (item := app_record(row)) is not None]
        write_json('wifi-password-manager.json', candidates)
        items = []
        if make_qr:
            (stage / 'qr').mkdir()
        with io.StringIO(newline='') as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(['ID', 'SSID', 'Authentication', 'Password', 'Hidden', 'SecurityTypes', 'QRStatus', 'QRFile'])
            for row in records:
                payload, reason = qr_payload(row)
                filename, encoded = '', ''
                if payload and make_qr:
                    if not re.fullmatch(r'[a-zA-Z0-9_-]+', row['id']):
                        raise MigrationError('记录编号不能用作二维码文件名，请重新读取源文件。')
                    try:
                        data = _qr_bytes(payload, qrcode, png)
                    except (ValueError, qrcode.exceptions.DataOverflowError):
                        reason = 'qr_generation_failed'
                        qr_error = '部分二维码生成失败。CSV 和 JSON 已保留，请查看 CSV 的 QRStatus。'
                    else:
                        # A failed file write invalidates the run. Only an unsupported
                        # QR payload may be skipped independently of the other outputs.
                        filename = row['id'] + '.png'
                        write('qr/' + filename, data)
                        encoded = base64.b64encode(data).decode('ascii')
                elif payload and requested_qr:
                    reason = 'qr_dependency_missing'
                elif not requested_qr:
                    reason = 'not_requested'
                writer.writerow([row['id'], row['ssid'], ', '.join(row['security']), row['password'], row['hidden'],
                                 ','.join(map(str, row['security_types'])), reason, filename])
                items.append({'id': row['id'], 'ssid': row['ssid'], 'security': '/'.join(row['security']),
                              'hidden': row['hidden'], 'image': encoded, 'reason': reason})
            write('wifi.csv', csv_file.getvalue().encode('utf-8-sig'))
        write('review.html', _review(items, digest).encode('utf-8'))
        summary = summarize(records)
        summary.update(version=__version__, source_kind=source_kind, source_content_sha256=digest,
                       qr_written=sum(bool(row['image']) for row in items), phone_import_verified=False,
                       app_records=len(candidates), app_skipped=len(records) - len(candidates),
                       app_adapter_status='experimental_schema_only')
        if parse_seconds is not None:
            summary['parse_seconds'] = parse_seconds
        if qr_error:
            summary['qr_warning'] = qr_error
        write_json('summary.json', summary)
        manifest.sort(key=lambda item: item['path'])
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        if output.exists():
            raise MigrationError('输出目录已被其他操作创建，已停止写入。')
        stage.rename(output)
        return summary
    finally:
        if stage.exists():
            shutil.rmtree(stage)

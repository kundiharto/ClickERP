from html import escape

from odoo import http
from werkzeug.exceptions import NotFound
from odoo.exceptions import UserError
from odoo.http import request

PAGE = '''<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<style>body{font-family:system-ui,sans-serif;margin:0;background:#f4f5f7;color:#222}main{max-width:860px;margin:0 auto;padding:16px}
.card{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:16px;margin-bottom:16px}label{display:block;font-weight:600;margin:12px 0 4px}
input[type=text],input[type=date],textarea,select{width:100%%;padding:8px;border:1px solid #bbb;border-radius:4px;box-sizing:border-box}
canvas{border:1px dashed #888;background:#fff;touch-action:none;width:100%%;max-width:420px;height:140px;display:block}
button{padding:8px 16px;border:0;border-radius:4px;background:#2563eb;color:#fff;cursor:pointer;margin:8px 8px 0 0}button.secondary{background:#e5e7eb;color:#222}
.msg{padding:10px;border-radius:4px;margin-top:10px}.err{background:#fee2e2}.ok{background:#dcfce7}.small{color:#666;font-size:.85em}</style></head>
<body><main>%(body)s</main>%(script)s</body></html>'''


def page(title, body, script=''):
    html = PAGE % {'title': escape(title), 'body': body, 'script': script}
    return request.make_response(html, [('Content-Type', 'text/html; charset=utf-8'),
                                        ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                                        ('Cache-Control', 'no-store')])


class SignController(http.Controller):

    def _signer(self, token):
        return request.env['clickerp.sign.signer']._by_token(token)

    def _ctx(self):
        return request.httprequest.remote_addr or '', request.httprequest.headers.get('User-Agent', '')

    @http.route('/sign/<string:token>', type='http', auth='public', methods=['GET'])
    def sign_page(self, token, **kw):
        signer = self._signer(token)
        if not signer:
            return page('Tidak tersedia', '<div class="card"><h2>Tautan tidak berlaku</h2><p>Permintaan ini sudah selesai, dibatalkan, kedaluwarsa, atau menunggu giliran Anda.</p></div>')
        req = signer.request_id
        req._log('opened', signer, '', *self._ctx())
        head = '<div class="card"><h2>%s</h2><p>Untuk: <b>%s</b> (%s)</p>%s<p class="small">Tanda tangan elektronik ini tidak tersertifikasi (bukan PSrE).</p></div>' % (
            escape(req.name), escape(signer.name or ''), escape(signer.role_id.name),
            ('<p>%s</p>' % escape(req.message)) if req.message else '')
        pdf = '<div class="card"><iframe src="/sign/%s/pdf" style="width:100%%;height:60vh;border:0" title="Dokumen"></iframe></div>' % escape(token)
        otp = ''
        if signer.extra_auth == 'email_code' and not signer.otp_verified:
            otp = ('<div class="card" id="otp"><h3>Verifikasi kode email</h3><p>Kami mengirim kode 6 digit ke email Anda.</p>'
                   '<button type="button" class="secondary" id="otp-send">Kirim kode</button>'
                   '<input type="text" id="otp-code" inputmode="numeric" maxlength="6" placeholder="Kode"><button type="button" id="otp-check">Verifikasi</button></div>')
        fields_html = []
        for item in signer._items():
            label = '<label>%s%s</label>' % (escape(item.name or dict(item._fields['type'].selection)[item.type]), ' *' if item.required else '')
            tip = '<div class="small">%s</div>' % escape(item.tip) if item.tip else ''
            attrs = 'data-item="%s" data-type="%s" data-required="%s"' % (item.id, item.type, '1' if item.required else '0')
            auto = signer._autofill(item) if item.linked_field else ''
            ro = ' readonly' if item.read_only and auto else ''
            if item.type in ('signature', 'initial'):
                control = ('<canvas %s width="420" height="140"></canvas><button type="button" class="secondary" data-clear="%s">Hapus</button>'
                           '<input type="text" data-typed="%s" placeholder="atau ketik nama untuk dijadikan tanda tangan">') % (attrs, item.id, item.id)
            elif item.type == 'multiline':
                control = '<textarea %s rows="3" placeholder="%s"%s>%s</textarea>' % (attrs, escape(item.placeholder or ''), ro, escape(auto))
            elif item.type == 'checkbox':
                control = '<input type="checkbox" %s>' % attrs
            elif item.type == 'date':
                control = '<input type="date" %s value="%s"%s>' % (attrs, escape(auto), ro)
            elif item.type == 'selection':
                control = '<select %s>%s</select>' % (attrs, '<option value=""></option>' + ''.join(
                    '<option>%s</option>' % escape(o) for o in item._option_list()))
            else:
                control = '<input type="text" %s placeholder="%s" value="%s"%s>' % (attrs, escape(item.placeholder or ''), escape(auto), ro)
            fields_html.append(label + tip + control)
        if any(i.type in ('signature', 'initial') for i in signer._items()):
            fields_html.append('<label><input type="checkbox" id="remember"> Ingat tanda tangan saya di peramban ini</label>'
                               '<div class="small">Tersimpan hanya di perangkat ini, tidak dikirim ke server. Jangan dicentang di komputer bersama.</div>')
        form = ('<div class="card" id="form"><h3>Isian Anda</h3>%s<div id="msg"></div>'
                '<button type="button" id="submit">Tandatangani</button><button type="button" class="secondary" id="decline">Tolak</button></div>') % ''.join(fields_html)
        script = '<script>window.SIGN_TOKEN=%r;window.SIGN_NEEDS_OTP=%s;</script><script src="/clickerp_sign/static/src/public/sign_page.js"></script>' % (
            token, 'true' if otp else 'false')
        return page(req.name, head + pdf + otp + form, script)

    @http.route('/sign/<string:token>/pdf', type='http', auth='public', methods=['GET'])
    def sign_pdf(self, token, **kw):
        signer = self._signer(token)
        if not signer or not signer.request_id.datas:
            raise NotFound()
        content = signer.request_id.datas.content
        return request.make_response(content, [('Content-Type', 'application/pdf'), ('Content-Length', str(len(content))),
                                               ('Content-Disposition', 'inline; filename="dokumen.pdf"'),
                                               ('X-Content-Type-Options', 'nosniff'), ('Cache-Control', 'no-store')])

    def _call(self, token, func):
        signer = self._signer(token)
        if not signer:
            return {'ok': False, 'error': 'Tautan tidak berlaku.'}
        try:
            return dict(func(signer), ok=True)
        except UserError as exc:
            return {'ok': False, 'error': str(exc)}

    @http.route('/sign/<string:token>/otp/send', type='jsonrpc', auth='public', methods=['POST'])
    def otp_send(self, token, **kw):
        return self._call(token, lambda s: {'sent': s.send_otp(self._ctx()[0])})

    @http.route('/sign/<string:token>/otp/verify', type='jsonrpc', auth='public', methods=['POST'])
    def otp_verify(self, token, code='', **kw):
        def run(signer):
            if not signer.verify_otp(code, self._ctx()[0]):
                raise UserError('Kode salah atau kedaluwarsa.')
            return {}
        return self._call(token, run)

    @http.route('/sign/<string:token>/submit', type='jsonrpc', auth='public', methods=['POST'])
    def submit(self, token, values=None, **kw):
        def run(signer):
            if not isinstance(values, dict):
                raise UserError('Isian tidak valid.')
            signer.submit(values, *self._ctx())
            return {}
        return self._call(token, run)

    @http.route('/sign/<string:token>/decline', type='jsonrpc', auth='public', methods=['POST'])
    def decline(self, token, reason='', **kw):
        def run(signer):
            reason_text = (reason or '').strip()[:500]
            if not reason_text:
                raise UserError('Isi alasan penolakan.')
            signer.request_id._refuse(signer, reason_text, *self._ctx())
            return {}
        return self._call(token, run)

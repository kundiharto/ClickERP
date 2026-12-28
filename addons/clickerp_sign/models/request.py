import base64
import hashlib
import io
import json
import re
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html_escape
from odoo.tools.pdf import PdfReader, PdfWriter

STATES = [('draft', 'Draf'), ('sent', 'Untuk Ditandatangani'), ('signed', 'Ditandatangani'),
          ('refused', 'Ditolak'), ('cancel', 'Dibatalkan'), ('expired', 'Kedaluwarsa')]
SIGNER_STATES = [('waiting', 'Menunggu Giliran'), ('sent', 'Untuk Ditandatangani'), ('completed', 'Selesai'), ('refused', 'Menolak')]
OTP_MINUTES, OTP_MAX_TRIES = 10, 5
MAX_IMAGE = 400 * 1024
PNG_HEADER = b'\x89PNG\r\n\x1a\n'
LEGAL_NOTICE = ('Dokumen ini ditandatangani dengan tanda tangan elektronik TIDAK tersertifikasi (bukan penyelenggara sertifikasi elektronik/PSrE). '
                'Keabsahan dan kekuatan pembuktiannya bergantung pada jenis dokumen dan ketentuan hukum yang berlaku.')


def page_frame(page):
    """(lebar, tinggi, pemindah) halaman seperti yang dilihat orang. Letak bidang adalah persen dari tampilan itu, sama dengan penyunting letak di templat,
    sedangkan isi PDF ditulis di koordinat lembarnya: halaman bisa diputar, dan bagian yang tampil bisa tidak mulai dari pojok lembar."""
    box, turn = page.cropbox, int(page.get('/Rotate') or 0) % 360
    left, down, wide, high = float(box.left), float(box.bottom), float(box.width), float(box.height)
    if turn == 90:
        return high, wide, (0, 1, -1, 0, left + wide, down)
    if turn == 180:
        return wide, high, (-1, 0, 0, -1, left + wide, down + high)
    if turn == 270:
        return high, wide, (0, -1, 1, 0, left, down + high)
    return wide, high, (1, 0, 0, 1, left, down)


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


class SignRequest(models.Model):
    _name = 'clickerp.sign.request'
    _description = 'Permintaan Tanda Tangan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nama Dokumen', required=True, tracking=True)
    template_id = fields.Many2one('clickerp.sign.template', 'Templat', required=True, ondelete='restrict')
    state = fields.Selection(STATES, 'Status', default='draft', tracking=True, copy=False, index=True)
    datas = fields.Binary('PDF Asli', attachment=True)
    doc_hash = fields.Char('Hash SHA-256 Dokumen Asli', readonly=True, copy=False)
    signer_ids = fields.One2many('clickerp.sign.signer', 'request_id', 'Penandatangan', copy=False)
    signing_order = fields.Boolean('Berurutan', help='Penandatangan menerima giliran sesuai urutan.')
    valid_until = fields.Date('Berlaku Sampai')
    reminder_days = fields.Integer('Pengingat Tiap (hari)', default=0, help='0 = tanpa pengingat.')
    last_reminder = fields.Date(copy=False)
    message = fields.Text('Pesan untuk Penandatangan')
    cc_partner_ids = fields.Many2many('res.partner', 'clickerp_sign_req_cc_rel', 'request_id', 'partner_id', string='Tembusan (CC)')
    folder_id = fields.Many2one(
        'clickerp.documents.folder', 'Simpan Hasil di Folder',
        help='Kosong: masuk Kotak Masuk dan hanya terbaca orang yang boleh membuka data asalnya. Kontrak karyawan selalu hanya terbaca petugas SDM.')
    res_model = fields.Char('Model Terkait')
    res_id = fields.Many2oneReference('Rekaman Terkait', model_field='res_model')
    signed_datas = fields.Binary('PDF Bertanda Tangan', attachment=True, copy=False)
    certificate_datas = fields.Binary('Sertifikat Penyelesaian', attachment=True, copy=False)
    signed_hash = fields.Char('Hash SHA-256 Hasil', readonly=True, copy=False)
    completed_on = fields.Datetime(copy=False, readonly=True)
    log_ids = fields.One2many('clickerp.sign.log', 'request_id', 'Jejak Audit')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    signer_summary = fields.Char(compute='_compute_signer_summary')

    @api.depends('signer_ids.state')
    def _compute_signer_summary(self):
        for rec in self:
            done = len(rec.signer_ids.filtered(lambda s: s.state == 'completed'))
            rec.signer_summary = '%s/%s' % (done, len(rec.signer_ids))

    # ------------------------------------------------------------------ pembuatan
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            tpl = self.env['clickerp.sign.template'].browse(vals.get('template_id'))
            if tpl and not vals.get('datas'):
                vals['datas'] = tpl.datas
            if tpl and 'valid_until' not in vals and tpl.valid_days:
                vals['valid_until'] = fields.Date.add(fields.Date.context_today(self), days=tpl.valid_days)
        recs = super().create(vals_list)
        for rec in recs:
            rec.doc_hash = sha(rec.datas.content) if rec.datas else False
        return recs

    def _log(self, action, signer=None, detail='', ip='', ua=''):
        self.ensure_one()
        prev = self.sudo().log_ids.sorted('id')[-1:].hash or ''
        stamp = fields.Datetime.now()
        payload = '|'.join([prev, str(self.id), action, str(signer.id if signer else 0), detail or '', ip or '', str(stamp)])
        return self.env['clickerp.sign.log'].sudo().create({
            'request_id': self.id, 'signer_id': signer.id if signer else False, 'action': action,
            'detail': detail or '', 'ip': ip or '', 'user_agent': (ua or '')[:250], 'date': stamp, 'hash': sha(payload)})

    # ------------------------------------------------------------------ alur
    def _check_ready(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Hanya permintaan Draf yang dapat dikirim.'))
            if not rec.signer_ids:
                raise UserError(self.env._('Tambahkan penandatangan terlebih dahulu.'))
            roles = rec.template_id.item_ids.role_id
            missing = roles - rec.signer_ids.role_id
            if missing:
                raise UserError(self.env._('Peran belum punya penandatangan: %s.', ', '.join(missing.mapped('name'))))
            for signer in rec.signer_ids:
                if not signer.email:
                    raise UserError(self.env._('Penandatangan "%s" belum punya email.', signer.name))
            if rec.valid_until and rec.valid_until < fields.Date.context_today(rec):
                raise UserError(self.env._('Tanggal berlaku sudah lewat.'))

    def action_send(self):
        self._check_ready()
        for rec in self:
            rec.state = 'sent'
            first = min(rec.signer_ids.mapped('order')) if rec.signing_order else None
            for signer in rec.signer_ids:
                signer.token = secrets.token_urlsafe(24)
                if rec.signing_order and signer.order != first:
                    signer.state = 'waiting'
                else:
                    signer.state = 'sent'
                    rec._send_signer_mail(signer)
            rec._log('sent', detail=', '.join(rec.signer_ids.mapped('email')))
        return True

    def _base_url(self):
        return self.env['ir.config_parameter'].sudo().get_str('web.base.url')

    def _send_signer_mail(self, signer, reminder=False):
        self.ensure_one()
        self.env.ref('clickerp_sign.mail_template_signer_request').clickerp_send(
            self, signer.email, email_from=self.env.user.email_formatted or None,
            link='%s/sign/%s' % (self._base_url(), signer.token), signer_name=signer.name,
            subject_prefix=self.env._('Pengingat: ') if reminder else '')
        self._log('mail_reminder' if reminder else 'mail_sent', signer, signer.email)

    def action_cancel(self):
        for rec in self:
            if rec.state not in ('draft', 'sent'):
                raise UserError(self.env._('Hanya permintaan Draf atau Untuk Ditandatangani yang dapat dibatalkan.'))
            rec.state = 'cancel'
            rec.signer_ids.write({'token': False})
            rec._log('cancelled')
        return True

    def action_resend(self):
        for rec in self:
            if rec.state != 'sent':
                raise UserError(self.env._('Hanya permintaan berstatus Untuk Ditandatangani yang dapat dikirim ulang.'))
            for signer in rec.signer_ids.filtered(lambda s: s.state == 'sent'):
                rec._send_signer_mail(signer, reminder=True)
        return True

    def action_back_to_draft(self):
        for rec in self:
            if rec.state not in ('cancel', 'refused', 'expired'):
                raise UserError(self.env._('Hanya permintaan dibatalkan, ditolak, atau kedaluwarsa yang dapat dikembalikan ke draf.'))
            rec.signer_ids.write({'state': 'waiting', 'token': False, 'signed_on': False, 'otp_verified': False})
            rec.signer_ids.value_ids.unlink()
            rec.state = 'draft'
            rec._log('reset')
        return True

    def replace_signer(self, signer_id, partner_id):
        """Ganti penandatangan yang belum selesai (mis. email salah)."""
        self.ensure_one()
        signer = self.signer_ids.filtered(lambda s: s.id == signer_id)
        if not signer or signer.state == 'completed':
            raise UserError(self.env._('Penandatangan tidak dapat diganti.'))
        old = signer.email
        signer.partner_id = partner_id
        if self.state == 'sent' and signer.state == 'sent':
            signer.token = secrets.token_urlsafe(24)
            self._send_signer_mail(signer)
        self._log('signer_replaced', signer, '%s → %s' % (old, signer.email))
        return True

    # ------------------------------------------------------------------ kemajuan
    def _signer_done(self, signer):
        self.ensure_one()
        pending = self.signer_ids.filtered(lambda s: s.state != 'completed')
        if not pending:
            self._complete()
            return
        if self.signing_order:
            current = self.signer_ids.filtered(lambda s: s.state == 'sent')
            if not current:
                nxt = min(pending.mapped('order'))
                for s in pending.filtered(lambda s: s.order == nxt):
                    s.state = 'sent'
                    self._send_signer_mail(s)

    def _refuse(self, signer, reason, ip='', ua=''):
        self.ensure_one()
        signer.state = 'refused'
        self.state = 'refused'
        self._log('refused', signer, reason, ip, ua)
        self.message_post(body=self.env._('%s menolak menandatangani. Alasan: %s', signer.name, reason))
        for other in self.signer_ids - signer:
            other.token = False

    @api.model
    def _cron_expire_and_remind(self):
        today = fields.Date.context_today(self)
        for rec in self.search([('state', '=', 'sent')]):
            if rec.valid_until and rec.valid_until < today:
                rec.state = 'expired'
                rec._log('expired')
                continue
            if rec.reminder_days and (not rec.last_reminder or (today - rec.last_reminder).days >= rec.reminder_days) \
                    and (today - fields.Date.to_date(rec.create_date)).days >= rec.reminder_days:
                for signer in rec.signer_ids.filtered(lambda s: s.state == 'sent'):
                    rec._send_signer_mail(signer, reminder=True)
                rec.last_reminder = today

    # ------------------------------------------------------------------ penyelesaian
    def _complete(self):
        self.ensure_one()
        original = self.datas.content
        final = self._compose_signed_pdf(original)
        self.write({'signed_datas': base64.b64encode(final).decode(), 'signed_hash': sha(final),
                    'completed_on': fields.Datetime.now()})
        self._log('completed', detail=self.signed_hash)
        certificate = self._build_certificate()
        self.certificate_datas = base64.b64encode(certificate).decode()
        self.state = 'signed'
        self.signer_ids.write({'token': False})
        base = re.sub(r'\.pdf$', '', self.name, flags=re.I)
        self.env['clickerp.documents.document'].sudo().create([
            {'name': name % base, 'datas': base64.b64encode(content).decode(), **self._result_place()}
            for name, content in (('%s (ditandatangani).pdf', final), ('%s (sertifikat).pdf', certificate))])
        attachments = self.env['ir.attachment'].sudo().create([
            {'name': '%s (ditandatangani).pdf' % base, 'raw': final, 'res_model': self._name, 'res_id': self.id},
            {'name': '%s (sertifikat).pdf' % base, 'raw': certificate, 'res_model': self._name, 'res_id': self.id}])
        self.message_post(body=self.env._('Semua penandatangan selesai. Dokumen dan sertifikat terlampir.'),
                          attachment_ids=attachments.ids)
        recipients = self.signer_ids.partner_id | self.cc_partner_ids
        template = self.env.ref('clickerp_sign.mail_template_completed')
        for partner in recipients.filtered('email'):
            template.clickerp_send(self, partner.email, attachment_ids=attachments.ids)
        if self.res_model and self.res_id and self.res_model in self.env:
            record = self.env[self.res_model].sudo().browse(self.res_id).exists()
            if record and hasattr(record, 'message_post'):
                record.message_post(body=self.env._('Dokumen "%s" selesai ditandatangani.', self.name),
                                    attachment_ids=[] if self._result_is_secret() else attachments.ids)
            if record and hasattr(record, '_clickerp_on_signed'):
                record._clickerp_on_signed(self)

    def _result_place(self):
        """Folder dan izin hasilnya. Folder yang dipilih pengirim menentukan siapa yang membacanya. Tanpa pilihan, dan selalu untuk dokumen
        tertutup seperti kontrak kerja, hasilnya hanya terbaca orang yang boleh membuka data asalnya."""
        self.ensure_one()
        record = self.sudo()._linked_record()
        closed = record._clickerp_sign_folder() if hasattr(record, '_clickerp_sign_folder') else self.env['clickerp.documents.folder']
        source = self if record is None or not getattr(record, '_clickerp_sign_follow', True) or self._result_is_secret() else record
        return {'folder_id': (self.folder_id or closed or self.env.ref('clickerp_documents.folder_inbox')).id,
                'follow_source': bool(closed) or not self.folder_id or self._result_is_secret(), 'res_model': source._name, 'res_id': source.id}

    def _result_is_secret(self):
        """Benar bila isinya tidak boleh ikut terbaca semua orang yang bisa membuka data asalnya. Modul lain yang menentukannya; bawaannya tidak ada."""
        return False

    def _linked_record(self):
        self.ensure_one()
        return (self.env[self.res_model].browse(self.res_id).exists() or None) if self.res_id and self.res_model in self.env else None

    @api.model
    def _close_open_results(self):
        """Hasil lama yang tersimpan tanpa folder pilihan ikut aturan `_result_place`. Dijalankan sekali saat pembaruan."""
        documents = self.env['clickerp.documents.document'].sudo().with_context(active_test=False).search([
            ('res_model', '=', self._name), ('follow_source', '=', False), ('name', 'like', '.pdf')])
        inbox = self.env.ref('clickerp_documents.folder_inbox')
        for request in self.sudo().browse(set(documents.mapped('res_id'))).exists():
            place = request._result_place()
            if place['follow_source']:
                mine = documents.filtered(lambda d: d.res_id == request.id)
                # Yang sudah dipindahkan orang ke folder lain tetap di sana.
                mine.filtered(lambda d: d.folder_id != inbox).write({k: v for k, v in place.items() if k != 'folder_id'})
                mine.filtered(lambda d: d.folder_id == inbox).write(place)

    def _compose_signed_pdf(self, original):
        from reportlab.lib.utils import ImageReader, simpleSplit
        from reportlab.pdfgen import canvas
        reader = PdfReader(io.BytesIO(original))
        writer = PdfWriter()
        values = self.signer_ids.value_ids
        for index, page in enumerate(reader.pages):
            here = values.filtered(lambda v: v.item_id.page == index + 1 and (v.text or v.image))
            if here:
                width, height, matrix = page_frame(page)
                buf = io.BytesIO()
                cv = canvas.Canvas(buf, pagesize=(width, height))
                cv.transform(*matrix)
                for val in here:
                    item = val.item_id
                    x, w = item.pos_x / 100 * width, item.width / 100 * width
                    h = item.height / 100 * height
                    y = height - (item.pos_y / 100 * height) - h
                    if val.image:
                        cv.drawImage(ImageReader(io.BytesIO(val.image.content)), x, y, w, h,
                                     preserveAspectRatio=True, mask='auto', anchor='c')
                    elif item.type == 'checkbox':
                        if val.text == 'true':
                            cv.setFont('Helvetica-Bold', max(8, h * 0.8))
                            cv.drawString(x + 2, y + h * 0.15, 'X')
                    elif item.type == 'multiline':
                        cv.setFont('Helvetica', 9)
                        for n, line in enumerate(simpleSplit(val.text, 'Helvetica', 9, w)):
                            cv.drawString(x + 2, y + h - 10 - n * 11, line)
                    else:
                        size = max(7, min(11, h * 0.6))
                        cv.setFont('Helvetica', size)
                        cv.drawString(x + 2, y + (h - size) / 2, val.text[:200])
                cv.save()
                buf.seek(0)
                stamp = PdfReader(buf).pages[0]
                stamp.mediabox = page.mediabox      # yang di luar kotak ini dipotong saat ditempel
                page.merge_page(stamp)
            writer.add_page(page)
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    def _build_certificate(self):
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        styles = getSampleStyleSheet()
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, title='Sertifikat Penyelesaian')
        esc = lambda t: html_escape(str(t or ''))
        story = [Paragraph('Sertifikat Penyelesaian Tanda Tangan', styles['Title']),
                 Paragraph('Dokumen: <b>%s</b>' % esc(self.name), styles['Normal']),
                 Paragraph('Dibuat oleh: %s pada %s' % (esc(self.create_uid.name), self.create_date), styles['Normal']),
                 Paragraph('Selesai pada: %s' % self.completed_on, styles['Normal']),
                 Paragraph('Hash SHA-256 dokumen asli: <font size=7>%s</font>' % self.doc_hash, styles['Normal']),
                 Paragraph('Hash SHA-256 dokumen bertanda tangan: <font size=7>%s</font>' % self.signed_hash, styles['Normal']),
                 Spacer(1, 12), Paragraph('Penandatangan', styles['Heading2'])]
        rows = [['Nama / Email', 'Peran', 'Waktu', 'IP', 'Verifikasi', 'Hash']]
        for s in self.signer_ids:
            rows.append([Paragraph('%s<br/>%s' % (esc(s.name), esc(s.email)), styles['BodyText']), esc(s.role_id.name),
                         str(s.signed_on or ''), esc(s.ip), 'Kode email' if s.otp_verified else 'Tautan email',
                         Paragraph('<font size=6>%s</font>' % esc(s.signatory_hash), styles['BodyText'])])
        table = Table(rows, colWidths=[110, 55, 75, 60, 55, 110], repeatRows=1)
        table.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey), ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                                   ('FONTSIZE', (0, 0), (-1, -1), 7), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
        story += [table, Spacer(1, 12), Paragraph('Jejak audit (berantai hash)', styles['Heading2'])]
        logs = [['#', 'Waktu', 'Peristiwa', 'Pelaku', 'IP', 'Hash']]
        for n, log in enumerate(self.log_ids.sorted('id'), 1):
            logs.append([str(n), str(log.date), esc(log.action), esc(log.signer_id.name), esc(log.ip),
                         Paragraph('<font size=6>%s</font>' % log.hash[:24], styles['BodyText'])])
        t2 = Table(logs, colWidths=[20, 85, 90, 100, 65, 105], repeatRows=1)
        t2.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey), ('FONTSIZE', (0, 0), (-1, -1), 7)]))
        story += [t2, Spacer(1, 12), Paragraph('<i>%s</i>' % esc(LEGAL_NOTICE), styles['Italic'])]
        doc.build(story)
        return buf.getvalue()

    def action_open_signed(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s/%s/signed_datas?download=true' % (self._name, self.id)}

    def action_open_certificate(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s/%s/certificate_datas?download=true' % (self._name, self.id)}


class SignSigner(models.Model):
    _name = 'clickerp.sign.signer'
    _description = 'Penandatangan'
    _order = 'order, id'

    request_id = fields.Many2one('clickerp.sign.request', required=True, ondelete='cascade', index=True)
    role_id = fields.Many2one('clickerp.sign.role', 'Peran', required=True)
    partner_id = fields.Many2one('res.partner', 'Kontak', required=True)
    name = fields.Char(related='partner_id.name', store=True)
    email = fields.Char(related='partner_id.email', store=True)
    order = fields.Integer('Urutan', default=1)
    state = fields.Selection(SIGNER_STATES, 'Status', default='waiting', required=True)
    token = fields.Char(copy=False, index=True)
    extra_auth = fields.Selection([('none', 'Tautan email saja'), ('email_code', 'Tautan + kode email')], 'Verifikasi', default='none', required=True)
    otp_hash = fields.Char(copy=False)
    otp_expires = fields.Datetime(copy=False)
    otp_tries = fields.Integer(copy=False)
    otp_verified = fields.Boolean(copy=False)
    signed_on = fields.Datetime(copy=False)
    ip = fields.Char(copy=False)
    user_agent = fields.Char(copy=False)
    signatory_hash = fields.Char(copy=False)
    value_ids = fields.One2many('clickerp.sign.value', 'signer_id', copy=False)
    sign_url = fields.Char(compute='_compute_sign_url')

    def _compute_sign_url(self):
        for rec in self:
            rec.sign_url = '%s/sign/%s' % (rec.request_id._base_url(), rec.token) if rec.token and rec.state == 'sent' else False

    @api.model
    def _by_token(self, token):
        """Penandatangan aktif untuk token (permintaan harus berstatus Untuk Ditandatangani)."""
        if not token:
            return self.browse()
        signer = self.sudo().search([('token', '=', token), ('state', '=', 'sent')], limit=1)
        req = signer.request_id
        if not signer or req.state != 'sent':
            return self.browse()
        if req.valid_until and req.valid_until < fields.Date.context_today(self):
            return self.browse()
        return signer

    def _items(self):
        self.ensure_one()
        return self.request_id.template_id.item_ids.filtered(lambda i: i.role_id == self.role_id)

    def _autofill(self, item):
        self.ensure_one()
        partner = self.partner_id
        return {'name': partner.name, 'email': partner.email, 'phone': partner.phone or partner.mobile,
                'company': partner.commercial_company_name or partner.parent_id.name,
                'today': str(fields.Date.context_today(self))}.get(item.linked_field) or ''

    # --- OTP email
    def send_otp(self, ip=''):
        self.ensure_one()
        code = '%06d' % secrets.randbelow(10 ** 6)
        self.write({'otp_hash': sha('%s:%s:%s' % (self.id, self.token, code)),
                    'otp_expires': fields.Datetime.now() + timedelta(minutes=OTP_MINUTES), 'otp_tries': 0})
        self.env.ref('clickerp_sign.mail_template_otp').clickerp_send(self, self.email, code=code, minutes=OTP_MINUTES)
        self.request_id._log('otp_sent', self, '', ip)
        return True

    def verify_otp(self, code, ip=''):
        self.ensure_one()
        if not self.otp_hash or not self.otp_expires or self.otp_expires < fields.Datetime.now():
            return False
        if self.otp_tries >= OTP_MAX_TRIES:
            return False
        self.otp_tries += 1
        ok = secrets.compare_digest(self.otp_hash, sha('%s:%s:%s' % (self.id, self.token, str(code).strip())))
        if ok:
            self.write({'otp_verified': True, 'otp_hash': False})
        self.request_id._log('otp_verified' if ok else 'otp_failed', self, '', ip)
        return ok

    # --- kirim isian
    def submit(self, values, ip='', ua=''):
        """values: {item_id(str): teks atau data-URL PNG}. Memvalidasi lalu menyelesaikan penandatangan."""
        self.ensure_one()
        if self.extra_auth == 'email_code' and not self.otp_verified:
            raise UserError(self.env._('Verifikasi kode email diperlukan.'))
        items = self._items()
        clean = {}
        for item in items:
            raw = values.get(str(item.id))
            if item.linked_field and (item.read_only or not raw):
                raw = self._autofill(item)
            raw = '' if raw is None else str(raw)
            if item.type in ('signature', 'initial'):
                if not raw:
                    if item.required:
                        raise UserError(self.env._('Bidang "%s" wajib diisi.', item.name or item.type))
                    continue
                clean[item.id] = ('image', self._decode_png(raw))
                continue
            if item.type == 'checkbox':
                raw = 'true' if raw in ('true', '1', 'on') else 'false'
                if item.required and raw != 'true':
                    raise UserError(self.env._('Bidang "%s" wajib dicentang.', item.name or 'Kotak'))
            elif not raw.strip():
                if item.required:
                    raise UserError(self.env._('Bidang "%s" wajib diisi.', item.name or item.type))
                continue
            if len(raw) > 2000:
                raise UserError(self.env._('Isian terlalu panjang.'))
            if item.type == 'selection' and raw not in item._option_list():
                raise UserError(self.env._('Pilihan tidak valid untuk "%s".', item.name))
            if item.type == 'date' and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
                raise UserError(self.env._('Tanggal harus berformat YYYY-MM-DD.'))
            clean[item.id] = ('text', raw)
        Value = self.env['clickerp.sign.value'].sudo()
        self.value_ids.unlink()
        for item_id, (kind, content) in clean.items():
            Value.create({'signer_id': self.id, 'item_id': item_id,
                          'text': content if kind == 'text' else False,
                          'image': base64.b64encode(content).decode() if kind == 'image' else False})
        now = fields.Datetime.now()
        req = self.request_id
        payload = json.dumps({'req': req.id, 'signer': self.id, 'doc': req.doc_hash, 'ip': ip, 'at': str(now),
                              'values': {str(k): (v[1] if v[0] == 'text' else sha(v[1])) for k, v in clean.items()}}, sort_keys=True)
        self.write({'state': 'completed', 'signed_on': now, 'ip': ip, 'user_agent': (ua or '')[:250],
                    'signatory_hash': sha(payload)})
        req._log('signed', self, '', ip, ua)
        req._signer_done(self)
        return True

    def _decode_png(self, data_url):
        match = re.fullmatch(r'data:image/png;base64,([A-Za-z0-9+/=]+)', data_url or '')
        if not match:
            raise UserError(self.env._('Tanda tangan harus berupa gambar PNG.'))
        try:
            raw = base64.b64decode(match.group(1), validate=True)
        except ValueError:
            raise UserError(self.env._('Gambar tanda tangan rusak.'))
        if not raw.startswith(PNG_HEADER) or len(raw) > MAX_IMAGE:
            raise UserError(self.env._('Gambar tanda tangan tidak valid atau terlalu besar.'))
        return raw


class SignValue(models.Model):
    _name = 'clickerp.sign.value'
    _description = 'Isian Penandatangan'

    signer_id = fields.Many2one('clickerp.sign.signer', required=True, ondelete='cascade', index=True)
    item_id = fields.Many2one('clickerp.sign.item', required=True, ondelete='cascade')
    text = fields.Text('Isian')
    image = fields.Binary('Gambar', attachment=True)


class SignLog(models.Model):
    _name = 'clickerp.sign.log'
    _description = 'Jejak Audit Tanda Tangan'
    _order = 'id'

    request_id = fields.Many2one('clickerp.sign.request', required=True, ondelete='cascade', index=True)
    signer_id = fields.Many2one('clickerp.sign.signer', ondelete='set null')
    action = fields.Char('Peristiwa', required=True)
    detail = fields.Char('Rincian')
    ip = fields.Char('IP')
    user_agent = fields.Char('Agen Pengguna')
    date = fields.Datetime('Waktu', default=fields.Datetime.now)
    hash = fields.Char('Hash Berantai')

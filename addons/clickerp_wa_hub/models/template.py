import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lib import text
from .binding import GENERIC
from .inbox import CATEGORIES

TONES = [('friendly', 'Ramah'), ('formal', 'Resmi'), ('brief', 'Singkat')]
POLICIES = [('auto', 'Otomatis'), ('session_freeform', 'Teks bebas dalam sesi'), ('baileys_only', 'Hanya jalur biasa'),
            ('official_preferred', 'Utamakan template resmi'), ('official_only', 'Hanya template resmi')]
ROLES = [('any', 'Siapa Saja'), ('customer', 'Pelanggan'), ('vendor', 'Pemasok'), ('applicant', 'Pelamar')]
_SUPPLIER = {'message_category': 'negotiation', 'recipient_role': 'vendor',
             'optional_fallbacks': 'nama=Bapak/Ibu\nnomor=terakhir\nbarang=barang yang kami minta\nberlaku_sampai=waktu dekat'}
CONDITIONAL_TEMPLATES = [
    ('template_supplier_followup', 'pi.supplier.quotation', {
        **_SUPPLIER, 'name': 'Pemasok: Tindak Lanjut Penawaran', 'condition_facts': 'validity=valid', 'priority': 15,
        'body': 'Halo {{nama}}, terima kasih atas penawaran {{nomor}} untuk {{barang}}, berlaku sampai {{berlaku_sampai}}.\n\n'
                'Boleh kami minta kepastian ketersediaan barang dan perkiraan waktu kirimnya?\n\n{{pengirim}}, {{perusahaan}}',
        'body_formal': 'Yth. {{nama}},\n\nKami telah menerima penawaran {{nomor}} untuk {{barang}}, berlaku sampai {{berlaku_sampai}}. '
                       'Mohon informasi ketersediaan barang dan perkiraan waktu pengiriman.\n\nHormat kami,\n{{pengirim}}\n{{perusahaan}}',
        'body_brief': 'Halo {{nama}}, untuk penawaran {{nomor}} ({{barang}}): apakah barang tersedia dan kapan bisa dikirim? {{pengirim}}, {{perusahaan}}'}),
    ('template_supplier_renew', 'pi.supplier.quotation', {
        **_SUPPLIER, 'name': 'Pemasok: Minta Penawaran Baru', 'condition_facts': 'validity=expired', 'priority': 20,
        'body': 'Halo {{nama}}, penawaran {{nomor}} untuk {{barang}} sudah berakhir pada {{berlaku_sampai}}.\n\n'
                'Boleh kami minta penawaran terbarunya, beserta masa berlaku dan waktu kirimnya?\n\n{{pengirim}}, {{perusahaan}}',
        'body_formal': 'Yth. {{nama}},\n\nPenawaran {{nomor}} untuk {{barang}} telah berakhir pada {{berlaku_sampai}}. '
                       'Mohon kirimkan penawaran terbaru beserta masa berlaku dan waktu pengirimannya.\n\nHormat kami,\n{{pengirim}}\n{{perusahaan}}',
        'body_brief': 'Halo {{nama}}, penawaran {{nomor}} ({{barang}}) sudah berakhir. Mohon penawaran terbarunya. {{pengirim}}, {{perusahaan}}'}),
    ('template_inquiry_progress', 'pi.inquiry', {
        'name': 'Inquiry: Kabar Perkembangan', 'message_category': 'negotiation', 'recipient_role': 'customer', 'condition_facts': 'intent=followup', 'priority': 15, 'optional_fallbacks': 'nama=Bapak/Ibu', 'respect_business_hours': True,
        'body': 'Halo {{nama}}, permintaan Anda *{{dokumen}}* masih kami proses.\n\nKami kabari lagi begitu produknya siap ditawarkan. Bila ada batas waktu tertentu, beri tahu kami ya.\n\n{{pengirim}}, {{perusahaan}}',
        'body_brief': 'Halo {{nama}}, permintaan *{{dokumen}}* masih kami proses. Kami kabari lagi segera. {{pengirim}}, {{perusahaan}}'}),
]
_PARAM = re.compile(r'^[a-z0-9_]+$')


class WaTemplate(models.Model):
    _name = 'clickerp.wa.template'
    _description = 'Template WhatsApp'
    _inherit = ['mail.thread']
    _order = 'binding_id, priority desc, id'

    name = fields.Char('Nama Template', required=True, tracking=True)
    active = fields.Boolean(default=True)
    owner_user_id = fields.Many2one('res.users', 'Milik Sales', readonly=True, index=True, ondelete='cascade', copy=False,
                                    help='Template pribadi seorang sales, diubah dari Profil Sales. Kosong berarti template umum.')
    binding_id = fields.Many2one('clickerp.wa.model.binding', 'Jenis Dokumen', required=True, ondelete='cascade',
                                 default=lambda s: s.env['clickerp.wa.model.binding'].search([('res_model', '=', GENERIC)], limit=1))
    message_category = fields.Selection(CATEGORIES, 'Jenis Pesan', required=True, default='transactional', tracking=True,
                                        help='Menentukan aturan STOP. Promosi diblokir bila pelanggan berhenti berlangganan promosi.')
    recipient_role = fields.Selection(ROLES, 'Penerima', required=True, default='any')
    body = fields.Text('Isi Pesan', required=True, tracking=True, help='Pakai {{nama_variabel}} untuk data dokumen dan {{tautan}} untuk tautan aman.')
    body_formal = fields.Text('Isi Resmi', help='Kosong berarti memakai Isi Pesan.')
    body_brief = fields.Text('Isi Singkat', help='Kosong berarti memakai Isi Pesan.')
    condition_facts = fields.Char('Dipakai Bila', help='Pasangan keadaan dipisah koma, misalnya: stage=quotation,stock=ready. Kosong berarti selalu.')
    priority = fields.Integer('Prioritas', default=10, help='Bila beberapa template cocok, angka terbesar dipilih lebih dulu.')
    channel_policy = fields.Selection(POLICIES, 'Aturan Jalur', required=True, default='auto')
    official_name = fields.Char('Nama Template Resmi', help='Nama template yang sudah disetujui Meta. Diperlukan untuk jalur resmi di luar 24 jam.')
    official_language = fields.Char('Bahasa Template Resmi', default='id')
    official_params = fields.Char('Urutan Variabel Resmi', help='Nama variabel dipisah koma, sesuai urutan {{1}}, {{2}}, … di template resmi.')
    required_vars = fields.Char('Variabel Wajib', help='Pesan tidak dapat dikirim bila salah satu kosong. Pisahkan dengan koma.')
    optional_fallbacks = fields.Text('Pengganti Bila Kosong', help='Satu per baris, misalnya: nama=Bapak/Ibu')
    smart_link_scope = fields.Selection([('none', 'Tanpa Tautan'), ('portal', 'Halaman Dokumen Pelanggan')], 'Tautan Aman', required=True, default='none')
    attach_pdf_report = fields.Boolean('Lampirkan PDF')
    respect_business_hours = fields.Boolean('Hanya Jam Kerja', help='Di luar jam kerja nomor pengirim, pesan ditahan sampai jam buka berikutnya.')

    @api.constrains('body', 'body_formal', 'body_brief', 'official_params', 'required_vars', 'smart_link_scope', 'channel_policy', 'official_name')
    def _check_content(self):
        for rec in self:
            for body in filter(None, (rec.body, rec.body_formal, rec.body_brief)):
                if len(body) > text.MAX_BODY:
                    raise ValidationError(self.env._('Isi pesan terlalu panjang (maksimal %s huruf).', text.MAX_BODY))
                if re.sub(r'\{\{\s*[a-z0-9_]+\s*\}\}', '', body).count('{{'):
                    raise ValidationError(self.env._('Penulisan variabel keliru. Gunakan huruf kecil, misalnya {{nama}}.'))
                if text.LINK in text.variables_in(body) and rec.smart_link_scope == 'none':
                    raise ValidationError(self.env._('Isi memuat {{tautan}}. Pilih “Halaman Dokumen Pelanggan” di “Tautan Aman”, atau hapus {{tautan}}.'))
            if any(not _PARAM.match(n) for n in text.names(rec.official_params) + text.names(rec.required_vars)):
                raise ValidationError(self.env._('Nama variabel hanya memakai huruf kecil, angka, dan garis bawah, dipisah koma.'))
            if rec.channel_policy == 'official_only' and not rec.official_name:
                raise ValidationError(self.env._('Isi “Nama Template Resmi” untuk aturan “Hanya template resmi”.'))

    @api.model
    def _seed_conditional(self):
        """Template untuk dokumen dari modul yang mungkin tidak terpasang. Sekali dibuat, perubahan admin tidak ditimpa."""
        Data = self.env['ir.model.data'].sudo()
        for key, model, vals in CONDITIONAL_TEMPLATES:
            binding = self.env['clickerp.wa.model.binding'].search([('res_model', '=', model)], limit=1)
            if binding and not Data.search_count([('module', '=', 'clickerp_wa_hub'), ('name', '=', key)]):
                Data.create({'module': 'clickerp_wa_hub', 'name': key, 'model': self._name, 'res_id': self.create({**vals, 'binding_id': binding.id}).id, 'noupdate': True})

    def _body_for(self, tone):
        self.ensure_one()
        return {'formal': self.body_formal, 'brief': self.body_brief}.get(tone) or self.body

    def _channel_mode(self, inbox, window_open):
        """→ 'text' | 'official' | '' (tidak dapat dipakai pada nomor dan jendela ini)."""
        self.ensure_one()
        policy, official = self.channel_policy, inbox.channel_type == 'official_api'
        if not official:
            return '' if policy == 'official_only' else 'text'
        if policy == 'baileys_only':
            return ''
        if policy in ('official_only', 'official_preferred') and self.official_name:
            return 'official'
        if policy == 'official_only':
            return ''
        if window_open:
            return 'text'
        return 'official' if self.official_name and policy != 'session_freeform' else ''

    @api.model
    def _rank(self, binding, facts, inbox=None, preference=None, owner=None):
        """Urutan template yang pasti: [(template, skor, ragu)]. Template khusus dokumen selalu di atas template umum.

        Template pribadi hanya ikut bila pemiliknya `owner`, dan selalu paling atas."""
        out = []
        for tpl in self.sudo().search([('binding_id.res_model', 'in', [binding.res_model, GENERIC]),
                                       ('owner_user_id', 'in', [False, *(owner.ids if owner else [])])]):
            unknown = matched = 0
            for key, wanted in text.facts_of(tpl.condition_facts).items():
                actual = facts.get(key)
                if actual in (None, 'unknown'):
                    unknown += 1
                elif actual == wanted:
                    matched += 1
                else:
                    break
            else:
                if tpl.recipient_role not in ('any', facts.get('role')):
                    continue
                if inbox and (not inbox[f'allow_{tpl.message_category}'] or not tpl._channel_mode(inbox, bool(preference and preference._window_open()))):
                    continue
                if preference and preference._blocks(tpl.message_category):
                    continue
                specific = tpl.binding_id == binding and binding.res_model != GENERIC
                out.append((tpl, 5000 * bool(tpl.owner_user_id) + 1000 * specific + 100 * matched - 50 * unknown + tpl.priority, bool(unknown) or not specific))
        return sorted(out, key=lambda row: (-row[1], row[0].id))

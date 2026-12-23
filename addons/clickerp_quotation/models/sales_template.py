import re

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import is_html_empty

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_wa_hub.lib import text

# Asisten AI tidak boleh mengubah teks yang dikirim atas nama sales, sama seperti template WhatsApp.
WRITE_DENIED_MODELS.add('clickerp.sales.template')

SAMPLE = {
    'nama': 'PT Contoh Sejahtera', 'nomor': 'Q.1001', 'barang': 'Alat Ukur dan 1 barang lain', 'total': 'Rp 1.500.000', 'berlaku_sampai': '31 Januari 2027',
    'perusahaan': 'PT Perusahaan Anda', 'pengirim': 'Nama Pengirim', 'salesperson': 'Nama Sales', 'telepon_sales': '0812 3456 7890',
    'email_sales': 'sales@example.com', 'website_sales': 'https://example.com', text.LINK: 'https://example.com/penawaran',
}
FALLBACKS = {'nama': 'Bapak/Ibu', 'barang': 'barang yang Anda minta', 'berlaku_sampai': 'waktu dekat'}
SUBJECT = 'Penawaran {{nomor}} dari {{perusahaan}}'
EMAIL_BODY = ('<p>Yth. {{nama}},</p><p>Terima kasih atas minat Anda. Terlampir penawaran <b>{{nomor}}</b> untuk {{barang}} dengan total <b>{{total}}</b>, '
              'berlaku sampai {{berlaku_sampai}}.</p><p>Silakan balas email ini bila ada yang ingin ditanyakan.</p>'
              '<p>Hormat kami,<br/>{{salesperson}}<br/>{{telepon_sales}}<br/>{{website_sales}}</p>')
WA_BODY = ('Halo {{nama}}, berikut penawaran *{{nomor}}* untuk {{barang}}.\n\nTotal: *{{total}}*\nBerlaku sampai: {{berlaku_sampai}}\n\n'
           'Lihat rinciannya: {{tautan}}\n\nAda yang ingin ditanyakan?\n{{salesperson}}, {{perusahaan}}')
_VAR = re.compile(r'\{\{\s*([a-z0-9_]+)\s*\}\}')


class SalesTemplate(models.Model):
    """Teks email atau WhatsApp milik satu sales untuk mengirim penawaran. Penerima, PDF, dan aturan kirim tetap mengikuti alur umum."""
    _name = 'clickerp.sales.template'
    _description = 'Templat Pesan Sales'
    _order = 'channel, sequence, id'

    profile_id = fields.Many2one('clickerp.sales.profile', 'Profil Sales', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one(related='profile_id.user_id', store=True, index=True, string='Salesperson')
    channel = fields.Selection([('email', 'Email'), ('whatsapp', 'WhatsApp')], 'Saluran', required=True, default='email')
    sequence = fields.Integer('Urutan', default=10)
    name = fields.Char('Nama Templat', required=True, default=lambda s: s.env._('Penawaran'))
    subject = fields.Char('Judul Email', default=SUBJECT)
    body_html = fields.Html('Isi Email', default=EMAIL_BODY)
    body = fields.Text('Isi Pesan', default=WA_BODY)
    preview = fields.Html('Contoh Hasil', compute='_compute_preview', sanitize=False)
    wa_template_id = fields.Many2one('clickerp.wa.template', readonly=True, copy=False, ondelete='set null')

    @api.constrains('channel', 'subject', 'body_html', 'body')
    def _check_content(self):
        for rec in self:
            content = [rec.body] if rec.channel == 'whatsapp' else [rec.subject, rec.body_html]
            if rec.channel == 'whatsapp' and not (rec.body or '').strip() or rec.channel == 'email' and (not rec.subject or is_html_empty(rec.body_html)):
                raise ValidationError(self.env._('Isi templat “%s” masih kosong.', rec.name))
            for part in content:
                unknown = [n for n in text.variables_in(part) if n not in SAMPLE]
                if unknown or '{{' in _VAR.sub('', part):
                    raise ValidationError(self.env._('Variabel tidak dikenal di templat “%(name)s”: %(unknown)s. Yang tersedia: %(known)s.', name=rec.name,
                                                     unknown=', '.join(unknown) or '{{ }}', known=', '.join('{{%s}}' % n for n in SAMPLE)))

    # ------------------------------------------------------------------ simpan
    @api.model
    def _guard_profile(self, vals):
        """Hak akses menilai pemilik lama. Pemindahan templat ke profil orang lain dicegah di sini."""
        if vals.get('profile_id') and not self.env.su and not self.env.user.has_group('sales_team.group_sale_manager') and (
                self.env['clickerp.sales.profile'].sudo().browse(vals['profile_id']).user_id != self.env.user):
            raise AccessError(self.env._('Anda hanya dapat mengubah templat milik sendiri. Minta Manajer Penjualan bila perlu.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._guard_profile(vals)
            vals.pop('wa_template_id', None)
        records = super().create(vals_list)
        records._sync_whatsapp()
        return records

    def write(self, vals):
        self._guard_profile(vals)
        if not self.env.su:
            vals = {k: v for k, v in vals.items() if k != 'wa_template_id'}
        result = super().write(vals)
        if vals.keys() & {'profile_id', 'channel', 'sequence', 'name', 'body'}:
            self._sync_whatsapp()
        return result

    def unlink(self):
        whatsapp = self.sudo().wa_template_id
        result = super().unlink()
        whatsapp.unlink()
        return result

    def _sync_whatsapp(self):
        """Salin ke template WhatsApp milik sales, supaya nomor, STOP, tautan aman, dan antrean tetap lewat jalur yang sama."""
        binding = self.env.ref('clickerp_wa_hub.binding_sale', raise_if_not_found=False)
        for rec in self.sudo():
            if rec.channel != 'whatsapp' or not binding:
                rec.wa_template_id.unlink()
                continue
            vals = {
                'name': rec.name, 'owner_user_id': rec.user_id.id, 'body': rec.body, 'binding_id': binding.id, 'message_category': 'negotiation',
                'recipient_role': 'customer', 'condition_facts': 'stage=quotation', 'priority': 400 - min(max(rec.sequence, 0), 400), 'required_vars': 'nomor,total',
                'optional_fallbacks': '\n'.join(f'{k}={v}' for k, v in FALLBACKS.items()), 'attach_pdf_report': True,
                'smart_link_scope': 'portal' if text.LINK in text.variables_in(rec.body) else 'none',
            }
            if rec.wa_template_id:
                rec.wa_template_id.write(vals)
            else:
                rec.wa_template_id = self.env['clickerp.wa.template'].sudo().create(vals)

    # ------------------------------------------------------------------ isi
    def _render_email(self, values):
        """→ (judul, isi). Nilai selalu di-escape; variabel tanpa nilai diganti kata umum atau dihilangkan."""
        self.ensure_one()

        def value(name):
            return str(values.get(name) or FALLBACKS.get(name) or '').replace('\xa0', ' ')

        def html(match):
            shown = escape(value(match.group(1)))
            return Markup('<a href="%s">%s</a>') % (shown, shown) if match.group(1) in (text.LINK, 'website_sales') and shown.startswith('http') else shown

        subject = ' '.join(_VAR.sub(lambda m: value(m.group(1)), self.subject or '').split())
        return subject, Markup(_VAR.sub(lambda m: str(html(m)), str(self.body_html or '')))

    @api.depends('channel', 'subject', 'body_html', 'body')
    def _compute_preview(self):
        for rec in self:
            if rec.channel == 'email':
                subject, body = rec._render_email(SAMPLE)
                rec.preview = Markup('<p><b>%s</b></p>%s') % (subject, body)
            else:
                filled = _VAR.sub(lambda m: SAMPLE.get(m.group(1), m.group(0)), rec.body or '')
                rec.preview = Markup('<div style="white-space: pre-wrap">%s</div>') % filled

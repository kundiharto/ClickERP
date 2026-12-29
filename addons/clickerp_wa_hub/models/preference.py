from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164

SOURCES = [('customer_reply', 'Balasan Pelanggan'), ('omnicrm', 'OmniCRM'), ('staff', 'Dicatat Staf')]


class WaContactPreference(models.Model):
    _name = 'clickerp.wa.contact.preference'
    _description = 'Preferensi WhatsApp per Nomor'
    _inherit = ['mail.thread']
    _rec_name = 'phone_e164'
    _order = 'write_date desc'

    phone_e164 = fields.Char('Nomor WhatsApp', required=True, index=True, copy=False)
    marketing_opt_out = fields.Boolean('Berhenti Promosi', tracking=True, help='Memblokir promosi. Negosiasi dan pesan transaksi tetap boleh.')
    transactional_opt_out = fields.Boolean('Jangan Hubungi Sama Sekali', tracking=True, help='Memblokir semua pesan dari ClickERP ke nomor ini.')
    opt_out_source = fields.Selection(SOURCES, 'Sumber', tracking=True, default='staff')
    opt_out_at = fields.Datetime('Berubah Pada', readonly=True)
    opt_out_user_id = fields.Many2one('res.users', 'Diubah Oleh', readonly=True, ondelete='set null', help='Orang yang mencatat atau mencabut larangannya. Kosong bila datang dari pelanggan lewat OmniCRM.')
    last_inbound_at = fields.Datetime('Pesan Terakhir Pelanggan', readonly=True)
    window_expires_at = fields.Datetime('Jendela 24 Jam Berakhir', readonly=True)
    human_handover_active = fields.Boolean('Ditangani Staf di OmniCRM', readonly=True)
    omni_contact_id = fields.Char('ID Kontak OmniCRM', readonly=True, copy=False)

    _phone_unique = models.Constraint('unique(phone_e164)', 'Nomor ini sudah tercatat. Ubah catatan yang ada.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['phone_e164'] = self._clean(vals.get('phone_e164'))
        return super().create(vals_list)

    def write(self, vals):
        if 'phone_e164' in vals:
            vals = dict(vals, phone_e164=self._clean(vals['phone_e164']))
        if {'marketing_opt_out', 'transactional_opt_out'} & set(vals):
            if 'opt_out_at' not in vals:
                vals = dict(vals, opt_out_at=fields.Datetime.now(), opt_out_source=vals.get('opt_out_source') or 'staff')
            vals = dict(vals, opt_out_user_id=self.env.uid if vals.get('opt_out_source') == 'staff' else False)
        return super().write(vals)

    @api.model
    def _clean(self, raw):
        phone = normalize_phone_e164(raw)
        if not phone:
            raise ValidationError(self.env._('Nomor telepon tidak valid. Contoh yang benar: 0812 3456 7890 atau +6281234567890.'))
        return phone

    @api.model
    def _get(self, phone, create=False):
        rec = self.sudo().search([('phone_e164', '=', phone)], limit=1) if phone else self.sudo().browse()
        return rec or (self.sudo().create({'phone_e164': phone}) if create and phone else rec)

    def _blocks_any(self, category, numbers):
        """Larangan terketat dari nomor yang dipakai dan semua nomor lain milik kontak yang sama: STOP berasal dari orangnya, bukan dari kartunya."""
        found = {self._blocks(category), *(rec._blocks(category) for rec in self.sudo().search([('phone_e164', 'in', [n for n in numbers if n])]))} - {False, None, ''}
        return 'hard_dnc' if 'hard_dnc' in found else next(iter(found), '')

    def _blocks(self, category):
        """→ '' | 'hard_dnc' | 'marketing_opt_out' (K5). Negosiasi aktif tidak terblokir oleh penolakan promosi."""
        if self.transactional_opt_out:
            return 'hard_dnc'
        return 'marketing_opt_out' if category == 'marketing' and self.marketing_opt_out else ''

    def _window_open(self):
        return bool(self.window_expires_at and self.window_expires_at > fields.Datetime.now())

    def _note_inbound(self, moment):
        if not self.last_inbound_at or moment > self.last_inbound_at:
            self.write({'last_inbound_at': moment, 'window_expires_at': moment + timedelta(hours=24)})

    def _apply_opt_out(self, values, moment, source='omnicrm'):
        """Terapkan perubahan dari OmniCRM. Kabar yang lebih lama diabaikan, dan larangan yang dicatat staf tidak bisa dicabut dari luar."""
        self.ensure_one()
        if self.opt_out_at and moment < self.opt_out_at:
            return
        vals = {}
        for name in ('marketing_opt_out', 'transactional_opt_out'):
            if name in values and values[name] is not None:
                new = bool(values[name])
                if new or self.opt_out_source != 'staff' or not self[name]:
                    vals[name] = new
        if any(self[k] != v for k, v in vals.items()):
            self.write({**vals, 'opt_out_at': moment, 'opt_out_source': source})

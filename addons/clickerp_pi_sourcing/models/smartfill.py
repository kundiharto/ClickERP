"""Zero-Friction untuk Kutipan Pemasok: Duplikat & Ubah, Terapkan Preset per pemasok, bawa syarat dari kutipan terakhir pemasok.
Tidak mengubah aturan bisnis: "Berlaku Sampai" tetap wajib saat draf (DK masa berlaku), verifikasi tetap menuntut baris, harga, produk."""
import json
from datetime import timedelta

from odoo import api, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_smartfill.models.parsers import hasil


class SupplierQuotationSmartFill(models.Model):
    _name = 'pi.supplier.quotation'
    _inherit = ['pi.supplier.quotation', 'clickerp.smartfill.mixin']

    _zf_ui_tier = {'partner_id': 'primary', 'valid_until_date': 'primary', 'supplier_reference': 'secondary', 'currency_id': 'secondary',
                   'incoterm_id': 'secondary', 'payment_term_id': 'secondary', 'valid_from_date': 'secondary', 'owner_id': 'advanced',
                   'received_at': 'advanced'}
    _zf_derived = {'valid_from_date': 'hari ini', 'received_at': 'sekarang', 'owner_id': 'pengguna saat ini', 'currency_id': 'kutipan terakhir pemasok',
                   'incoterm_id': 'kutipan terakhir pemasok', 'payment_term_id': 'kutipan terakhir pemasok'}
    _zf_preset_fields = ['currency_id', 'incoterm_id', 'payment_term_id']
    _zf_draft_required = ['partner_id', 'valid_until_date']

    def _zf_preset_scope(self):
        self.ensure_one()
        return {'partner_id': self.partner_id.id}

    @api.onchange('partner_id')
    def _onchange_partner_carry_over(self):
        """Bawa syarat dari kutipan terakhir pemasok yang sama (histori): hanya mengisi yang masih kosong, ditandai keyakinan sedang."""
        for rec in self:
            if not rec.partner_id:
                continue
            last = self.search([('partner_id', '=', rec.partner_id.id), ('company_id', '=', rec.company_id.id or self.env.company.id),
                                ('id', '!=', rec._origin.id)], order='received_at desc, id desc', limit=1)
            if not last:
                continue
            meta = rec._zf_meta() if rec._origin.id else {}
            for name in ('incoterm_id', 'payment_term_id'):
                if not rec[name] and last[name]:
                    rec[name] = last[name]
                    meta[name] = {'source': 'rule', 'confidence': 'medium'}
            if last.currency_id and rec.currency_id == self.env.company.currency_id and last.currency_id != rec.currency_id:
                rec.currency_id = last.currency_id
                meta['currency_id'] = {'source': 'rule', 'confidence': 'medium'}
            if meta:
                rec.zf_meta = json.dumps(meta)

    def action_duplicate_modify(self):
        """Duplikat & Ubah: kutipan BARU dari pemasok yang sama, baris dan syarat disalin, masa berlaku digeser ke hari ini
        (durasi sama). Bukan revisi: nomor kutipan pemasok dikosongkan dan tidak menggantikan kutipan lama."""
        self._require_purchasing()
        self.ensure_one()
        today = self.env.cr.now().date()
        span = (self.valid_until_date - self.valid_from_date) if self.valid_until_date and self.valid_from_date else timedelta(days=30)
        new = self.copy({'supplier_reference': False, 'revision_no': 1, 'received_at': self.env.cr.now(), 'state': 'received',
                         'valid_from_date': today, 'valid_until_date': today + span})
        new.with_context(zf_auto=True).zf_meta = json.dumps({
            'valid_from_date': {'source': 'rule', 'confidence': 'medium'}, 'valid_until_date': {'source': 'rule', 'confidence': 'low'}})
        new.message_post(body=self.env._('Disalin dari %s. Periksa masa berlaku dan SESUAIKAN HARGA di tiap baris sebelum verifikasi — '
                                         'harga di sini masih harga kutipan lama.', self.display_name))
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

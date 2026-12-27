from odoo import api, fields, models
from odoo.exceptions import UserError


class SignMixin(models.AbstractModel):
    """Tambahkan permintaan tanda tangan ke model mana pun: `_inherit = ['clickerp.sign.mixin']`.

    - `action_request_signature()` membuka wizard Minta Tanda Tangan dengan rekaman ini sebagai konteks (boleh banyak rekaman);
    - hasil (dokumen + sertifikat) otomatis dilampirkan di chatter rekaman;
    - hook `_clickerp_on_signed(request)` dipanggil saat semua pihak selesai (timpa untuk aksi lanjutan);
    - `_clickerp_sign_partner()` menentukan kontak penandatangan pertama (bawaan: `partner_id`);
    - `_clickerp_sign_folder()` menentukan folder hasil untuk dokumen yang harus tertutup, misalnya kontrak kerja (bawaan: tidak ada)."""
    _name = 'clickerp.sign.mixin'
    _description = 'Mixin Tanda Tangan'
    _clickerp_sign_follow = True   # False bila datanya terbaca hampir semua orang: hasilnya hanya untuk pengirim dan administrator Sign

    sign_request_count = fields.Integer(compute='_compute_sign_request_count', string='Permintaan Tanda Tangan')

    def _compute_sign_request_count(self):
        data = self.env['clickerp.sign.request'].sudo()._read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)], ['res_id'], ['__count'])
        counts = dict(data)
        for rec in self:
            rec.sign_request_count = counts.get(rec.id, 0)

    def _clickerp_sign_partner(self):
        self.ensure_one()
        return self.partner_id if 'partner_id' in self._fields else self.env['res.partner']

    @api.model
    def _clickerp_sign_folder(self):
        """Folder tertutup untuk hasil tanda tangan model ini. Kosong: folder pilihan pengirim, atau Kotak Masuk."""
        return self.env['clickerp.documents.folder']

    def _clickerp_on_signed(self, request):
        """Hook: dipanggil setelah semua penandatangan selesai. Bawaan: tidak melakukan apa-apa."""
        return None

    def action_request_signature(self):
        """Satu rekaman atau banyak sekaligus dari daftar: tiap rekaman mendapat permintaannya sendiri."""
        if not self:
            return False
        if not self.env.user.has_group('clickerp_sign.group_sign_user'):
            raise UserError(self.env._('Anda memerlukan hak Sign (Pengguna) untuk meminta tanda tangan.'))
        wiz = self.env['clickerp.sign.send.wizard'].with_context(
            default_res_model=self._name, default_res_id=self.id if len(self) == 1 else False).create({'res_ids': self.ids} if len(self) > 1 else {})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Tanda Tangan'), 'res_model': wiz._name, 'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}

    def action_open_sign_requests(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tanda Tangan'), 'res_model': 'clickerp.sign.request',
                'view_mode': 'list,form', 'domain': [('res_model', '=', self._name), ('res_id', '=', self.id)]}

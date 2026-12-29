"""Aturan perlindungan pelanggan, di halaman Kendali Penjualan."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

APPROVER = 'clickerp_customer_protection.group_owner_approver'
RULES = {'protect_mode', 'protect_quote_days', 'protect_quote_limit', 'protect_buy_months', 'protect_buy_on', 'protect_open_order'}


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    protect_mode = fields.Selection([('off', 'Mati'), ('note', 'Catat saja'), ('warn', 'Peringatkan'), ('hold', 'Tahan sampai disetujui')],
                                    'Penawaran Sales Lain', default='warn', required=True, tracking=True,
                                    help='Yang terjadi bila sales menawari pelanggan terlindungi yang bukan pegangannya.')
    protect_quote_days = fields.Integer('Setelah Penawaran Terkirim (hari)', default=14, required=True, tracking=True,
                                        help='Dihitung dari pengiriman pertama. Merevisi penawaran tidak mengulang hitungannya. 0 berarti penawaran tidak melindungi.')
    protect_quote_limit = fields.Integer('Paling Lama Berturut-turut (hari)', default=42, required=True, tracking=True,
                                         help='Penawaran baru yang disusulkan terus-menerus tidak melindungi lebih lama dari ini, kecuali pelanggannya membeli.')
    protect_buy_months = fields.Integer('Setelah Pembelian Terakhir (bulan)', default=12, required=True, tracking=True, help='0 berarti pembelian tidak melindungi.')
    protect_buy_on = fields.Selection([('order', 'Pesanan dikonfirmasi'), ('invoice', 'Faktur terbit'), ('paid', 'Faktur lunas')], 'Dianggap Membeli Saat',
                                      default='invoice', required=True, tracking=True, help='Faktur uang muka dan faktur yang seluruhnya dikembalikan tidak dihitung. Untuk “Faktur lunas”, perlindungannya mulai terbaca keesokan harinya.')
    protect_open_order = fields.Boolean('Pesanan yang Belum Ditagih Ikut Melindungi', default=True, tracking=True)
    owner_change = fields.Selection([('approval', 'Perlu disetujui'), ('free', 'Bebas, cukup tercatat')], 'Mengganti PJ Pelanggan', default='approval', required=True, tracking=True)
    owner_by_leader = fields.Boolean('Ketua Tim Memutuskan Lebih Dulu', default=True, tracking=True,
                                     help='Diputuskan ketua tim PJ lama bila ia termasuk penyetuju dan tidak ikut berkepentingan. Selain itu diputuskan penyetuju mana pun.')
    owner_approver_ids = fields.Many2many('res.users', string='Penyetuju Pergantian PJ', compute='_compute_owner_approver_ids', inverse='_inverse_owner_approver_ids',
                                          domain="[('share', '=', False)]", help='Manajer Penjualan otomatis termasuk. PJ lama, calon PJ, dan pengaju tidak dapat memutuskan.')
    delegate_days = fields.Integer('Pendampingan Paling Lama (hari)', default=90, required=True, tracking=True, help='0 berarti tanpa batas.')
    leaver_customers = fields.Selection([('move', 'Langsung pindah ke penerusnya'), ('review', 'Pindah sementara, lalu ditinjau'), ('wait', 'Menunggu keputusan')],
                                        'Saat PJ-nya Keluar Kerja', default='review', required=True, tracking=True,
                                        help='Pindah sementara: penerusnya langsung melayani, dan pelanggannya tampil di “Perlu Ditinjau” sampai PJ tetapnya dipilih.')

    _protect_range = models.Constraint('CHECK(protect_quote_days >= 0 AND protect_quote_limit >= 0 AND protect_buy_months >= 0 AND delegate_days >= 0)', 'Lama perlindungan tidak boleh negatif.')

    def _compute_owner_approver_ids(self):
        users = self.env.ref(APPROVER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share)
        for rec in self:
            rec.owner_approver_ids = users.filtered(lambda u: rec.company_id in u.company_ids)

    def _inverse_owner_approver_ids(self):
        if not self.env.su and not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Hanya Administrator yang dapat menunjuk penyetuju.'))
        group = self.env.ref(APPROVER).sudo()
        for rec in self:
            chosen, now = rec.owner_approver_ids, group.all_user_ids.filtered(lambda u: u.active and not u.share and rec.company_id in u.company_ids)
            if chosen.filtered(lambda u: u.share or rec.company_id not in u.company_ids):
                raise ValidationError(self.env._('Penyetuju harus punya akses ke perusahaan ini.'))
            gone = now - chosen
            if gone - group.user_ids:
                raise ValidationError(self.env._('%s termasuk penyetuju karena perannya. Ubah perannya bila tidak boleh memutuskan.', ', '.join((gone - group.user_ids).mapped('name'))))
            group.write({'user_ids': [(3, u.id) for u in gone] + [(4, u.id) for u in chosen - now]})
            rec.sudo().message_post(body=self.env._('Penyetuju pergantian PJ: %s', ', '.join(chosen.mapped('name')) or '-'))
        self.invalidate_recordset(['owner_approver_ids'])

    def write(self, vals):
        res = super().write(vals)
        if RULES & set(vals):
            for rec in self:
                self.env['clickerp.customer.protection']._sync_all(rec.company_id)
        return res

    @api.model
    def _protection(self, company):
        """Aturan perusahaan ini. Yang belum pernah membuka Kendali Penjualan memakai nilai bawaannya."""
        return self._for(company) or self.new({'company_id': company.id})

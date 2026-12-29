from odoo import api, fields, models
from odoo.exceptions import AccessError

ROLES = [('owner', 'Pemilik proyek'), ('end_user', 'Pengguna akhir'), ('institution', 'Instansi pemerintah'), ('winner', 'Pemenang'), ('contractor', 'Kontraktor utama'), ('subcontractor', 'Subkontraktor'),
         ('consultant', 'Konsultan'), ('planner', 'Perencana'), ('participant', 'Peserta pengadaan'), ('distributor', 'Distributor'), ('reseller', 'Penjual kembali'), ('supplier', 'Pemasok'), ('other', 'Lainnya')]


class MarketParty(models.Model):
    """Satu proyek punya banyak pihak, dan satu perusahaan bisa ikut banyak proyek."""
    _name = 'clickerp.market.party'
    _description = 'Pihak Terkait'
    _order = 'role, id'

    project_id = fields.Many2one('clickerp.market.project', required=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Perusahaan atau Orang', required=True, index=True, ondelete='restrict')
    role = fields.Selection(ROLES, 'Peran', required=True)
    proven = fields.Boolean('Sudah Pasti', help='Kosong berarti masih dugaan.')
    source = fields.Char('Tahu dari Mana')
    cleared = fields.Boolean('Disetujui Manajer', readonly=True, copy=False, help='Penjual proyek ini boleh menawarinya walau pelanggan itu dipegang sales lain. Terisi saat proyeknya diverifikasi, atau oleh Manajer Penjualan.')

    def _manager(self):
        return self.env.su or self.env.user.has_group('sales_team.group_sale_manager')

    @api.model_create_multi
    def create(self, vals_list):
        if not self._manager():
            vals_list = [{**vals, 'cleared': False} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if not self._manager():
            if 'cleared' in vals:
                raise AccessError(self.env._('Ditandai oleh Manajer Penjualan.'))
            if {'partner_id', 'project_id'} & set(vals):
                self.sudo().filtered('cleared').cleared = False
        return super().write(vals)

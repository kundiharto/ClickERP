from odoo import fields, models

SOURCES = [('credit', 'Uang yang belum dipakai'), ('invoice', 'Faktur yang sudah dibayar'), ('deposit', 'Deposit atau titipan'), ('none', 'Transfer yang belum dikenal')]


class RefundType(models.Model):
    """Jenis pengajuan. Perusahaan bisa menambah atau mengubahnya tanpa kode."""
    _name = 'clickerp.refund.type'
    _description = 'Jenis Pengembalian'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True)
    source = fields.Selection(SOURCES, 'Dari Mana Uangnya', required=True, default='none', help='Menentukan di uang mana jenis ini ditawarkan kepada pelanggan.')
    hint = fields.Char('Petunjuk untuk Pelanggan')
    need_proof = fields.Boolean('Wajib Bukti Transfer')
    ask_account = fields.Boolean('Tanyakan Rekening yang Dituju')
    high_risk = fields.Boolean('Selalu Minta Identitas', help='Pelanggan mengunggah identitas dan bukti rekening, dan petugas memeriksanya, berapa pun nominalnya.')
    sequence = fields.Integer('Urutan', default=50)
    active = fields.Boolean('Aktif', default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = berlaku untuk semua perusahaan.')

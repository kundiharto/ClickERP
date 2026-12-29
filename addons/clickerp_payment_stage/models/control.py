"""Aturan termin bertahap, di layar Kendali Penjualan yang sama."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

FIELDS = {'stage_ready_rule', 'stage_hold_delivery', 'stage_customer', 'lead_from', 'lead_remind_days'}


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    stage_ready_rule = fields.Selection([
        ('available', 'Sudah disisihkan di lokasi siap jual'), ('checked', 'Sudah disisihkan dan lolos pemeriksaan mutu'), ('packed', 'Sudah selesai dikemas')],
        'Barang Dianggap Siap', required=True, default='available', tracking=True,
        help='Menentukan kapan tahap “Barang siap” ditagih. Lokasi siap jual diatur di Inventaris ▸ Konfigurasi ▸ Lokasi.')
    stage_hold_delivery = fields.Boolean('Tahan Pengiriman Sampai Pelunasan Diterima', tracking=True,
                                         help='Untuk tahap “Barang siap”. Mati: Gudang hanya diberi peringatan. Tahap “Sebelum dikirim” selalu ditahan. '
                                              'Pengecualian dibuka lewat “Kirim Tanpa Menunggu Bayar” dengan alasan yang tercatat.')
    stage_customer = fields.Selection([('off', 'Tidak dikabari'), ('draft', 'Ditulis dulu, petugas yang mengirim'), ('auto', 'Terkirim sendiri lewat email')],
                                      'Kabari Pelanggan Saat Barang Siap', required=True, default='draft', tracking=True,
                                      help='Pelanggan tanpa alamat email selalu lewat petugas. WhatsApp dikirim dari tombolnya di pesanan.')
    lead_from = fields.Selection([('confirm', 'Pesanan dikonfirmasi'), ('dp', 'Uang muka diterima')], 'Hari Indent Dihitung Sejak', required=True, default='confirm', tracking=True,
                                 help='“Uang muka diterima”: jadwal kirim bergeser sendiri begitu uang mukanya masuk. Pesanan tanpa uang muka tetap dihitung sejak dikonfirmasi.')
    lead_remind_days = fields.Integer('Ingatkan Pembelian Sebelum Janji Kirim (hari)', default=3, tracking=True,
                                      help='Pembeli mendapat tugas bila barangnya belum siap menjelang tanggal yang dijanjikan ke pelanggan. 0 berarti tanpa pengingat.')

    _lead_remind_positive = models.Constraint('CHECK(lead_remind_days >= 0)', 'Jumlah hari pengingat tidak boleh negatif.')

    def write(self, vals):
        if FIELDS & set(vals) and not (self.env.su or any(rec.can_edit_standard for rec in self)):
            raise AccessError(self.env._('Pengaturan ini hanya dapat diubah oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)

    @api.model
    def _term_upfront(self, term):
        return term.sudo()._stage_upfront() if term.sudo().is_staged else super()._term_upfront(term)

    @api.model
    def _term_asked(self, term):
        return term.sudo()._stage_upfront() if term.sudo().is_staged else super()._term_asked(term)

    @api.model
    def _term_guard(self, term, down_payment):
        term = term.sudo()
        if not term.is_staged:
            return super()._term_guard(term, down_payment)
        before = min(sum(share for event, share, days in term._stage_plan(down_payment) if event in ('order', 'ready', 'ship') and not days), 1.0)
        return before, before if term._stage_strict() else 0.0

    @api.model
    def _credit_upfront(self, order):
        """Tahap yang wajib lunas sebelum barang berangkat tidak menambah piutang."""
        upfront, term = super()._credit_upfront(order), order.payment_term_id.sudo()
        if not term.is_staged:
            return upfront
        hold = self._for(order.company_id or self.env.company).stage_hold_delivery
        before = sum(share for event, share, days in term._stage_plan(order.prepayment_percent) if event in ('order', 'ship') and not days or event == 'ready' and not days and hold)
        return min(max(upfront, before), 1.0)

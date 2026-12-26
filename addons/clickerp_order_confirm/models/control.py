"""Aturan Konfirmasi Order, di layar Kendali Penjualan yang sama. Semuanya pengaturan perusahaan; bawaannya belum mewajibkan apa pun."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

CHANNELS = [('whatsapp', 'WhatsApp'), ('email', 'Email'), ('both', 'WhatsApp dan Email')]
FINANCE = 'account.group_account_invoice'
PEOPLE = {'confirm_handler_ids', 'confirm_bypass_ids'}


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    currency_id = fields.Many2one(related='company_id.currency_id')
    confirm_mode = fields.Selection([('off', 'Tidak wajib'), ('all', 'Wajib untuk semua pesanan'), ('above', 'Wajib di atas nilai tertentu')], 'Konfirmasi Order',
                                    required=True, default='off', tracking=True,
                                    help='Bila wajib, pesanan baru dapat dikonfirmasi setelah pelanggan menyatakan datanya benar.')
    confirm_min_amount = fields.Monetary('Wajib di Atas', tracking=True, help='Pesanan sampai dengan nilai ini boleh langsung dikonfirmasi. Mata uang asing dihitung ke mata uang perusahaan.')
    confirm_skip_with_po = fields.Boolean('Cukup dengan PO Pelanggan', tracking=True,
                                          help='Pesanan yang “Referensi Pelanggan”-nya sudah terisi nomor PO tidak perlu dikonfirmasi lagi.')
    confirm_channel = fields.Selection(CHANNELS, 'Kirim Lewat', required=True, default='whatsapp', tracking=True, help='Pilihan awal saat mengirim. Petugas dapat menggantinya setiap kali.')
    confirm_portal = fields.Selection([('checked', 'Setelah diperiksa petugas'), ('always', 'Kapan saja')], 'Pelanggan Menyetujui di Portal', required=True, default='checked', tracking=True,
                                      help='“Setelah diperiksa petugas”: tombol tanda tangan dan bayar di portal baru muncul sesudah Konfirmasi Order dikirim.')
    confirm_auto = fields.Boolean('Langsung Konfirmasi Pesanan', tracking=True,
                                  help='Begitu petugas mencatat pelanggan setuju, pesanan langsung dikonfirmasi tanpa klik “Konfirmasi” lagi.')
    confirm_remind_days = fields.Integer('Ingatkan Setelah (hari)', default=1, tracking=True, help='Pengingat untuk petugas bila pelanggan belum menjawab. 0 berarti tanpa pengingat.')
    confirm_handler_ids = fields.Many2many('res.users', 'clickerp_sale_control_confirm_handler_rel', 'control_id', 'user_id', 'Petugas',
                                           domain="[('share', '=', False)]", help='Yang memeriksa pesanan dan mengirim konfirmasinya. Kosong berarti semua staf Keuangan.')
    confirm_bypass_ids = fields.Many2many('res.users', 'clickerp_sale_control_confirm_bypass_rel', 'control_id', 'user_id', 'Boleh Melewati',
                                          domain="[('share', '=', False)]", help='Boleh mengonfirmasi pesanan tanpa jawaban pelanggan, dengan alasan yang tercatat. Kosong berarti tidak ada.')

    _confirm_remind_positive = models.Constraint('CHECK(confirm_remind_days >= 0)', 'Jumlah hari pengingat tidak boleh negatif.')

    def write(self, vals):
        if PEOPLE & set(vals) and not (self.env.su or self.env.user.has_group('base.group_system')):
            raise AccessError(self.env._('Hanya Administrator yang dapat menunjuk petugas dan orang yang boleh melewati Konfirmasi Order.'))
        return super().write(vals)

    @api.model
    def _confirm_handlers(self, company):
        """Pengguna yang memeriksa dan mengirim konfirmasi di perusahaan ini."""
        chosen = self._for(company).confirm_handler_ids.filtered('active')
        users = chosen or self.env.ref(FINANCE).sudo().all_user_ids
        return users.filtered(lambda u: u.active and not u.share and company in u.company_ids)

    @api.model
    def _confirm_is_handler(self, user, company):
        """Dipilih satu per satu bila daftarnya terisi; bila kosong, siapa pun di Keuangan."""
        chosen = self._for(company).confirm_handler_ids.filtered('active')
        return user in chosen if chosen else user.has_group(FINANCE)

    def action_confirm_template(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Isi Pesan Konfirmasi Order'), 'res_model': 'clickerp.wa.template',
                'res_id': self.env.ref('clickerp_order_confirm.template_order_confirm').id, 'view_mode': 'form', 'target': 'current'}

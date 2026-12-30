from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import config

from ..models.crypt import box

MANAGER = 'account.group_account_manager'
NAMES = ('money_case_days', 'money_deadline_days', 'money_duplicate_days', 'money_user_id', 'money_unidentified_account_id', 'money_deposit_account_id', 'money_anchor_email',
         'money_portal_state', 'money_refund_limit', 'money_contact_hours', 'money_otp_minutes', 'money_otp_tries', 'money_otp_hour', 'money_otp_day', 'money_evidence_days',
         'money_checker_may_approve', 'money_approval_days', 'money_refund_policy', 'money_origin_only', 'money_match_days', 'money_refund_days')


class MoneySetup(models.TransientModel):
    """Pengaturan dan kesiapan di satu layar. Manajer Keuangan tidak berhak mengubah data perusahaan, jadi yang disimpan hanya kolom di atas."""
    _name = 'clickerp.money.setup'
    _description = 'Pengaturan Uang Masuk & Pengembalian'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda self: self.env.company)
    money_case_days = fields.Integer('Buka kasus setelah (hari)', help='Uang masuk yang belum cocok selama ini menjadi kasus. Beri waktu untuk pencocokan biasa.')
    money_deadline_days = fields.Integer('Tenggat kasus (hari)', help='Lewat dari ini tanpa pemilik, kasusnya menjadi Belum Terpecahkan.')
    money_duplicate_days = fields.Integer('Rentang bayar ganda (hari)', help='Dua uang masuk yang sama dalam rentang ini ditandai mungkin bayar ganda.')
    money_user_id = fields.Many2one('res.users', 'Penanggung jawab bawaan', domain="[('share', '=', False), ('company_ids', 'in', company_id)]", help='Kosong = kasus baru belum ada penanggung jawabnya.')
    money_unidentified_account_id = fields.Many2one('account.account', 'Akun dana belum teridentifikasi', domain="[('account_type', '=', 'liability_current'), ('reconcile', '=', True)]",
                                                    help='Dipakai tombol “Pindahkan untuk Tutup Buku”, supaya uangnya tidak tampil sebagai aset negatif di neraca. Boleh kosong.')
    money_deposit_account_id = fields.Many2one('account.account', 'Akun titipan yang harus dikembalikan', domain="[('account_type', '=', 'liability_payable')]",
                                               help='Untuk salah transfer yang tidak terkait penjualan. Berjenis Utang, supaya bisa dibayarkan kembali.')
    money_anchor_email = fields.Char('Kirim hash harian ke', help='Alamat di luar sistem ini. Kalau suatu saat jejaknya diubah dari database, perbedaannya ketahuan. Kosong = tidak dikirim.')
    currency_id = fields.Many2one(related='company_id.currency_id')
    money_portal_state = fields.Selection([('closed', 'Tertutup'), ('trial', 'Uji coba'), ('open', 'Dibuka')], 'Portal pengembalian',
                                           help='Keduanya hanya untuk pelanggan yang diundang di Kontak Portal. Uji coba menampilkan keterangan percobaan di halamannya.')
    money_refund_limit = fields.Monetary('Tanpa bukti rekening sampai', help='Di atas nominal ini, pelanggan mengunggah bukti pemilik rekening walaupun uangnya kembali ke rekening asal.')
    money_evidence_days = fields.Integer('Simpan berkas selama (hari)', help='Dihitung sejak pengajuan ditutup. Sesudahnya isi KTP dan bukti rekening dihapus; catatan pemeriksaannya tetap.')
    money_contact_hours = fields.Integer('Masa tunggu alamat baru (jam)', help='Pelanggan yang mengganti email menunggu selama ini sebelum alamat barunya bisa dibenarkan.')
    money_otp_minutes = fields.Integer('Kode berlaku (menit)')
    money_otp_tries = fields.Integer('Batas salah kode', help='Lewat dari ini, kodenya terkunci 60 menit.')
    money_otp_hour = fields.Integer('Kiriman kode per jam')
    money_otp_day = fields.Integer('Kiriman kode per hari')
    money_checker_may_approve = fields.Boolean('Pemeriksa rekening boleh menyetujui', help='Nyalakan bila orangnya terbatas. Yang mengajukan tetap tidak bisa menyetujui, siapa pun orangnya.')
    money_approval_days = fields.Integer('Ingatkan penyetuju setelah (hari)', help='Lewat dua kali lipatnya, permintaannya diteruskan ke atasan penyetuju. 0 = tidak diingatkan.')
    money_refund_policy = fields.Selection([('off', 'Dibiarkan'), ('warn', 'Dicatat'), ('required', 'Ditolak')], 'Pengembalian di luar pengajuan',
                                           help='Pembayaran keluar ke pelanggan yang tidak berasal dari pengajuan. Uang yang sudah keluar menurut mutasi bank tetap bisa dibukukan, dan selalu dicatat selain di pilihan pertama.')
    money_origin_only = fields.Boolean('Salah transfer hanya ke rekening asal', help='Berlaku bila bank menyebut rekening pengirimnya.')
    money_match_days = fields.Integer('Ingatkan mutasi keluar setelah (hari)', help='Pengembalian yang sudah dibayar tetapi belum terlihat di mutasi bank. 0 = tidak diingatkan.')
    money_refund_days = fields.Integer('Tenggat pengembalian (hari)', help='Dari diajukan sampai dibayar. Lewat dari ini penanggung jawabnya diingatkan, lalu atasannya. 0 = tanpa tenggat.')
    checks_html = fields.Html('Kesiapan', compute='_compute_checks_html', sanitize=False)

    @api.model
    def default_get(self, names):
        values, company = super().default_get(names), self.env.company.sudo()
        for name in set(names) & set(NAMES):
            values[name] = company[name].id if company._fields[name].type == 'many2one' else company[name]
        return values

    def _checks(self):
        """[(beres, judul, langkah bila belum, kapan dibutuhkan)]"""
        self.ensure_one()
        _, company = self.env._, self.company_id.sudo()
        banks = self.env['account.journal'].sudo().search([('type', '=', 'bank'), ('company_id', '=', company.id)])
        names = lambda journals: ', '.join(journals.mapped('name'))      # noqa: E731
        numberless = banks.filtered(lambda journal: not journal.bank_account_id)
        direct = banks.filtered(lambda journal: not journal.outbound_payment_method_line_ids.payment_account_id)
        now, later, portal, approval = _('sekarang'), _('saat pencairan'), _('sebelum portal dibuka'), _('sebelum menyetujui pengembalian')
        rules = self.env['clickerp.refund.rule'].sudo().search([('company_id', 'in', (False, company.id))])
        vacant = rules.filtered(lambda rule: not rule.category_id.approver_ids and not rule.category_id.manager_approval)
        holders = lambda name: self.env['res.users'].sudo().search_count([      # noqa: E731
            ('all_group_ids', 'in', self.env.ref(f'clickerp_money_control.{name}').id), ('company_ids', 'in', company.id), ('share', '=', False)], limit=1)
        checkers, payers = holders('group_money_verifier'), holders('group_money_payer')
        mail = self.env['ir.mail_server'].sudo().search_count([], limit=1) or config.get('smtp_server') not in (None, False, '', 'localhost')
        return [
            (bool(banks) and not banks.filtered(lambda journal: not journal.suspense_account_id), _('Setiap rekening punya akun penampung'), _('Isi Akun Penampung di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal'), now),
            (bool(banks) and not numberless, _('Nomor rekening bank sendiri terisi'), _('Isi di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal: %s. Tanpa ini, rekening Anda bisa terbaca sebagai pengirim', names(numberless)), now),
            (bool(company.money_deposit_account_id), _('Akun titipan dipilih'), _('Pilih di atas. Dibutuhkan untuk salah transfer'), now),
            (bool(company.money_unidentified_account_id), _('Akun dana belum teridentifikasi dipilih'), _('Pilih di atas bila dipakai saat tutup buku'), now),
            (bool(company.money_user_id), _('Penanggung jawab bawaan dipilih'), _('Pilih di atas, supaya setiap kasus ada yang mengerjakan'), now),
            (bool(banks) and not direct, _('Pembayaran keluar punya akun perantara'), _('Isi di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal, tab Pembayaran Keluar: %s', names(direct)), later),
            ('downpayment_account_id' not in company._fields or bool(company.downpayment_account_id), _('Akun uang muka penjualan dipilih'),
             _('Isi di Pengaturan ▸ Penagihan. Bila kosong, faktur uang muka masuk ke pendapatan'), later),
            (bool(rules) and not vacant, _('Setiap aturan persetujuan punya penyetuju'), _('Isi di Uang Masuk & Pengembalian ▸ Aturan Persetujuan: %s', ', '.join(vacant.mapped('name')) or _('belum ada aturan')), approval),
            (bool(rules.filtered(lambda rule: not rule.extra and not rule.max_amount and not rule.type_id and not rule.risk and not rule.new_account)), _('Semua nominal punya aturan'),
             _('Tambah aturan tanpa batas nominal, jenis, dan risiko'), approval),
            (bool(checkers), _('Pemeriksa rekening ditunjuk'), _('Beri kelompok Pemeriksa Rekening di Pengaturan ▸ ClickERP ▸ Pengguna & Peran. Dibutuhkan bila rekening tujuannya berbeda atau nominalnya di atas batas'), approval),
            (bool(payers), _('Pelaksana bayar ditunjuk'), _('Beri kelompok Pelaksana Bayar di Pengaturan ▸ ClickERP ▸ Pengguna & Peran, kepada orang yang bukan penyetuju'), later),
            (box.ready(), _('Kunci sandi terpasang'), _('Minta pengelola server mengisi MONEY_ENCRYPTION_KEY. Tanpa kunci, portalnya tetap tertutup'), portal),
            (bool(mail), _('Server email terpasang'), _('Isi di Pengaturan ▸ Teknis ▸ Email ▸ Server - Surat Keluar. Kode verifikasi dikirim lewat email'), portal),
            (bool(company.email_formatted), _('Email perusahaan terisi'), _('Isi di data perusahaan. Dipakai sebagai pengirim kode'), portal),
        ]

    @api.depends('company_id')
    def _compute_checks_html(self):
        for setup in self:
            rows = Markup().join(Markup('<li><span class="%s fw-bold me-2">%s</span>%s%s</li>') % (
                'text-success' if done else 'text-warning', '✓' if done else '○', title,
                '' if done else Markup('<span class="text-muted"> — %s (%s)</span>') % (step, when)) for done, title, step, when in setup._checks())
            setup.checks_html = Markup('<ul class="list-unstyled mb-0">%s</ul>') % rows

    @api.model
    def action_open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengaturan Uang Masuk & Pengembalian'), 'res_model': self._name, 'res_id': self.create({}).id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'main'}

    def action_save(self):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Pengaturan ini diubah Manajer Keuangan.'))
        company = self.company_id
        if company not in self.env.companies:
            raise AccessError(self.env._('Perusahaan ini tidak sedang Anda buka.'))
        company = company.sudo()
        if self.money_portal_state != company.money_portal_state and self.money_portal_state != 'closed':
            stages = [self.env._('sebelum portal dibuka')] + ([self.env._('sebelum menyetujui pengembalian'), self.env._('saat pencairan')] if self.money_portal_state == 'open' else [])
            missing = [title for done, title, _step, when in self._checks() if not done and when in stages]
            if missing:
                raise UserError(self.env._('Portal belum bisa dibuka. Yang belum beres: %s. Langkahnya ada di bagian Kesiapan.', ', '.join(missing)))
        show = lambda value: value.display_name if isinstance(value, models.BaseModel) else value      # noqa: E731
        before = {name: show(company[name]) for name in NAMES}
        company.write({name: self[name].id if self._fields[name].type == 'many2one' else self[name] for name in NAMES})
        after = {name: show(company[name]) for name in NAMES}
        changed = [name for name in NAMES if before[name] != after[name]]
        if changed:
            self.env['clickerp.money.event']._record(company, 'setup', ', '.join(self._fields[name].string for name in changed), company=company,
                                                     before={name: before[name] for name in changed}, after={name: after[name] for name in changed})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('Pengaturan tersimpan.'), 'next': self.action_open()}}

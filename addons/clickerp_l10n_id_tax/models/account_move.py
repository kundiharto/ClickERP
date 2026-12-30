from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error

from .res_partner import digits


COLLECTOR_CODES = ('02', '03')     # Instansi pemerintah, pemungut lain


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    clickerp_tax_object_id = fields.Many2one(
        'clickerp.tax.object', 'Objek Pajak PPh', index='btree_not_null', copy=True,
        help='Pilih bila baris tagihan vendor ini dipotong PPh (21/22/23/4(2)). Saat tagihan diposting, utang pajak dan bukti potong dibuat otomatis.')


    @api.onchange('product_id', 'account_id')
    def _onchange_clickerp_tax_object(self):
        """Objek pajak bawaan = yang dipakai pada tagihan terakhir vendor yang sama untuk produk/akun yang sama. Hanya bila kosong."""
        for line in self:
            move = line.move_id
            if line.clickerp_tax_object_id or move.move_type != 'in_invoice' or not move.partner_id or not (line.product_id or line.account_id):
                continue
            same = [('product_id', '=', line.product_id.id)] if line.product_id else [('product_id', '=', False), ('account_id', '=', line.account_id.id)]
            last = self.search([('move_id.move_type', '=', 'in_invoice'), ('parent_state', '=', 'posted'), ('display_type', '=', 'product'),
                                ('move_id.commercial_partner_id', '=', move.partner_id.commercial_partner_id.id),
                                ('company_id', '=', move.company_id.id), *same], order='date desc, id desc', limit=1)
            line.clickerp_tax_object_id = last.clickerp_tax_object_id


class AccountMove(models.Model):
    _inherit = 'account.move'

    clickerp_fp_number = fields.Char('No. Seri Faktur Pajak', copy=False, index='btree_not_null',
                                     help='Nomor Faktur Pajak (keluaran: dari Coretax; masukan: dari faktur penjual). Tanda baca diabaikan.')
    clickerp_fp_date = fields.Date('Tanggal Faktur Pajak', copy=False,
                                   help='Menentukan Masa PPN. Kosong = tanggal pencatatan tagihan.')
    clickerp_credit_status = fields.Selection(
        [('creditable', 'Dapat dikreditkan'), ('not_creditable', 'Tidak dapat dikreditkan')], 'Kredit Pajak Masukan',
        default='creditable', copy=False, tracking=True,
        help='Hanya berlaku untuk PPN masukan. Tidak dapat dikreditkan mis. faktur tanpa/cacat, perolehan untuk kegiatan tidak kena pajak, '
             'atau pengeluaran pasal 9 ayat (8) UU PPN. Tidak ikut mengurangi PPN keluaran.')
    clickerp_credit_reason = fields.Char('Alasan Tidak Dikreditkan', copy=False)
    clickerp_withholding_ids = fields.One2many('clickerp.tax.withholding', 'move_id', 'Bukti Potong')
    clickerp_withholding_count = fields.Integer(compute='_compute_clickerp_withholding_count')
    clickerp_collector_code = fields.Boolean('Kode Pemungut Belum Sesuai', compute='_compute_clickerp_collector_code')

    @api.depends('move_type', 'state', 'l10n_id_kode_transaksi', 'invoice_line_ids.tax_ids')
    def _compute_clickerp_collector_code(self):
        """PPN-nya dipungut pelanggan, tetapi kode transaksinya bukan kode pemungut."""
        for m in self:
            kinds = m.invoice_line_ids.tax_ids.flatten_taxes_hierarchy().mapped('clickerp_ppn_kind')
            m.clickerp_collector_code = m.move_type == 'out_invoice' and m.state != 'cancel' and 'collected' in kinds and m.l10n_id_kode_transaksi not in COLLECTOR_CODES

    def action_set_collector_code(self):
        """Betulkan kode di faktur ini, dan ingat di pelanggannya supaya faktur berikutnya langsung benar."""
        self.ensure_one()
        code = self.env.context.get('collector_code')
        if code not in COLLECTOR_CODES:
            raise UserError(self.env._('Pilih kode 02 atau 03.'))
        if self.clickerp_fp_number or self.l10n_id_coretax_document:
            raise UserError(self.env._('Faktur Pajaknya sudah dibuat dengan kode %s. Ganti dulu di Coretax, lalu terbitkan ulang fakturnya.', self.l10n_id_kode_transaksi or '-'))
        self.l10n_id_kode_transaksi = code
        customer = self.commercial_partner_id
        if customer.l10n_id_kode_transaksi != code and customer.has_access('write'):
            customer.l10n_id_kode_transaksi = code

    @api.depends('clickerp_withholding_ids.state')
    def _compute_clickerp_withholding_count(self):
        for m in self:
            m.clickerp_withholding_count = len(m.clickerp_withholding_ids.filtered(lambda w: w.state != 'cancel'))

    @api.constrains('clickerp_fp_number')
    def _check_clickerp_fp_number(self):
        for m in self:
            if m.clickerp_fp_number and not 13 <= len(digits(m.clickerp_fp_number)) <= 17:
                raise ValidationError(self.env._('Nomor seri Faktur Pajak harus 13–17 digit (diisi: %s).', m.clickerp_fp_number))

    def write(self, vals):
        self._clickerp_check_closed_vat(vals)
        result = super().write(vals)
        if {'clickerp_fp_date', 'clickerp_credit_status'} & set(vals):
            self.filtered(lambda m: m.state == 'posted')._clickerp_check_left_out()
        return result

    def _clickerp_with_ppn(self):
        return self.filtered(lambda m: m.is_invoice() and m.line_ids.filtered(
            lambda l: l.display_type == 'product' and 'ppn' in l.tax_ids.mapped('clickerp_ppn_kind')))

    def _clickerp_check_left_out(self):
        """Dokumen ber-PPN yang tanggalnya di masa tertutup, tetapi tidak ikut dihitung di sana, tidak akan masuk rekap mana pun."""
        moves = self._clickerp_with_ppn().filtered(lambda m: m.is_sale_document() or m.clickerp_credit_status != 'not_creditable')
        closed = self.env['clickerp.tax.vat.period']._closed(moves.company_id)
        if not closed:
            return
        for move in moves:
            period = closed._covering(move.company_id, move.clickerp_fp_date or move.date)
            if not period or self.env['clickerp.tax.vat.line'].sudo().search_count([('move_id', '=', move.id), ('period_id', '=', period.id)], limit=1):
                continue
            who = f'{move.display_name}, {move.commercial_partner_id.display_name}'
            if move.is_sale_document():
                raise guide_error(self.env, self.env._('%(m)s bertanggal di %(p)s yang sudah ditutup, jadi PPN-nya tidak akan terhitung di masa mana pun. '
                                           'Pakai tanggal di masa yang masih terbuka. Bila masanya memang perlu dibuka lagi, buka di Masa PPN.',
                                           m=who, p=period.name),
                                  'clickerp_l10n_id_tax.action_tax_vat_period', self.env._('Buka Masa PPN'), res_id=period.id, record=self[:1])
            raise guide_error(self.env, self.env._('%(m)s bertanggal di %(p)s yang sudah ditutup, jadi PPN masukannya tidak akan dikreditkan di masa mana pun. '
                                       'Isi Tanggal Faktur Pajak dengan masa yang masih terbuka, pilih “Tidak dapat dikreditkan”, '
                                       'atau buka kembali masanya di Masa PPN.', m=who, p=period.name),
                              'clickerp_l10n_id_tax.action_tax_vat_period', self.env._('Buka Masa PPN'), res_id=period.id, record=self[:1])

    def _clickerp_check_reported(self):
        """Dokumen yang PPN-nya sudah dihitung di masa tertutup tidak boleh ditarik kembali: angkanya sudah dilaporkan."""
        line = self.env['clickerp.tax.vat.line']._settled(self)[:1]
        if line:
            raise guide_error(self.env, self.env._('%(m)s sudah dihitung di %(p)s yang ditutup, jadi tidak bisa dikembalikan ke draf atau dibatalkan. '
                                       'Buat nota kredit di masa yang masih terbuka, atau buka kembali masanya di Masa PPN.',
                                       m=line.move_id.display_name, p=line.period_id.name),
                              'clickerp_l10n_id_tax.action_tax_vat_period', self.env._('Buka Masa PPN'), res_id=line.period_id.id, record=line.move_id)

    def _clickerp_check_closed_vat(self, vals):
        """Faktur yang sudah dihitung di Masa PPN tertutup tidak boleh pindah masa atau berubah status kreditnya."""
        if not {'clickerp_fp_date', 'clickerp_credit_status'} & set(vals):
            return
        for line in self.env['clickerp.tax.vat.line']._settled(self):
            move, period = line.move_id, line.period_id
            moved = recredited = False
            if 'clickerp_fp_date' in vals:
                day = fields.Date.to_date(vals['clickerp_fp_date']) or fields.Date.to_date(vals.get('date')) or move.date
                moved = not period.date_from <= day <= period.date_to
            if line.direction == 'in' and 'clickerp_credit_status' in vals:
                recredited = vals['clickerp_credit_status'] != move.clickerp_credit_status
            if moved or recredited:
                raise guide_error(self.env, self.env._('%(m)s sudah dihitung di %(p)s yang ditutup, jadi masa dan status kreditnya tidak bisa diubah. '
                                           'Bila memang perlu dibetulkan, buka kembali masanya di Masa PPN.',
                                           m=move.display_name, p=period.name),
                                  'clickerp_l10n_id_tax.action_tax_vat_period', self.env._('Buka Masa PPN'), res_id=period.id, record=move)

    def action_view_withholdings(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bukti Potong'), 'res_model': 'clickerp.tax.withholding',
                'view_mode': 'list,form', 'domain': [('move_id', '=', self.id)]}

    # ------------------------------------------------------------------ pemotongan otomatis
    def _l10n_id_coretax_build_invoice_vals(self, vals):
        """Nama dan alamat pembeli di e-Faktur mengikuti kontak di fakturnya, jadi nomor cabangnya juga, bukan nomor kantor pusat."""
        super()._l10n_id_coretax_build_invoice_vals(vals)
        vals['BuyerIDTKU'] = self.commercial_partner_id.vat + self.partner_id._clickerp_tku()

    def _post(self, soft=True):
        self.filtered(lambda m: m.move_type == 'in_invoice')._clickerp_check_before_post()
        posted = super()._post(soft)
        posted._clickerp_check_left_out()   # sesudah posting: tanggalnya bisa baru ditentukan di sana
        for move in posted.filtered(lambda m: m.move_type == 'in_invoice'):
            move._clickerp_create_withholdings()
        return posted

    def _clickerp_check_before_post(self):
        for move in self:
            partner = move.commercial_partner_id
            objects = move.invoice_line_ids.clickerp_tax_object_id
            if partner.clickerp_npwp_warning and objects.filtered(lambda o: o.rate_no_npwp and o.rate_no_npwp != o.rate):
                raise UserError(self.env._('%(p)s: %(w)s Perbaiki NPWP, atau kosongkan bila memang tidak punya, lalu posting lagi.',
                                           p=partner.display_name, w=partner.clickerp_npwp_warning))
            number = digits(move.clickerp_fp_number)
            if number:
                others = self.search([('id', '!=', move.id), ('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
                                      ('clickerp_fp_number', '!=', False), ('company_id', '=', move.company_id.id),
                                      ('commercial_partner_id', '=', partner.id)])
                twin = others.filtered(lambda m: digits(m.clickerp_fp_number) == number)[:1]
                if twin:
                    raise UserError(self.env._('Nomor Faktur Pajak %(n)s dari %(p)s sudah dipakai pada tagihan %(m)s.',
                                               n=move.clickerp_fp_number, p=partner.display_name, m=twin.display_name))

    def _clickerp_create_withholdings(self):
        """Buat bukti potong (draf) + jurnal utang pajak per objek pajak. Idempoten: lewati bila sudah ada yang aktif."""
        self.ensure_one()
        lines = self.line_ids.filtered(lambda l: l.display_type == 'product' and l.clickerp_tax_object_id)
        if not lines:
            return
        existing = self.clickerp_withholding_ids.filtered(lambda w: w.state != 'cancel')
        if existing:
            return
        Withholding = self.env['clickerp.tax.withholding']
        for obj in lines.clickerp_tax_object_id:
            gross = sum(lines.filtered(lambda l: l.clickerp_tax_object_id == obj).mapped('balance'))
            Withholding._create_from_bill(self, obj, gross)

    def button_draft(self):
        self._clickerp_check_reported()
        self._clickerp_check_fp_answered()
        for move in self:
            issued = move.clickerp_withholding_ids.filtered(lambda w: w.state == 'issued')
            if issued:
                raise UserError(self.env._('Tagihan %(m)s punya bukti potong yang sudah diterbitkan (%(n)s). Batalkan bukti potong lebih dulu.',
                                           m=move.display_name, n=', '.join(issued.mapped('name'))))
            move.clickerp_withholding_ids.filtered(lambda w: w.state == 'draft').action_cancel()
        return super().button_draft()

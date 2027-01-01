from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

MANAGER = 'sales_team.group_sale_manager'
NUMBER, COMPANY = "{{ object.name or 'n/a' }}", '{{ object.company_id.name }}'
REFERENCE = "{{ object.client_order_ref and ('(' + object.client_order_ref + ')') or '' }}"
# Judul email umum berbahasa Indonesia: (judul bawaan yang masih memuat bahasa Inggris, penggantinya).
SUBJECTS = {
    'sale.email_template_edi_sale': (
        ("%s {{ object.state in ('draft', 'sent') and 'Quotation' or 'Order' }} %s %s" % (COMPANY, NUMBER, REFERENCE),),
        "{{ object.state in ('draft', 'sent') and 'Penawaran' or 'Pesanan' }} %s dari %s %s" % (NUMBER, COMPANY, REFERENCE)),
    'sale.email_template_proforma': (
        ("%s {{ object.state in ('draft', 'sent') and 'Pro Forma' or 'Order'}} (Ref %s)" % (COMPANY, NUMBER),),
        "{{ object.state in ('draft', 'sent') and 'Faktur Proforma' or 'Pesanan' }} %s dari %s" % (NUMBER, COMPANY)),
    'sale.mail_template_sale_confirmation': (
        ('%s Order %s %s' % (COMPANY, NUMBER, REFERENCE), 'Order %s %s %s' % (COMPANY, NUMBER, REFERENCE)),
        'Pesanan %s dari %s %s' % (NUMBER, COMPANY, REFERENCE)),
}
TOKENS = {'{bulan}': '%(month)s', '{tahun}': '%(year)s'}


class QuotationLayout(models.Model):
    """Isi surat penawaran yang sama untuk semua orang. Satu per perusahaan; bagian yang kosong memakai data perusahaan."""
    _name = 'clickerp.quotation.layout'
    _description = 'Format Penawaran'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, ondelete='cascade')
    language = fields.Selection([('customer', 'Mengikuti bahasa pelanggan'), ('id', 'Indonesia'), ('en', 'Inggris')], 'Bahasa Surat', required=True, default='customer',
                                help='“Mengikuti bahasa pelanggan”: Indonesia untuk pelanggan yang bahasanya Indonesia atau belum diisi, selain itu Inggris.')
    logo = fields.Binary('Logo Atas', attachment=True, help='Tampil di kiri atas setiap penawaran, siapa pun salesperson-nya. Pakai gambar PNG yang lebar supaya tajam '
                                                            'saat dicetak. Kosong berarti memakai logo perusahaan.')
    tagline = fields.Char('Slogan', help='Tampil di kanan atas.')
    footer_logo = fields.Binary('Logo Bawah', attachment=True, help='Tampil di kaki halaman, di sebelah nama dan alamat perusahaan.')
    footer_name = fields.Char('Nama di Kaki Halaman', help='Kosong berarti memakai nama perusahaan.')
    footer_address = fields.Text('Alamat di Kaki Halaman', help='Kosong berarti memakai alamat perusahaan.')
    footer_phone = fields.Char('Telepon')
    footer_fax = fields.Char('Fax')
    footer_email = fields.Char('Email')
    footer_website = fields.Char('Website')
    default_note = fields.Html('Keterangan Bawaan', help='Mengisi kotak Keterangan pada penawaran baru. Dapat diubah di setiap penawaran.')
    remark_ids = fields.One2many('clickerp.quotation.remark', 'layout_id', 'Catatan', copy=True, help='Baris tetap di kotak Catatan pada surat, misalnya lama pengiriman.')
    bank_heading = fields.Char('Judul Rekening', help='Misalnya nama pemilik rekening dan cabangnya.')
    bank_lines = fields.Text('Nomor Rekening', help='Satu rekening per baris.')
    general_conditions = fields.Text('Syarat dan Ketentuan', help='Satu ketentuan per baris.')
    general_conditions_en = fields.Text('Syarat dan Ketentuan (Inggris)', help='Dipakai di surat berbahasa Inggris. Kosong berarti memakai yang di atas.')
    hold_below_limit = fields.Boolean('Tahan Harga di Bawah Batas', default=True, help='Penawaran dengan harga di bawah batas tidak dapat dikirim atau dikonfirmasi sampai diskonnya disetujui. '
                                                                                   'Bila dimatikan, sales hanya diingatkan lewat aturan harga yang sudah ada.')
    stock_partial = fields.Boolean('Sebut Stok Sebagian', default=True, help='Pelanggan minta 5 dan stoknya 2: tertulis “Ready 2, sisanya Indent 45 hari”. '
                                                                             'Bila dimatikan, seluruh barisnya ditulis Indent.')
    stock_vendor_lead = fields.Boolean('Pakai Lama Kirim Pemasok', default=True, help='Lama indent diambil dari versi penawaran produk, lalu Lama Waktu produk. Bila keduanya kosong, '
                                                                                      'dipakai lama kirim pemasok utamanya. Bila dimatikan, hanya tertulis “Indent”.')
    number_format = fields.Char('Format Nomor', help='Wajib memuat {nomor}. Boleh memakai {bulan} dan {tahun} saat penawaran dibuat. Contoh: Q.{nomor}/QUO/{bulan}/{tahun}. '
                                                     'Kosong berarti nomor tetap seperti sekarang. Penawaran lama tidak berubah.')
    next_number = fields.Integer('Nomor Berikutnya', compute='_compute_next_number', inverse='_inverse_next_number', help='Angka untuk penawaran baru berikutnya. Bertambah sendiri.')
    number_preview = fields.Char('Contoh Nomor', compute='_compute_number_preview')
    sequence_id = fields.Many2one('ir.sequence', readonly=True, copy=False, ondelete='set null')

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya Format Penawaran. Buka yang sudah ada lalu ubah di sana.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Format Penawaran %s', rec.company_id.name or '')

    @api.depends('number_format', 'next_number')
    def _compute_number_preview(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.number_preview = (rec.number_format or '').replace('{nomor}', str(rec.next_number)).replace(
                '{bulan}', f'{today.month:02d}').replace('{tahun}', str(today.year)) or False

    @api.constrains('number_format', 'next_number')
    def _check_number_format(self):
        for rec in self.filtered('number_format'):
            rest = rec.number_format
            for token in ('{nomor}', *TOKENS):
                rest = rest.replace(token, '')
            if rec.number_format.count('{nomor}') != 1 or set(rest) & set('{}%'):
                raise ValidationError(self.env._('Format Nomor harus memuat {nomor} satu kali. Selain itu hanya {bulan} dan {tahun} yang dikenali.'))
            if rec.next_number < 1:
                raise ValidationError(self.env._('Nomor Berikutnya harus 1 atau lebih.'))
            if self.env['sale.order'].sudo().search_count([('company_id', '=', rec.company_id.id), ('name', '=', rec.number_preview)], limit=1):
                raise ValidationError(self.env._('Nomor %s sudah dipakai. Naikkan Nomor Berikutnya.', rec.number_preview))

    # ------------------------------------------------------------------ nomor
    # Urutan berkode `sale.order` milik perusahaan otomatis dipakai penomoran penawaran bawaan, mendahului urutan umum.
    def _ensure_sequence(self):
        self.ensure_one()
        rec = self.sudo()
        if not rec.sequence_id:
            rec.sequence_id = self.env['ir.sequence'].sudo().create({
                'name': f'Penawaran {rec.company_id.name}', 'code': 'sale.order', 'company_id': rec.company_id.id, 'padding': 0, 'active': False})
        return rec.sequence_id

    @api.depends('sequence_id.number_next')
    def _compute_next_number(self):
        for rec in self:
            sequence = rec.sudo().sequence_id
            sequence.invalidate_recordset(['number_next_actual'])
            rec.next_number = sequence.number_next_actual or 1

    def _inverse_next_number(self):
        for rec in self.filtered(lambda r: r.next_number > 0):
            rec._ensure_sequence().number_next_actual = rec.next_number

    def _sync_sequence(self):
        for rec in self:
            if not rec.number_format:
                rec.sudo().sequence_id.active = False
                continue
            fmt = rec.number_format
            for token, code in TOKENS.items():
                fmt = fmt.replace(token, code)
            prefix, suffix = fmt.split('{nomor}')
            rec._ensure_sequence().write({'prefix': prefix, 'suffix': suffix, 'active': True})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_sequence()
        return records

    def write(self, vals):
        result = super().write(vals)
        if 'number_format' in vals:
            self._sync_sequence()
        return result

    def unlink(self):
        sequences = self.sudo().sequence_id
        result = super().unlink()
        sequences.unlink()
        return result

    # ------------------------------------------------------------------ layar
    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1)

    @api.model
    def action_open_current(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Penjualan yang dapat mengubah Format Penawaran.'))
        layout = self._for(self.env.company) or self.create({'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Format Penawaran'), 'res_model': self._name, 'res_id': layout.id,
                'view_mode': 'form', 'views': [(False, 'form')]}

    @api.model
    def _name_email_subjects(self):
        """Dijalankan setiap modul dipasang atau diperbarui, karena templat bawaannya bertanda noupdate. Judul yang sudah diubah perusahaan tidak disentuh."""
        if 'id_ID' in dict(self.env['res.lang'].get_installed()):
            for xmlid, (core, subject) in SUBJECTS.items():
                template = self.env.ref(xmlid, raise_if_not_found=False)
                if template and template.with_context(lang='id_ID').subject in core:
                    # Judul Inggrisnya ditulis ulang apa adanya; bila tidak, ia ikut tertimpa selama bahasa Inggris belum diaktifkan.
                    template.update_field_translations('subject', {'en_US': template.with_context(lang='en_US').subject, 'id_ID': subject})
        return True

    def action_preview(self):
        self.ensure_one()
        order = self.env['sale.order'].search([('company_id', '=', self.company_id.id), ('order_line', '!=', False)], order='id desc', limit=1)
        if not order:
            raise UserError(self.env._('Belum ada penawaran untuk dijadikan contoh. Buat satu penawaran dulu, lalu klik “Lihat Contoh PDF” lagi.'))
        return self.env.ref('sale.action_report_saleorder').report_action(order)


class QuotationRemark(models.Model):
    _name = 'clickerp.quotation.remark'
    _description = 'Baris Catatan Penawaran'
    _order = 'sequence, id'

    layout_id = fields.Many2one('clickerp.quotation.layout', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='layout_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Judul', required=True)
    text = fields.Text('Isi', required=True)
    name_en = fields.Char('Judul (Inggris)', help='Dipakai di surat berbahasa Inggris. Kosong berarti memakai Judul.')
    text_en = fields.Text('Isi (Inggris)', help='Dipakai di surat berbahasa Inggris. Kosong berarti memakai Isi.')

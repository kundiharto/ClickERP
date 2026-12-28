from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

ITEM_TYPES = [('signature', 'Tanda Tangan'), ('initial', 'Inisial'), ('text', 'Teks'), ('multiline', 'Teks Beberapa Baris'),
              ('checkbox', 'Kotak Centang'), ('selection', 'Pilihan'), ('date', 'Tanggal')]
LINKED = [('name', 'Nama kontak'), ('email', 'Email kontak'), ('phone', 'Telepon kontak'), ('company', 'Nama perusahaan kontak'),
          ('today', 'Tanggal hari ini')]


class SignTag(models.Model):
    _name = 'clickerp.sign.tag'
    _description = 'Label Tanda Tangan'

    name = fields.Char('Label', required=True)
    color = fields.Integer('Warna')

    _unique_name = models.Constraint('unique(name)', 'Nama label harus unik.')


class SignRole(models.Model):
    _name = 'clickerp.sign.role'
    _description = 'Peran Penandatangan'
    _order = 'sequence, id'

    name = fields.Char('Peran', required=True, translate=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer('Warna', default=1)
    is_subject = fields.Boolean('Untuk Pihak Dokumen', help='Nyalakan untuk peran seperti Karyawan atau Pelanggan. Saat tanda tangan diminta dari data karyawan atau pesanan, kontaknya '
                                                            'langsung mengisi peran ini. Bila tidak ada peran yang dinyalakan, kontaknya mengisi peran pertama.')

    _unique_name = models.Constraint('unique(name)', 'Nama peran harus unik.')

    def _subject(self):
        """Peran yang diisi kontak dokumennya: yang bertanda, atau yang pertama bila tidak ada yang ditandai."""
        return self.filtered('is_subject')[:1] or self[:1]


class SignTemplate(models.Model):
    _name = 'clickerp.sign.template'
    _description = 'Templat Tanda Tangan'
    _inherit = ['mail.thread']
    _order = 'name'

    name = fields.Char('Nama', required=True, tracking=True)
    active = fields.Boolean(default=True)
    datas = fields.Binary('Dokumen PDF', attachment=True, required=True)
    file_name = fields.Char('Nama File')
    page_count = fields.Integer(compute='_compute_page_count', store=True)
    item_ids = fields.One2many('clickerp.sign.item', 'template_id', 'Bidang', copy=True)
    role_ids = fields.Many2many('clickerp.sign.role', compute='_compute_roles', string='Peran Dipakai')
    tag_ids = fields.Many2many('clickerp.sign.tag', 'clickerp_sign_tpl_tag_rel', 'template_id', 'tag_id', string='Label')
    valid_days = fields.Integer('Berlaku (hari)', default=30, help='Masa berlaku permintaan bawaan; 0 = tidak kedaluwarsa.')
    redirect_url = fields.Char('Tautan Setelah Selesai')
    available_model = fields.Selection([('res.partner', 'Kontak')], 'Tersedia di')
    group_ids = fields.Many2many('res.groups', 'clickerp_sign_tpl_group_rel', 'template_id', 'group_id',
                                 string='Pengguna/Grup Berwenang', help='Kosong = semua pengguna Sign.')
    owner_id = fields.Many2one('res.users', 'Pemilik', default=lambda s: s.env.user)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    request_count = fields.Integer(compute='_compute_request_count')
    used = fields.Boolean(compute='_compute_request_count', help='Sudah dipakai: bidang tidak dapat diubah lagi (duplikat dulu).')

    @api.depends('datas')
    def _compute_page_count(self):
        from odoo.tools.pdf import PdfReader
        import io
        for rec in self:
            try:
                rec.page_count = len(PdfReader(io.BytesIO(rec.datas.content)).pages) if rec.datas else 0
            except Exception:
                rec.page_count = 0

    @api.depends('item_ids.role_id')
    def _compute_roles(self):
        for rec in self:
            rec.role_ids = rec.item_ids.role_id

    def _compute_request_count(self):
        data = self.env['clickerp.sign.request']._read_group([('template_id', 'in', self.ids)], ['template_id'], ['__count'])
        counts = {t.id: c for t, c in data}
        # Permintaan milik orang lain tidak tampil di hitungannya, tetapi tetap mengunci templatnya.
        locked = {t.id for t, in self.env['clickerp.sign.request'].sudo()._read_group([('template_id', 'in', self.ids)], ['template_id'])}
        for rec in self:
            rec.request_count = counts.get(rec.id, 0)
            rec.used = rec.id in locked

    @api.constrains('datas')
    def _check_pdf(self):
        from odoo.tools.pdf import PdfReader
        import io
        for rec in self.filtered('datas'):
            try:
                PdfReader(io.BytesIO(rec.datas.content))
            except Exception:
                raise ValidationError(self.env._('Berkas harus berupa PDF yang valid.'))

    def write(self, vals):
        if 'item_ids' in vals or 'datas' in vals:
            self._check_not_used()
        return super().write(vals)

    def _check_not_used(self):
        for rec in self.filtered('used'):
            raise UserError(self.env._('Templat "%s" sudah dipakai dan tidak dapat diubah. Duplikat dulu untuk membuat versi baru.', rec.name))

    def action_duplicate_template(self):
        self.ensure_one()
        copy = self.copy({'name': self.env._('%s (salinan)', self.name)})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': copy.id, 'view_mode': 'form'}

    def action_new_request(self):
        self.ensure_one()
        return self.env['clickerp.sign.send.wizard'].with_context(default_template_id=self.id)._open()


class SignItem(models.Model):
    _name = 'clickerp.sign.item'
    _description = 'Bidang pada Templat'
    _order = 'template_id, page, pos_y, pos_x'

    template_id = fields.Many2one('clickerp.sign.template', required=True, ondelete='cascade')
    name = fields.Char('Nama Bidang', help='Nama yang dilihat penandatangan.')
    type = fields.Selection(ITEM_TYPES, 'Jenis', default='signature', required=True)
    role_id = fields.Many2one('clickerp.sign.role', 'Peran', required=True)
    page = fields.Integer('Halaman', default=1, required=True)
    pos_x = fields.Float('Posisi X (%)', default=10.0, help='Dari tepi kiri, persen lebar halaman.')
    pos_y = fields.Float('Posisi Y (%)', default=80.0, help='Dari tepi atas, persen tinggi halaman.')
    width = fields.Float('Lebar (%)', default=25.0)
    height = fields.Float('Tinggi (%)', default=6.0)
    required = fields.Boolean('Wajib', default=True)
    placeholder = fields.Char('Contoh Isian')
    tip = fields.Char('Petunjuk')
    options = fields.Char('Pilihan (pisahkan koma)', help='Untuk jenis Pilihan.')
    linked_field = fields.Selection(LINKED, 'Isi Otomatis dari')
    read_only = fields.Boolean('Hanya Baca', help='Terisi otomatis dan tidak dapat diubah penandatangan.')

    @api.constrains('page', 'pos_x', 'pos_y', 'width', 'height', 'type', 'options')
    def _check_item(self):
        for rec in self:
            pages = rec.template_id.page_count
            if rec.page < 1 or (pages and rec.page > pages):
                raise ValidationError(self.env._('Halaman bidang harus antara 1 dan %s.', pages))
            if not (0 <= rec.pos_x <= 100 and 0 <= rec.pos_y <= 100 and 0 < rec.width <= 100 and 0 < rec.height <= 100) \
                    or rec.pos_x + rec.width > 100.01 or rec.pos_y + rec.height > 100.01:
                raise ValidationError(self.env._('Posisi dan ukuran bidang harus berada di dalam halaman (0–100%).'))
            if rec.type == 'selection' and not (rec.options or '').strip():
                raise ValidationError(self.env._('Bidang Pilihan memerlukan daftar pilihan.'))

    # Bidang ikut terkunci bersama templatnya, juga bila barisnya diubah langsung.
    @api.model_create_multi
    def create(self, vals_list):
        items = super().create(vals_list)
        items.template_id._check_not_used()
        return items

    def write(self, vals):
        self.template_id._check_not_used()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _keep_used(self):
        self.template_id._check_not_used()

    def _option_list(self):
        self.ensure_one()
        return [o.strip() for o in (self.options or '').split(',') if o.strip()]

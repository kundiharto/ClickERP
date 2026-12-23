from odoo import api, fields, models
from odoo.exceptions import ValidationError

REQ = [('required', 'Wajib'), ('optional', 'Opsional'), ('no', 'Tidak Ada')]


class ApprovalCategory(models.Model):
    _name = 'clickerp.approval.category'
    _description = 'Kategori Persetujuan'
    _order = 'sequence, id'

    name = fields.Char('Kategori Persetujuan', required=True, translate=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    description = fields.Char('Deskripsi', translate=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    image = fields.Binary('Gambar')

    automated_sequence = fields.Boolean('Urutan Otomatis',
        help='Subjek persetujuan diisi otomatis dengan nomor urut.')
    sequence_code = fields.Char('Kode Awalan')
    sequence_id = fields.Many2one('ir.sequence', 'Urutan', copy=False, ondelete='set null')

    has_date = fields.Selection(REQ, 'Tanggal', default='no', required=True)
    has_period = fields.Selection(REQ, 'Periode', default='no', required=True)
    has_item = fields.Selection(REQ, 'Barang', default='no', required=True)
    has_quantity = fields.Selection(REQ, 'Jumlah (Kuantitas)', default='no', required=True)
    has_amount = fields.Selection(REQ, 'Nominal', default='no', required=True)
    has_reference = fields.Selection(REQ, 'Referensi', default='no', required=True)
    has_partner = fields.Selection(REQ, 'Kontak', default='no', required=True)
    has_location = fields.Selection(REQ, 'Lokasi', default='no', required=True)
    has_document = fields.Selection([('required', 'Wajib'), ('optional', 'Opsional')],
                                    'Dokumen', default='optional', required=True)

    request_properties_definition = fields.PropertiesDefinition('Definisi Properti')
    create_rfq = fields.Boolean('Buat RFQ',
        help='Saat disetujui, membuat Permintaan Penawaran (RFQ) dari baris barang untuk kontak (pemasok) di permintaan.')

    manager_approval = fields.Boolean('Manajer Karyawan',
        help='Manajer pemilik permintaan otomatis menjadi approver wajib.')
    approver_ids = fields.One2many('clickerp.approval.category.approver', 'category_id', 'Approver')
    approval_minimum = fields.Integer('Persetujuan Minimum', default=1, required=True)
    sequential = fields.Boolean('Berurutan', help='Approver diminta satu per satu menurut urutannya. Mati = semua diminta sekaligus.')
    allow_delegation = fields.Boolean('Boleh Didelegasikan', help='Approver yang berhalangan boleh menunjuk pengganti untuk satu permintaan. Penunjukannya tercatat.')
    invalid_minimum = fields.Boolean(compute='_compute_invalid_minimum')

    request_count = fields.Integer(compute='_compute_counts')
    to_review_count = fields.Integer('Perlu Ditinjau', compute='_compute_counts')
    my_pending_count = fields.Integer('Permintaan Saya Menunggu', compute='_compute_counts')

    @api.depends('approval_minimum', 'approver_ids', 'manager_approval')
    def _compute_invalid_minimum(self):
        for rec in self:
            rec.invalid_minimum = rec.approval_minimum > len(rec.approver_ids) + (1 if rec.manager_approval else 0)

    @api.depends_context('uid')
    def _compute_counts(self):
        Request = self.env['clickerp.approval.request']
        Approver = self.env['clickerp.approval.approver']
        for rec in self:
            rec.request_count = Request.search_count([('category_id', '=', rec.id)])
            rec.to_review_count = Approver.search_count([
                ('request_id.category_id', '=', rec.id), ('user_id', '=', self.env.uid),
                ('status', '=', 'pending'), ('request_id.state', '=', 'pending')])
            rec.my_pending_count = Request.search_count([
                ('category_id', '=', rec.id), ('request_owner_id', '=', self.env.uid), ('state', '=', 'pending')])

    @api.constrains('approval_minimum')
    def _check_minimum(self):
        for rec in self:
            if rec.approval_minimum < 0:
                raise ValidationError(self.env._('Persetujuan minimum tidak boleh negatif.'))

    def _ensure_sequence(self):
        for rec in self:
            if rec.automated_sequence and not rec.sequence_id:
                rec.sequence_id = self.env['ir.sequence'].sudo().create({
                    'name': 'Persetujuan: %s' % rec.name,
                    'prefix': ((rec.sequence_code or '') + '/') if rec.sequence_code else '',
                    'padding': 4,
                    'company_id': False,
                })
            elif rec.automated_sequence and rec.sequence_id:
                rec.sequence_id.sudo().prefix = ((rec.sequence_code or '') + '/') if rec.sequence_code else ''

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._ensure_sequence()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if 'automated_sequence' in vals or 'sequence_code' in vals:
            self._ensure_sequence()
        return res

    def action_new_request(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'clickerp.approval.request', 'view_mode': 'form',
            'views': [(False, 'form')], 'target': 'current',
            'context': {'default_category_id': self.id},
        }

    def action_open_requests(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('clickerp_approvals.action_request_all')
        action['domain'] = [('category_id', '=', self.id)]
        action['context'] = {'default_category_id': self.id}
        return action

    def action_open_to_review(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('clickerp_approvals.action_request_all')
        action['domain'] = [('category_id', '=', self.id), ('state', '=', 'pending'),
                            ('approver_ids.user_id', '=', self.env.uid), ('approver_ids.status', '=', 'pending')]
        return action


class ApprovalCategoryApprover(models.Model):
    _name = 'clickerp.approval.category.approver'
    _description = 'Approver Default Kategori'
    _order = 'sequence, id'

    category_id = fields.Many2one('clickerp.approval.category', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    user_id = fields.Many2one('res.users', 'Pengguna', required=True,
                              domain=[('share', '=', False)])
    required = fields.Boolean('Wajib')

    _unique_user = models.Constraint('unique(category_id, user_id)', 'Pengguna ini sudah menjadi approver kategori.')

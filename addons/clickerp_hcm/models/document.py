from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain

from odoo.addons.clickerp_guide.navigation import guide_error

from .policy import day_list


class HcmDocumentType(models.Model):
    _name = 'hcm.document.type'
    _description = 'Jenis Dokumen Karyawan'
    _order = 'sequence, name'

    name = fields.Char('Nama', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    expires = fields.Boolean('Punya Masa Berlaku')
    medical = fields.Boolean('Dokumen Medis', help='Hanya bisa dibuka oleh yang ditunjuk di Kebijakan SDM, dan setiap pembukaan tercatat.')
    employee_visible = fields.Boolean('Terlihat Karyawannya', default=True, help='Karyawan bisa membaca dokumen jenis ini miliknya sendiri.')
    onboarding = fields.Boolean('Diminta Saat Masuk Kerja')
    reminder_days = fields.Char('Ingatkan Sebelum Habis (hari)', help='Kosong berarti mengikuti Kebijakan SDM.')
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong berarti dipakai semua perusahaan.')


class HcmDocument(models.Model):
    _name = 'hcm.document'
    _description = 'Dokumen Karyawan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'employee_id, type_id, version desc, id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', related='employee_id.company_id', store=True, index=True)
    type_id = fields.Many2one('hcm.document.type', 'Jenis', required=True, index=True, ondelete='restrict')
    number = fields.Char('Nomor Dokumen')
    date_issue = fields.Date('Tanggal Terbit')
    date_expiry = fields.Date('Berlaku Sampai', tracking=True, index=True)
    file = fields.Binary('Berkas', attachment=True, copy=False)
    file_name = fields.Char('Nama Berkas')
    note = fields.Text('Catatan')
    expires = fields.Boolean(related='type_id.expires')
    medical = fields.Boolean(related='type_id.medical', store=True)
    version = fields.Integer('Versi', default=1, readonly=True, copy=False)
    previous_id = fields.Many2one('hcm.document', 'Menggantikan', readonly=True, copy=False, index=True, ondelete='restrict')
    is_latest = fields.Boolean('Versi Terbaru', default=True, readonly=True, copy=False, index=True)
    history_count = fields.Integer(compute='_compute_history_count')
    state = fields.Selection([('valid', 'Berlaku'), ('expiring', 'Segera Habis'), ('expired', 'Habis'), ('incomplete', 'Belum Lengkap'), ('replaced', 'Diganti')],
                             'Status', compute='_compute_state', search='_search_state')
    may_open = fields.Boolean(compute='_compute_may_open', search='_search_may_open')

    _expiry = models.Constraint('CHECK(date_expiry IS NULL OR date_issue IS NULL OR date_expiry >= date_issue)', 'Tanggal habis tidak boleh sebelum tanggal terbit.')

    @api.depends('type_id', 'employee_id', 'number')
    def _compute_display_name(self):
        for document in self:
            document.display_name = ' '.join(filter(None, (document.type_id.name, document.employee_id.name)))

    @api.depends('previous_id')
    def _compute_history_count(self):
        for document in self:
            document.history_count = document.version - 1

    def _horizon(self):
        return max(day_list(self.type_id.reminder_days or self.env['hcm.policy']._for(self.company_id).reminder_days), default=0)

    @api.depends('date_expiry', 'is_latest', 'type_id.expires', 'type_id.reminder_days')
    def _compute_state(self):
        for document in self:
            today = self.env['hcm.reminder']._today(document.company_id or self.env.company)
            if not document.is_latest:
                document.state = 'replaced'
            elif not document.date_expiry:
                document.state = 'incomplete' if document.type_id.expires else 'valid'
            elif document.date_expiry < today:
                document.state = 'expired'
            else:
                document.state = 'expiring' if document.date_expiry <= today + timedelta(days=document.sudo()._horizon()) else 'valid'

    def _search_state(self, operator, value):
        if operator != 'in':
            return NotImplemented
        found = self.sudo().search([]).filtered(lambda d: d.state in value)
        return [('id', 'in', found.ids)]

    # ------------------------------------------------------------------ dokumen medis: aturan aksesnya mengikuti kebijakan, jadi dihitung saat dibaca
    @api.model
    def _medical_companies(self):
        policies = self.env['hcm.policy'].sudo().search([])
        return policies.company_id.filtered(lambda c: self.env['hcm.policy']._can('view_medical', c)).ids

    @api.depends_context('uid')
    @api.depends('medical', 'company_id')
    def _compute_may_open(self):
        allowed = self._medical_companies()
        for document in self:
            document.may_open = not document.medical or document.company_id.id in allowed

    def _search_may_open(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domain = Domain('medical', '=', False) | Domain('company_id', 'in', self._medical_companies())
        return domain if True in value else ~domain

    def action_open_medical(self):
        """Berkas medis dibuka lewat tombol supaya tercatat."""
        self.ensure_one()
        self.check_access('read')
        if self.medical:
            if not self.env['hcm.policy']._can('view_medical', self.company_id):
                raise guide_error(self.env, self.env._('Dokumen medis hanya bisa dibuka oleh yang ditunjuk di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'), record=self, kind=AccessError)
            self.env['hcm.audit.log']._record('view_medical', self.employee_id.sudo(), self.type_id.name)
        return {'type': 'ir.actions.act_url', 'url': f'/web/content/{self._name}/{self.id}/file/{self.file_name or "dokumen"}?download=true', 'target': 'new'}

    # ------------------------------------------------------------------ versi
    def action_renew(self):
        """Perpanjangan membuat versi baru; versi lama tetap tersimpan dan tidak diubah lagi."""
        self.ensure_one()
        if not self.is_latest:
            raise UserError(self.env._('Dokumen ini sudah diganti versi yang lebih baru.'))
        fresh = self.create({'employee_id': self.employee_id.id, 'type_id': self.type_id.id, 'number': self.number, 'previous_id': self.id, 'version': self.version + 1})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': fresh.id, 'view_mode': 'form', 'name': fresh.display_name}

    def action_history(self):
        self.ensure_one()
        chain, step = self, self
        while step.previous_id and step.previous_id not in chain:
            step = step.previous_id
            chain |= step
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat %s', self.display_name), 'res_model': self._name, 'view_mode': 'list,form',
                'domain': [('id', 'in', chain.ids)]}

    @api.model_create_multi
    def create(self, vals_list):
        documents = super().create(vals_list)
        for document in documents.filtered('previous_id'):
            old = document.previous_id.sudo()
            if old.employee_id != document.employee_id or old.type_id != document.type_id:
                raise ValidationError(self.env._('Versi baru harus milik karyawan dan jenis dokumen yang sama.'))
            old.with_context(hcm_version=True).write({'is_latest': False})
            old.activity_unlink(['mail.mail_activity_data_todo'])
        return documents

    def write(self, vals):
        if not (self.env.su and self.env.context.get('hcm_version')) and self.filtered(lambda d: not d.is_latest) \
                and vals.keys() & {'file', 'number', 'date_issue', 'date_expiry', 'type_id', 'employee_id', 'is_latest', 'version', 'previous_id'}:
            raise UserError(self.env._('Versi lama disimpan sebagai riwayat dan tidak bisa diubah.'))
        if not self.env.su and vals.keys() & {'is_latest', 'version', 'previous_id'}:
            raise UserError(self.env._('Versi dokumen diatur lewat tombol “Perbarui”.'))
        res = super().write(vals)
        if 'date_expiry' in vals:
            self.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_document').unlink()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_except_history(self):
        if self.sudo().filtered(lambda d: not d.is_latest):
            raise UserError(self.env._('Versi lama tidak bisa dihapus.'))

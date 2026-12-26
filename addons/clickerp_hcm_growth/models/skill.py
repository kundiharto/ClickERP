from collections import defaultdict

from odoo import api, fields, models

AREAS = [('product', 'Produk'), ('brand', 'Merek'), ('instrument', 'Alat'), ('service', 'Layanan Teknis'), ('calibration', 'Kalibrasi'), ('sales', 'Penjualan'), ('admin', 'Administrasi'), ('management', 'Manajemen')]


class HrSkill(models.Model):
    _inherit = 'hr.skill'

    hcm_area = fields.Selection(AREAS, 'Bidang')
    hcm_critical = fields.Boolean('Penting bagi Usaha', help='Diperiksa apakah masih dikuasai cukup banyak orang.')
    hcm_min_people = fields.Integer('Dikuasai Paling Sedikit (orang)', default=2)
    hcm_owner_id = fields.Many2one('hr.employee', 'Penanggung Jawab', domain="[('active', '=', True)]")
    hcm_holder_count = fields.Integer('Yang Menguasai', compute='_compute_hcm_holders')
    hcm_holder_names = fields.Char('Siapa Saja', compute='_compute_hcm_holders')
    hcm_risk = fields.Selection([('ok', 'Cukup'), ('few', 'Kurang'), ('single', 'Hanya Satu Orang'), ('none', 'Tidak Ada')], 'Ketersediaan', compute='_compute_hcm_holders', search='_search_hcm_risk')

    _people = models.Constraint('CHECK(hcm_min_people >= 0)', 'Jumlah orang tidak boleh negatif.')

    @api.model
    def _hcm_holders(self, companies=None, skills=None):
        """{keahlian: karyawan aktif yang menguasainya}. Yang sudah keluar, dan sertifikat yang habis, tidak dihitung."""
        today, out = fields.Date.context_today(self), defaultdict(lambda: self.env['hr.employee'].sudo())
        companies = companies or self.env.companies
        ready = {c.id: self.env['hcm.policy']._for(c).skill_ready for c in companies}
        domain = [('employee_id.active', '=', True), ('employee_id.company_id', 'in', companies.ids), '|', ('valid_to', '=', False), ('valid_to', '>=', today)]
        for row in self.env['hr.employee.skill'].sudo().search(domain + ([('skill_id', 'in', skills.ids)] if skills else [])):
            person = row.employee_id
            if (not person.departure_id or not person.departure_date or person.departure_date >= today) and row.level_progress >= ready[person.company_id.id]:
                out[row.skill_id] |= person
        return out

    @api.depends_context('allowed_company_ids')
    def _compute_hcm_holders(self):
        holders = self._hcm_holders(skills=self)
        for skill in self:
            people = holders.get(skill, self.env['hr.employee'])
            count = skill.hcm_holder_count = len(people)
            skill.hcm_holder_names = ', '.join(people.mapped('name')[:6]) or False
            skill.hcm_risk = 'none' if not count else 'single' if count == 1 and skill.hcm_min_people > 1 else 'few' if count < skill.hcm_min_people else 'ok'

    def _search_hcm_risk(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('id', 'in', self.search([]).filtered(lambda s: s.hcm_risk in value).ids)]

    def action_hcm_train(self):
        self.ensure_one()
        ready = self.env['hcm.policy']._for(self.env.company).skill_ready
        level = self.skill_type_id.skill_level_ids.filtered(lambda x: x.level_progress >= ready).sorted('level_progress')[:1]      # tingkat terendah yang sudah dihitung menguasai
        return {'type': 'ir.actions.act_window', 'name': self.env._('Rencana Pelatihan'), 'res_model': 'hcm.training', 'view_mode': 'form', 'target': 'current',
                'context': {'default_name': self.env._('Kuasai %s', self.name), 'default_skill_id': self.id, 'default_level_id': level.id, 'default_reason': 'skill'}}

    def action_hcm_people(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': 'hr.employee.skill', 'views': [(self.env.ref('clickerp_hcm_growth.view_employee_skill_list').id, 'list'), (False, 'form')],
                'domain': [('skill_id', '=', self.id)]}


class HrEmployeeSkill(models.Model):
    _inherit = 'hr.employee.skill'

    hcm_evidence = fields.Char('Bukti', help='Misalnya nama pelatihan, nomor sertifikat, atau pekerjaan yang pernah diselesaikan.')
    hcm_assessed_on = fields.Date('Terakhir Dinilai', readonly=True)
    hcm_assessor_id = fields.Many2one('res.users', 'Dinilai Oleh', readonly=True)
    hcm_department_id = fields.Many2one(related='employee_id.department_id', string='Departemen')
    hcm_expiry = fields.Selection([('valid', 'Berlaku'), ('soon', 'Segera Habis'), ('expired', 'Sudah Habis')], 'Masa Berlaku', compute='_compute_hcm_expiry')

    def _get_passive_fields(self):
        return [*super()._get_passive_fields(), 'hcm_evidence', 'hcm_assessed_on', 'hcm_assessor_id']

    @api.depends('valid_to')
    def _compute_hcm_expiry(self):
        today = fields.Date.context_today(self)
        for row in self:
            days = self.env['hcm.policy']._for(row.employee_id.company_id).certificate_days if row.valid_to else 0
            row.hcm_expiry = 'valid' if not row.valid_to or (row.valid_to - today).days > days else 'soon' if row.valid_to >= today else 'expired'

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows._hcm_assessed()
        return rows

    def write(self, vals):
        result = super().write(vals)
        if 'skill_level_id' in vals:
            self._hcm_assessed()
        return result

    def _hcm_assessed(self):
        """Mengisi sendiri tidak dihitung sebagai dinilai orang."""
        for row in self.sudo():
            if row.employee_id.user_id != self.env.user:
                super(HrEmployeeSkill, row).write({'hcm_assessed_on': fields.Date.context_today(self), 'hcm_assessor_id': self.env.uid})

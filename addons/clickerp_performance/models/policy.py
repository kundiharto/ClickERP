"""Kebijakan SLA. Versi yang pernah aktif tidak berubah; perubahan selalu berupa versi baru yang berlaku ke depan."""
import ast

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import UserError, ValidationError


def hours(seconds_field, label, **kw):
    """Field jam untuk layar; yang tersimpan tetap detik bulat."""
    def compute(self):
        for rec in self:
            rec[name] = rec[seconds_field] / 3600

    def inverse(self):
        for rec in self:
            rec[seconds_field] = round(rec[name] * 3600)

    name = seconds_field.replace('_seconds', '_hours')
    return fields.Float(label, compute=api.depends(seconds_field)(compute), inverse=inverse, readonly=False, **kw)


class WorkProcess(models.Model):
    _name = 'clickerp.work.process'
    _description = 'Proses Kerja'
    _clear_cache_name = 'default'  # daftar proses yang diukur
    _order = 'sequence, id'

    name = fields.Char('Proses', required=True, translate=True)
    code = fields.Char('Kode', required=True, readonly=True)
    sequence = fields.Integer(default=10)
    description = fields.Char('Yang Diukur', translate=True)
    active = fields.Boolean('Aktif', default=True)

    _code = models.Constraint('unique(code)', 'Kode proses harus unik.')

    @api.model
    @api.ormcache()
    def _tracked_codes(self):
        """Proses yang punya kebijakan aktif. Proses lain tidak dicatat sama sekali."""
        versions = self.env['clickerp.sla.policy.version'].sudo().search([('state', '=', 'active'), ('policy_id.active', '=', True), ('policy_id.process_id.active', '=', True)])
        return frozenset(versions.policy_id.process_id.mapped('code'))


class WorkComplexity(models.Model):
    _name = 'clickerp.work.complexity'
    _description = 'Bobot Kerumitan'
    _inherit = ['mail.thread']
    _order = 'process_id, sequence, id'

    name = fields.Char('Tingkat', required=True, tracking=True)
    process_id = fields.Many2one('clickerp.work.process', 'Proses', required=True, index=True, ondelete='cascade', tracking=True)
    sequence = fields.Integer(default=10)
    domain = fields.Char('Syarat Dokumen', default='[]', tracking=True, help='Dokumen yang cocok dengan tingkat ini. Tingkat pertama yang cocok dipakai. Kosong = semua.')
    weight = fields.Float('Bobot Beban', default=1.0, tracking=True, help='Pengali usaha standar. 2 = dihitung dua kali pekerjaan biasa.')
    target_factor = fields.Float('Pengali Target SLA', default=1.0, tracking=True, help='Pengali tenggat. 1,5 = waktunya 50% lebih panjang.')
    active = fields.Boolean('Aktif', default=True)

    _positive = models.Constraint('CHECK(weight > 0 AND target_factor > 0)', 'Bobot dan pengali harus lebih dari nol.')

    @api.constrains('domain')
    def _check_domain(self):
        for rec in self:
            try:
                valid = isinstance(ast.literal_eval(rec.domain or '[]'), list)
            except (ValueError, SyntaxError):
                valid = False
            if not valid:
                raise ValidationError(self.env._('Syarat dokumen "%s" tidak terbaca. Gunakan pemilih syarat atau kosongkan.', rec.name))

    @api.model
    def _match(self, process, record):
        for rec in self.sudo().search([('process_id', '=', process.id)]):
            try:
                if record.sudo().filtered_domain(ast.literal_eval(rec.domain or '[]')):
                    return rec
            except (KeyError, ValueError):  # syarat memakai kolom yang tidak dimiliki dokumen ini
                continue
        return self.browse()


class SlaPolicy(models.Model):
    _name = 'clickerp.sla.policy'
    _description = 'Kebijakan SLA'
    _clear_cache_name = 'default'  # daftar proses yang diukur
    _inherit = ['mail.thread']
    _order = 'process_id, department_id, id'

    name = fields.Char('Nama Kebijakan', compute='_compute_name', store=True, readonly=False, tracking=True)
    process_id = fields.Many2one('clickerp.work.process', 'Proses', required=True, index=True, tracking=True)
    department_id = fields.Many2one('hr.department', 'Departemen', tracking=True, help='Kosong = semua departemen. Kebijakan departemen didahulukan.')
    company_id = fields.Many2one('res.company', 'Perusahaan', tracking=True, help='Kosong = semua perusahaan.')
    active = fields.Boolean('Aktif', default=True, tracking=True)
    version_ids = fields.One2many('clickerp.sla.policy.version', 'policy_id', 'Versi')
    current_version_id = fields.Many2one('clickerp.sla.policy.version', 'Versi Berlaku', compute='_compute_current')
    resolution_hours = fields.Float('Target Selesai (jam)', compute='_compute_current')
    response_hours = fields.Float('Target Respons (jam)', compute='_compute_current')

    _scope = models.UniqueIndex('(process_id, COALESCE(department_id, 0), COALESCE(company_id, 0)) WHERE active', 'Sudah ada kebijakan aktif untuk proses dan departemen ini.')

    @api.depends('process_id', 'department_id')
    def _compute_name(self):
        for rec in self:
            rec.name = ' · '.join(filter(None, [rec.process_id.name, rec.department_id.name])) or rec.name

    @api.depends('version_ids.state')
    def _compute_current(self):
        for rec in self:
            rec.current_version_id = rec.version_ids.filtered(lambda v: v.state == 'active')[:1]
            rec.resolution_hours = rec.current_version_id.resolution_seconds / 3600
            rec.response_hours = rec.current_version_id.response_seconds / 3600

    def write(self, vals):
        if {'process_id', 'department_id', 'company_id'} & set(vals) and any(v.state != 'draft' for v in self.version_ids):
            raise UserError(self.env._('Proses, departemen, dan perusahaan tidak bisa diubah setelah kebijakan berlaku. Arsipkan kebijakan ini lalu buat yang baru.'))
        return super().write(vals)

    def action_new_version(self):
        self.ensure_one()
        draft = self.version_ids.filtered(lambda v: v.state == 'draft')[:1]
        if not draft:
            draft = self.current_version_id.copy({}) if self.current_version_id else self.version_ids.create({'policy_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': draft._name, 'res_id': draft.id, 'view_mode': 'form'}

    @api.model
    def _version_for(self, process, company, department, at):
        """Kebijakan departemen (naik ke induknya) → umum; perusahaan tertentu didahulukan. Versinya yang berlaku pada `at`."""
        policies = self.sudo().search([('process_id', '=', process.id), ('company_id', 'in', (company.id, False))])
        node, order = department, []
        while node:
            order.append(node.id)
            node = node.parent_id
        for department_id in [*order, False]:
            for policy in policies.filtered(lambda p: p.department_id.id == department_id).sorted(lambda p: not p.company_id):
                version = policy.version_ids.filtered(
                    lambda v: v.state != 'draft' and v.effective_from <= at and (not v.effective_to or v.effective_to > at))[:1]
                if version:
                    return version
        return self.env['clickerp.sla.policy.version'].sudo()


class SlaPolicyVersion(models.Model):
    _name = 'clickerp.sla.policy.version'
    _description = 'Versi Kebijakan SLA'
    _clear_cache_name = 'default'  # daftar proses yang diukur
    _inherit = ['mail.thread']
    _order = 'policy_id, version desc'

    policy_id = fields.Many2one('clickerp.sla.policy', 'Kebijakan', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    version = fields.Integer('Versi', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draf'), ('active', 'Berlaku'), ('retired', 'Digantikan')], 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True)
    effective_from = fields.Datetime('Berlaku Mulai', copy=False, help='Kosong = saat diaktifkan. Tidak bisa berlaku mundur.')
    effective_to = fields.Datetime('Berlaku Sampai', readonly=True, copy=False)
    response_seconds = fields.Integer('Target Respons (detik)', default=4 * 3600)
    resolution_seconds = fields.Integer('Target Selesai (detik)', default=16 * 3600)
    effort_seconds = fields.Integer('Usaha Standar (detik)', default=3600)
    external_cap_seconds = fields.Integer('Batas Menunggu Luar (detik)', default=40 * 3600)
    reopen_window_seconds = fields.Integer('Jendela Buka Lagi (detik)', default=72 * 3600)
    response_hours = hours('response_seconds', 'Target Respons (jam kerja)', help='Batas waktu tanggapan pertama. Nol = tidak diukur.')
    resolution_hours = hours('resolution_seconds', 'Target Selesai (jam kerja)', help='Batas waktu aktif sampai selesai. Waktu menunggu tidak dihitung.')
    effort_hours = hours('effort_seconds', 'Usaha Standar (jam)', help='Perkiraan kerja untuk satu dokumen biasa. Dasar beban kerja dan produktivitas.')
    external_cap_hours = hours('external_cap_seconds', 'Batas Menunggu Pihak Luar (jam kerja)', help='Lewat dari ini, jeda ditandai macet. Nol = tanpa batas.')
    reopen_window_hours = hours('reopen_window_seconds', 'Jendela Buka Lagi (jam)', help='Dibuka lagi dalam jendela ini dihitung sebagai pekerjaan yang sama.')
    use_document_deadline = fields.Boolean('Ikuti Tenggat Dokumen', help='Bila dokumen punya tenggat, targetnya jam kerja dari mulai sampai tenggat itu.')
    warning_percent = fields.Integer('Peringatan pada (%)', default=80)
    escalation_percent = fields.Integer('Eskalasi pada (%)', default=100)
    escalation_user_id = fields.Many2one('res.users', 'Eskalasi ke', domain=[('share', '=', False)], help='Kosong = atasan pemegang tugas.')
    pause_external = fields.Boolean('Menunggu Pihak Luar', default=True)
    pause_approval = fields.Boolean('Menunggu Persetujuan', default=True)
    pause_handoff = fields.Boolean('Menunggu Bagian Lain', default=True)
    pause_system = fields.Boolean('Menunggu Sistem', default=True)
    stalled_action = fields.Selection([('notify', 'Beri tahu saja, jeda berlanjut'), ('resume', 'Jalankan lagi jamnya')], 'Bila Jeda Macet', default='notify', required=True)
    reopen_late_action = fields.Selection([('new_cycle', 'Hitung sebagai pekerjaan baru'), ('same', 'Tetap pekerjaan yang sama'), ('ignore', 'Tidak dihitung')],
                                          'Dibuka Lagi Setelah Jendela', default='new_cycle', required=True)
    activity_completion = fields.Boolean('Aktivitas Boleh Menyelesaikan', help='Hanya untuk proses yang hasilnya memang berupa aktivitas, bukan transaksi.')
    calendar_id = fields.Many2one('resource.calendar', 'Kalender Khusus', help='Kosong = mengikuti urutan karyawan, departemen, lalu perusahaan.')
    note = fields.Text('Alasan Perubahan')
    activated_by_id = fields.Many2one('res.users', 'Diaktifkan Oleh', readonly=True, copy=False)

    _version = models.Constraint('unique(policy_id, version)', 'Nomor versi harus unik.')
    _one_active = models.UniqueIndex("(policy_id) WHERE state = 'active'", 'Hanya satu versi yang boleh berlaku.')
    _positive = models.Constraint('CHECK(resolution_seconds > 0 AND response_seconds >= 0 AND effort_seconds > 0 AND external_cap_seconds >= 0 AND reopen_window_seconds >= 0)',
                                  'Target selesai dan usaha standar harus lebih dari nol.')
    _percent = models.Constraint('CHECK(warning_percent > 0 AND warning_percent <= escalation_percent)', 'Persen peringatan tidak boleh melebihi eskalasi.')

    @api.depends('policy_id.name', 'version')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.policy_id.name or ""} v{rec.version}'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            last = self.sudo().search([('policy_id', '=', vals.get('policy_id'))], order='version desc', limit=1)
            vals['version'] = last.version + 1
            if not is_internal(self.env):
                vals['state'] = 'draft'
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and ('state' in vals or any(v.state != 'draft' for v in self)):
            raise UserError(self.env._('Versi yang pernah berlaku tidak dapat diubah. Klik "Buat Versi Baru".'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if any(v.state != 'draft' for v in self):
            raise UserError(self.env._('Versi yang pernah berlaku tidak dapat dihapus.'))

    def action_activate(self):
        self.check_access('write')
        now = self.env['clickerp.work.hours']._now()
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Hanya draf yang bisa diaktifkan.'))
            if rec.effective_from and rec.effective_from > now:
                raise UserError(self.env._('Tanggal mulainya belum tiba. Aktifkan pada tanggal itu atau kosongkan "Berlaku Mulai".'))
            old = rec.policy_id.version_ids.filtered(lambda v: v.state == 'active')
            internal(old).write({'state': 'retired', 'effective_to': now})
            old.flush_recordset()
            internal(rec).write({'state': 'active', 'effective_from': now, 'activated_by_id': self.env.uid})
            rec.policy_id.message_post(body=self.env._('Versi %(v)s mulai berlaku. %(note)s', v=rec.version, note=rec.note or ''))
        return True

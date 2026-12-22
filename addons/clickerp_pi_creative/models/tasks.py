"""Orkestrator tugas lintas departemen (Workflow §4): peristiwa/keadaan bisnis → templat tugas → `project.task` yang idempoten.
Satu tugas terbuka per (objek asal, kode templat + kunci). Departemen = proyek."""
from odoo import api, fields, models

ASSIGNEES = [('owner', 'Pemilik/pelaksana rekaman'), ('creative_manager', 'Manajer Kreatif'), ('pricing_approver', 'Penyetuju Harga'),
             ('product_admin', 'Admin Produk'), ('technical', 'Verifikator Teknis'), ('requester', 'Pemohon')]
GROUPS = {'creative_manager': 'clickerp_pi_creative.group_pi_creative_manager', 'pricing_approver': 'clickerp_pi_core.group_pi_pricing_approver',
          'product_admin': 'clickerp_pi_core.group_pi_product_admin', 'technical': 'clickerp_pi_core.group_pi_technical'}


class TaskTemplate(models.Model):
    _name = 'pi.creative.task.template'
    _description = 'Templat Tugas Studio Kreatif'
    _order = 'sequence, code'

    code = fields.Char('Kode Peristiwa', required=True, help='Mis. creative.asset.retired. Satu tugas terbuka per rekaman dan kode.')
    name = fields.Char('Judul Tugas', required=True, help='Boleh memakai {name} (nama rekaman) dan {product} (nama produk).')
    description = fields.Text('Uraian', help='Isi tugas; boleh memakai {name} dan {product}.')
    project_id = fields.Many2one('project.project', 'Proyek (Departemen)', required=True)
    assignee_mode = fields.Selection(ASSIGNEES, 'Penanggung Jawab', default='owner', required=True,
                                     help='Siapa yang menerima tugas. Untuk peran/kelompok, sampai 3 orang pertama yang aktif.')
    deadline_days = fields.Integer('Tenggat (hari)', default=3)
    priority = fields.Selection([('0', 'Normal'), ('1', 'Penting')], 'Prioritas', default='0')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan')

    _code_unique = models.Constraint('unique(code, company_id)', 'Kode peristiwa ini sudah punya templat.')


class TaskOrchestrator(models.AbstractModel):
    _name = 'pi.creative.tasks'
    _description = 'Orkestrator Tugas Studio Kreatif'

    @api.model
    def create_for(self, code, record, owner=None, key='', product=None, requester=None):
        """Buat tugas dari templat `code` untuk `record`. Idempoten. Mengembalikan tugas (lama bila sudah ada) atau kosong bila templat nonaktif."""
        Task = self.env['project.task'].sudo()
        template = self.env['pi.creative.task.template'].sudo().search([('code', '=', code), '|', ('company_id', '=', False),
                                                                          ('company_id', '=', (record.company_id or self.env.company).id)], limit=1)
        if not template:
            return Task
        task_code = '%s:%s' % (code, key) if key else code
        existing = Task.search([('pi_origin_model', '=', record._name), ('pi_origin_id', '=', record.id), ('pi_task_code', '=', task_code),
                                ('state', 'not in', ['1_done', '1_canceled'])], limit=1)
        if existing:
            return existing
        fmt = {'name': record.display_name or '', 'product': (product.display_name if product else '')}
        users = self._assignees(template, record, owner, requester)
        deadline = fields.Date.add(fields.Date.context_today(self), days=template.deadline_days) if template.deadline_days else False
        return Task.create({
            'name': template.name.format_map(_Safe(fmt)), 'description': (template.description or '').format_map(_Safe(fmt)),
            'project_id': template.project_id.id, 'priority': template.priority, 'date_deadline': deadline,
            'user_ids': [(6, 0, users.ids)], 'pi_origin_model': record._name, 'pi_origin_id': record.id, 'pi_task_code': task_code,
            'company_id': (record.company_id or self.env.company).id})

    def _assignees(self, template, record, owner, requester):
        Users = self.env['res.users'].sudo()
        mode = template.assignee_mode
        if mode == 'owner':
            return (owner or Users).filtered(lambda u: u.active and not u.share)[:1]
        if mode == 'requester':
            return (requester or Users).filtered(lambda u: u.active and not u.share)[:1]
        group = self.env.ref(GROUPS[mode], raise_if_not_found=False)
        company = record.company_id or self.env.company
        return group.sudo().all_user_ids.filtered(lambda u: u.active and not u.share and company in u.company_ids)[:3] if group else Users


class _Safe(dict):
    def __missing__(self, key):
        return '{%s}' % key

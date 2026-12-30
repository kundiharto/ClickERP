"""Proyek instalasi dari pesanan penjualan: templat proyek bawaan Odoo, tertaut dua arah, dan kabar ke Keuangan saat berita acaranya masuk.

`sale_project` tidak menjadi dependensi: modul itu tidak selalu terpasang. Tautannya milik modul ini sendiri, jadi berlaku sama di keduanya."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command

from odoo.addons.clickerp_guide.navigation import settings_error

HANDOVER_CODE = 'install_handover'


class ResCompany(models.Model):
    _inherit = 'res.company'

    install_template_ids = fields.Many2many('project.project', 'clickerp_company_install_template_rel', 'company_id', 'project_id', 'Templat Proyek Instalasi',
                                            domain=[('is_template', '=', True)])
    install_billing_user_id = fields.Many2one('res.users', 'Penerima Kabar Berita Acara')

    def _install_templates(self):
        """Templat pilihan perusahaan ini; bila belum dipilih, templat bawaan Instalasi Alat."""
        self.ensure_one()
        chosen = self.sudo().install_template_ids or self.env.ref('clickerp_project.project_template_install', raise_if_not_found=False)
        return chosen.sudo().filtered(lambda p: p.active and p.is_template and p.company_id in (self.browse(), self)).sudo(self.env.su) if chosen else self.env['project.project']

    def _install_billing_users(self):
        """Yang dipilih di Pengaturan, lalu penanggung jawab dana masuk (clickerp_money_control), lalu semua staf penagihan."""
        self.ensure_one()
        company = self.sudo()

        def able(users):
            return users.filtered(lambda u: u.active and not u.share and company in u.company_ids)
        chosen = able(company.install_billing_user_id) or ('money_user_id' in company._fields and able(company.money_user_id))
        if chosen:
            return chosen
        staff = able(self.env.ref('account.group_account_invoice').sudo().all_user_ids)
        return staff.filtered(lambda u: not u.has_group('base.group_system')) or staff


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    install_template_ids = fields.Many2many(related='company_id.install_template_ids', readonly=False)
    install_billing_user_id = fields.Many2one(related='company_id.install_billing_user_id', readonly=False, domain="[('share', '=', False), ('company_ids', 'in', company_id)]")


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.task.mixin']   # mixin yang sama dipakai clickerp_roles; di sini supaya tugas penagihannya tetap ada tanpa modul itu

    install_project_id = fields.Many2one('project.project', 'Proyek Instalasi', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _task_end(self):
        return [('state', '=', 'sale'), ('invoice_status', '=', 'invoiced')], [('state', '=', 'cancel')]

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('install_project_id') for vals in vals_list):
            raise AccessError(self.env._('Proyek instalasi dibuat lewat tombol “Buat Proyek Instalasi”.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'install_project_id' in vals and not self.env.su:
            raise AccessError(self.env._('Proyek instalasi dibuat lewat tombol “Buat Proyek Instalasi”.'))
        return super().write(vals)

    def _install_values(self):
        """Isi awal proyeknya. Tenggat mengikuti janji kirim di zona waktu pengguna; tanpa janji kirim dibiarkan kosong."""
        self.ensure_one()
        values = {'name': self.env._('Instalasi %(order)s – %(customer)s', order=self.name, customer=self.partner_id.commercial_partner_id.name or self.partner_id.display_name),
                  'date_start': False, 'date': False}
        if self.commitment_date:
            values['date'] = fields.Datetime.context_timestamp(self, self.commitment_date).date()
            values['date_start'] = min(fields.Date.context_today(self), values['date'])
        return values

    def _create_install_project(self, template, values=None, roles=None):
        """Satu pesanan satu proyek. Pemanggilnya sudah memeriksa hak membaca pesanannya; proyeknya dibuat dengan hak pengguna sendiri."""
        self.ensure_one()
        self.env['project.project'].check_access('create')
        order = self.sudo()
        # Dua klik bersamaan: yang kedua menunggu di sini. Tautan disimpan di baris yang dikunci, jadi ia diulang dan menemukan proyek yang pertama.
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [self.id])
        order.invalidate_recordset(['install_project_id', 'state'])
        if order.install_project_id:
            return order.install_project_id.sudo(self.env.su)
        if order.state != 'sale':
            raise UserError(self.env._('Konfirmasi pesanannya dulu, lalu buat proyek instalasinya.'))
        values = {**order._install_values(), **(values or {}), 'partner_id': order.partner_id.id, 'company_id': order.company_id.id}
        if 'allow_billable' in template._fields:   # sale_project mengosongkan pelanggan proyek yang tidak ditandai bisa ditagih
            values['allow_billable'] = True
        project = template.sudo(self.env.su).action_create_from_template(values, roles)
        order.install_project_id = project
        order._message_log(body=self.env._('Proyek instalasi dibuat: %s', project.name), author_id=self.env.user.partner_id.id)
        return project

    def action_create_install_project(self):
        self.ensure_one()
        self.check_access('read')
        self.env['project.project'].check_access('create')
        if self.install_project_id:
            return self.action_open_install_project()
        if self.state != 'sale':
            raise UserError(self.env._('Konfirmasi pesanannya dulu, lalu buat proyek instalasinya.'))
        templates = (self.company_id or self.env.company)._install_templates()
        if not templates:
            raise settings_error(self.env, self.env._('Belum ada templat proyek instalasi. Pilih templatnya di Pengaturan ▸ Proyek ▸ Proyek Instalasi dari Pesanan.'),
                                 'project', 'install_project', self.env._('Buka Proyek Instalasi'))
        if len(templates) > 1:
            return {'type': 'ir.actions.act_window', 'name': self.env._('Buat Proyek Instalasi'), 'res_model': 'clickerp.install.project', 'views': [[False, 'form']], 'target': 'new',
                    'context': {'default_order_id': self.id}}
        self._create_install_project(templates)
        return self.action_open_install_project()

    def action_open_install_project(self):
        self.ensure_one()
        self.check_access('read')
        project = self.sudo().install_project_id.sudo(self.env.su)
        if not project:
            raise UserError(self.env._('Pesanan ini belum punya proyek instalasi.'))
        project.check_access('read')
        return project.action_view_tasks()


class Project(models.Model):
    _inherit = 'project.project'

    install_order_ids = fields.One2many('sale.order', 'install_project_id', 'Pesanan yang Dipasang', readonly=True, copy=False,
                                        groups='sales_team.group_sale_salesman,account.group_account_readonly,account.group_account_invoice')   # pengelola proyek belum tentu boleh membaca pesanan
    install_order_open = fields.Boolean(compute='_compute_install_order_open', help='Pesanannya boleh dibuka oleh pengguna ini.')
    install_handover_date = fields.Datetime('Berita Acara Diterima', readonly=True, copy=False)

    @api.depends('install_order_ids')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_install_order_open(self):
        for project in self:
            order = project.sudo().install_order_ids[:1].sudo(False)
            project.install_order_open = bool(order) and order.has_access('read')

    def action_open_install_order(self):
        self.ensure_one()
        self.check_access('read')
        order = self.sudo().install_order_ids[:1].sudo(self.env.su)
        if not order:
            raise UserError(self.env._('Proyek ini tidak dibuat dari pesanan.'))
        order.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'views': [[False, 'form']], 'name': order.display_name}


class ProjectTask(models.Model):
    _inherit = 'project.task'

    is_handover = fields.Boolean('Tugas Berita Acara', help='Saat berkas pertama diunggah di tugas ini, Keuangan mendapat satu tugas bahwa pelunasan pesanannya bisa ditagih.')
    handover_waiting = fields.Boolean(compute='_compute_handover_waiting', search='_search_handover_waiting')

    @api.depends('is_handover', 'project_id.install_handover_date', 'project_id.install_order_ids')
    def _compute_handover_waiting(self):
        for task in self:
            project = task.sudo().project_id
            task.handover_waiting = task.is_handover and bool(project.install_order_ids) and not project.install_handover_date

    def _search_handover_waiting(self, operator, value):
        if operator != 'in':
            return NotImplemented
        waiting = fields.Domain([('is_handover', '=', True), ('project_id.install_handover_date', '=', False), ('project_id', 'in', self._handover_projects())])
        return waiting if True in value else ~waiting

    def _handover_projects(self):
        return self.env['sale.order'].sudo().search([('install_project_id', '!=', False)]).install_project_id.ids

    def _handover_received(self):
        """Berkas pertama di tugas berita acara. Pengunggahnya bisa teknisi atau pelanggan, jadi kabarnya dibuat dengan sudo; isinya hanya nomor pesanan dan nama proyek."""
        for task in self.sudo().filtered(lambda t: t.is_handover and t.project_id and not t.has_template_ancestor):
            project = task.project_id
            order = project.install_order_ids[:1]
            if not order or project.is_template:
                continue
            self.env.cr.execute('SELECT id FROM project_project WHERE id = %s FOR UPDATE', [project.id])   # beberapa berkas diunggah bersamaan tetap satu tugas
            project.invalidate_recordset(['install_handover_date'])
            if project.install_handover_date:
                continue
            project.install_handover_date = fields.Datetime.now()
            if order.state != 'sale' or order.invoice_status == 'invoiced':
                task._message_log(body=self.env._('Berita acara diterima. Tidak ada lagi yang perlu ditagih untuk %s.', order.name))
                continue
            users = order.company_id._install_billing_users()
            self.env['clickerp.task.service'].sudo().create_task(
                order, self.env._('Tagih pelunasan %s: berita acaranya sudah masuk', order.name), users=users, code=HANDOVER_CODE,
                note=self.env._('Berita acara serah terima diunggah di proyek %s. Periksa pesanannya, lalu buat fakturnya.', project.name))
            task._message_log(body=self.env._('Berita acara diterima. Keuangan sudah diberi tugas menagih pelunasannya: %s.', ', '.join(users.mapped('name')) or self.env._('belum ada penerimanya')))


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _handover_tasks(self):
        """Tugas berita acara tempat berkas ini berada, dari tombol lampiran, kolom pesan, atau email balasan."""
        ids = {a.res_id for a in self.sudo() if a.res_model == 'project.task' and a.res_id and not a.res_field}
        return self.env['project.task'].sudo().browse(ids).exists().filtered('is_handover') if ids else self.env['project.task']

    @api.model_create_multi
    def create(self, vals_list):
        files = super().create(vals_list)
        files._handover_tasks()._handover_received()
        return files

    def write(self, vals):
        res = super().write(vals)
        if {'res_id', 'res_model'} & set(vals):
            self._handover_tasks()._handover_received()
        return res

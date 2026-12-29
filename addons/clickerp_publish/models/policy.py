"""Kebijakan ClickPublish per perusahaan: layanan, siapa boleh meminta, dan syarat produk siap tampil."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_creative.models.approval import MANAGER as CREATIVE_MANAGER
from odoo.addons.clickerp_pi_creative.models.photo import PHOTO_MODES
from odoo.addons.clickerp_pi_dossier.models.spec import category_chain

from ..lib import registry

WRITE_DENIED_MODELS.update({'clickerp.publish.policy', 'clickerp.publish.service', 'clickerp.publish.readiness.rule', 'clickerp.product.readiness', 'clickerp.product.readiness.mark', 'clickerp.service.request', 'clickerp.publish.plan'})
NEEDS = ('need_photo', 'need_spec', 'need_description', 'need_datasheet')


class PublishPolicy(models.Model):
    _name = 'clickerp.publish.policy'
    _description = 'Pengaturan ClickPublish'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    group_ids = fields.Many2many('res.groups', 'clickerp_publish_policy_group_rel', 'policy_id', 'group_id', 'Yang Boleh Meminta', tracking=True,
                                 help='Kosong berarti semua karyawan. Tiap layanan masih bisa dibatasi lagi di barisnya.')
    service_ids = fields.One2many('clickerp.publish.service', 'policy_id', 'Layanan')
    track_readiness = fields.Boolean('Hitung Kesiapan Produk', default=True, tracking=True)
    need_photo = fields.Boolean('Foto', default=True, tracking=True, help='Foto utama di data produk, atau foto di Pustaka Aset yang sudah disetujui.')
    need_spec = fields.Boolean('Angka Teknis Terverifikasi', default=True, tracking=True,
                               help='Semua spesifikasi inti kategorinya terisi dan sudah diverifikasi. Kategori tanpa spesifikasi inti cukup punya satu yang terverifikasi.')
    need_description = fields.Boolean('Deskripsi Penjualan', default=True, tracking=True)
    need_datasheet = fields.Boolean('Datasheet', default=False, tracking=True, help='Datasheet yang tertaut ke produk dan masih berlaku.')
    rule_ids = fields.One2many('clickerp.publish.readiness.rule', 'policy_id', 'Syarat per Kategori')
    photo_mode = fields.Selection(PHOTO_MODES, 'Foto Utama Produk', default='empty', required=True, tracking=True,
                                  help='Yang terjadi pada foto utama produk begitu aset Foto Produknya disetujui. “Isi bila masih kosong” tidak pernah mengganti foto yang dipasang orang, tetapi versi baru dari aset yang sama tetap menggantikan versi lamanya.')
    photo_waiting_count = fields.Integer('Produk Belum Berfoto', compute='_compute_photo_waiting_count', help='Produk tanpa foto utama yang fotonya sudah disetujui di Pustaka Aset.')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan ClickPublish perusahaan ini sudah ada.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Pengaturan ClickPublish')

    @api.model
    def _for(self, company):
        """Aturan perusahaan ini, lengkap dengan satu baris untuk setiap layanan yang dikenal kode."""
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})
        missing = [code for code in registry.SERVICES if code not in policy.service_ids.mapped('code')]
        if missing:
            order = list(registry.SERVICES)
            self.env['clickerp.publish.service'].sudo().create([
                {'policy_id': policy.id, 'code': code, 'days': registry.SERVICES[code].days, 'sequence': 10 * (order.index(code) + 1)} for code in missing])
            policy.invalidate_recordset(['service_ids'])
        return policy

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengaturan ClickPublish'), 'res_model': self._name, 'res_id': self._for(self.env.company).id,
                'view_mode': 'form', 'views': [(False, 'form')]}

    def _needs(self, category):
        """{syarat: wajib} untuk kategori ini. Aturan kategori terdekat ke atas yang dipakai, seutuhnya."""
        self.ensure_one()
        rules = {rule.categ_id.id: rule for rule in self.rule_ids}
        nearest = next((rules[cid] for cid in category_chain(category) if cid in rules), self)
        return {name: nearest[name] for name in NEEDS}

    def write(self, vals):
        res = super().write(vals)
        if {*NEEDS, 'track_readiness'} & set(vals):
            self._recount()
        return res

    def _recount(self):
        self.env['clickerp.product.readiness']._mark_company(self.company_id)

    # ------------------------------------------------------------------ foto utama produk
    def _compute_photo_waiting_count(self):
        for rec in self:
            rec.photo_waiting_count = len(self.env['product.template']._pi_photo_waiting(rec.company_id))

    def action_fill_photos(self):
        """Isi foto utama dari foto lama yang sudah disetujui. Hanya produk yang belum berfoto, dan hanya saat tombolnya ditekan."""
        self.ensure_one()
        self.check_access('write')
        if not self.env.user.has_group(CREATIVE_MANAGER):
            raise AccessError(self.env._('Hanya Manajer Kreatif yang dapat mengisi foto utama sekaligus.'))
        waiting = self.env['product.template']._pi_photo_waiting(self.company_id)
        filled, failed = waiting._pi_fill_photos(self.company_id)
        left, notes = len(waiting) - len(filled) - len(failed), [self.env._('%s produk sudah berfoto.', len(filled))]
        if failed:
            shown = [f'{product.name} ({reason})' for product, reason in list(failed.items())[:5]]
            notes.append(self.env._('%(n)s dilewati: %(p)s.', n=len(failed), p=', '.join(shown) + (', …' if len(failed) > 5 else '')))
        if left:
            notes.append(self.env._('%s masih menunggu. Klik sekali lagi untuk melanjutkan.', left))
        self.message_post(body=' '.join(notes))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if failed or left else 'success', 'sticky': bool(failed or left), 'message': ' '.join(notes), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class PublishService(models.Model):
    _name = 'clickerp.publish.service'
    _description = 'Layanan ClickPublish'
    _order = 'sequence, id'

    policy_id = fields.Many2one('clickerp.publish.policy', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    code = fields.Selection(lambda self: registry.choices(), 'Layanan', required=True, readonly=True)
    result = fields.Selection(registry.RESULTS, 'Hasilnya', compute='_compute_result')
    worker_group_id = fields.Many2one('res.groups', compute='_compute_result', compute_sudo=True)
    unfit = fields.Boolean('Tidak Lagi Berhak', compute='_compute_unfit', help='Orangnya nonaktif atau kehilangan perannya. Permintaan baru tidak dikirim kepadanya; manajernya yang dikabari.')
    sequence = fields.Integer(default=10)
    enabled = fields.Boolean('Aktif', default=True)
    group_ids = fields.Many2many('res.groups', 'clickerp_publish_service_group_rel', 'service_id', 'group_id', 'Hanya untuk Grup', help='Kosong mengikuti “Yang Boleh Meminta”.')
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', domain="[('share', '=', False), ('company_ids', 'in', company_id), ('all_group_ids', 'in', worker_group_id)]",
                              help='Langsung menjadi pelaksana permintaan baru. Hanya orang yang berperan mengerjakannya. Kosong: manajernya dikabari untuk menunjuk orang.')
    days = fields.Integer('Tenggat (hari)', default=7, required=True, help='Dipakai bila pemohon tidak menyebut tanggal.')

    _code_unique = models.Constraint('unique(policy_id, code)', 'Layanan ini sudah ada di pengaturan.')
    _days_range = models.Constraint('CHECK(days BETWEEN 1 AND 365)', 'Tenggatnya antara 1 dan 365 hari.')

    @api.depends('code')
    def _compute_result(self):
        for rec in self:
            rec.result = registry.SERVICES[rec.code].result if rec.code in registry.SERVICES else False
            rec.worker_group_id = self.env.ref(registry.WORKERS[rec.result]) if rec.result else False

    def _fits(self, user):
        """Orang ini bisa membuka dan mengerjakan hasil layanannya."""
        self.ensure_one()
        user = user.sudo()
        return user.active and not user.share and self.company_id in user.company_ids and bool(self.result) and user.has_group(registry.WORKERS[self.result])

    def _worker(self):
        self.ensure_one()
        return self.user_id if self.user_id and self._fits(self.user_id) else self.env['res.users']

    @api.depends('user_id', 'code')
    def _compute_unfit(self):
        for rec in self:
            rec.unfit = bool(rec.user_id) and not rec._worker()

    @api.depends('code')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = registry.SERVICES[rec.code].label if rec.code in registry.SERVICES else rec.code

    @api.constrains('user_id', 'policy_id')
    def _check_user(self):
        for rec in self.filtered('user_id'):
            if rec.company_id not in rec.user_id.company_ids:
                raise ValidationError(self.env._('%(u)s bukan karyawan %(c)s. Pilih orang lain.', u=rec.user_id.name, c=rec.company_id.name))
            if not rec._fits(rec.user_id):
                raise ValidationError(self.env._('%(u)s belum bisa mengerjakan %(s)s. Beri dulu peran %(g)s, atau pilih orang lain.', u=rec.user_id.name, s=rec.display_name, g=rec.worker_group_id.sudo().name))

    def write(self, vals):
        if {'code', 'policy_id'} & set(vals) and not self.env.su:
            raise AccessError(self.env._('Jenis layanannya ditentukan sistem. Matikan bila tidak dipakai.'))
        return super().write(vals)


class ReadinessRule(models.Model):
    _name = 'clickerp.publish.readiness.rule'
    _description = 'Syarat Kesiapan per Kategori'
    _order = 'categ_id'

    policy_id = fields.Many2one('clickerp.publish.policy', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    categ_id = fields.Many2one('product.category', 'Kategori', required=True, ondelete='cascade', help='Berlaku juga untuk kategori di bawahnya, kecuali yang punya barisnya sendiri.')
    need_photo = fields.Boolean('Foto', default=True)
    need_spec = fields.Boolean('Angka Teknis', default=True)
    need_description = fields.Boolean('Deskripsi', default=True)
    need_datasheet = fields.Boolean('Datasheet')

    _once = models.Constraint('unique(policy_id, categ_id)', 'Kategori ini sudah punya syarat. Ubah barisnya.')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.policy_id._recount()
        return records

    def write(self, vals):
        res = super().write(vals)
        self.policy_id._recount()
        return res

    def unlink(self):
        policies = self.policy_id
        res = super().unlink()
        policies._recount()
        return res

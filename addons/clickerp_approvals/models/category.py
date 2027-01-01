from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .adjust import EFFECTS, MODES

REQ = [('required', 'Wajib'), ('optional', 'Opsional'), ('no', 'Tidak Ada')]


class ApprovalCategory(models.Model):
    _name = 'clickerp.approval.category'
    _description = 'Kategori Persetujuan'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Kategori Persetujuan', required=True, translate=True)
    active = fields.Boolean('Aktif', default=True, tracking=True)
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

    manager_approval = fields.Boolean('Manajer Karyawan', tracking=True,
        help='Manajer pemilik permintaan otomatis menjadi approver wajib.')
    approver_ids = fields.One2many('clickerp.approval.category.approver', 'category_id', 'Approver')
    approval_minimum = fields.Integer('Persetujuan Minimum', default=1, required=True, tracking=True)
    sequential = fields.Boolean('Berurutan', tracking=True, help='Approver diminta satu per satu menurut urutannya. Mati = semua diminta sekaligus.')
    allow_delegation = fields.Boolean('Boleh Didelegasikan', tracking=True, help='Approver yang berhalangan boleh menunjuk pengganti untuk satu permintaan. Penunjukannya tercatat.')
    adjust_mode = fields.Selection(MODES, 'Penyetuju Boleh Mengubah', default='down', required=True, tracking=True,
        help='Penyetuju membetulkan angka atau jenisnya lalu langsung menyetujui. Yang diminta tetap tercatat, dan pemohon dikabari.')
    adjust_effect = fields.Selection(EFFECTS, 'Setelah Diubah', default='now', required=True, tracking=True)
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

    # ------------------------------------------------------------------ siapa yang memutuskan
    @api.model
    def _superiors(self, user, company):
        """Atasan `user` dari yang terdekat ke atas. Yang tidak bisa memutuskan (tanpa akun aktif, atau tanpa akses ke perusahaannya) dilewati."""
        user = user.sudo()
        employee = user.with_company(company).employee_id or user.employee_ids[:1] or self.env['hr.employee'].sudo().with_context(active_test=False).search(
            [('user_id', '=', user.id)], order='active desc, id desc', limit=1)      # yang sudah keluar masih tercatat atasannya
        found, seen = self.env['res.users'].sudo(), employee
        while employee.parent_id and employee.parent_id not in seen:
            employee = employee.parent_id
            seen |= employee
            boss = employee.user_id
            if employee.active and boss.active and not boss.share and boss != user and company in boss.company_ids:
                found |= boss
        return found

    def _approvers_for(self, owner, applicants, company):
        """Isian baris penyetuju: atasan pengaju (bila diatur), lalu daftar kategorinya. Penyetuju yang ikut mengajukan digantikan atasannya;
        tanpa atasan, ia memutuskan sendiri. Penyetuju yang akunnya sudah nonaktif juga digantikan atasannya. `applicants`: pemilik permintaan beserta pembuatnya."""
        self.ensure_one()
        rows, found = [], {}
        if self.manager_approval and owner:
            manager = self._superiors(owner, company)[:1]
            if manager:
                rows.append({'user_id': manager.id, 'required': True, 'sequence': 0})
        rows += [{'user_id': line.user_id.id, 'required': line.required, 'sequence': line.sequence} for line in self.approver_ids]
        for row in rows:
            user = self.env['res.users'].browse(row['user_id'])
            if user in applicants:
                above = self._superiors(user, company)
                row['user_id'] = ((above - applicants)[:1] or above[:1] or user).id
            elif not user.sudo().active:
                row['user_id'] = ((self._superiors(user, company) - applicants)[:1] or user).id
            same = found.setdefault(row['user_id'], row)
            same['required'] = same['required'] or row['required']
        return list(found.values())

    def _lacks_superior(self, owner, company):
        """Atasannya wajib menyetujui, tetapi belum tercatat atau sudah tidak aktif. Pimpinan yang memang tidak punya atasan tidak ikut ditahan."""
        employee = owner.sudo().with_company(company).employee_id
        return bool(self.manager_approval and employee and not employee.child_ids and not self._superiors(owner, company))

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

    # ------------------------------------------------------------------ riwayat
    def _post_history(self, lines):
        """Satu catatan di riwayat kategori. Yang sekarang ditunjuk sebagai penyetuju diberi tahu, kecuali pengubahnya sendiri."""
        if self.env.context.get('install_mode'):
            return
        body = lines[0] if len(lines) == 1 else Markup('%s<ul class="mb-0">%s</ul>') % (lines[0], Markup('').join(Markup('<li>%s</li>') % line for line in lines[1:]))
        for rec in self.sudo():
            users = rec.approver_ids.user_id.filtered('active') - self.env.user
            rec.message_post(body=body, author_id=self.env.user.partner_id.id, partner_ids=users.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _approver_labels(self):
        return {rec: {line.user_id: line.user_id.name + (self.env._(' (wajib)') if line.required else '') for line in rec.approver_ids} for rec in self.sudo()}

    def _log_approvers(self, before):
        for rec, after in self._approver_labels().items():
            old = before.get(rec, {})
            lines = [self.env._('Ditambah: %s', label) for user, label in after.items() if user not in old]
            lines += [self.env._('Dihapus: %s', label) for user, label in old.items() if user not in after]
            lines += [f'{old[user]} → {label}' for user, label in after.items() if user in old and old[user] != label]
            if lines:
                rec.with_env(self.env)._post_history([self.env._('Daftar penyetuju diubah'), *lines])

    @api.model_create_multi
    def create(self, vals_list):
        recs = super(ApprovalCategory, self.with_context(approver_history=False)).create(vals_list).with_env(self.env)
        recs._ensure_sequence()
        return recs

    def write(self, vals):
        if 'approver_ids' in vals:      # satu catatan untuk satu kali simpan
            before = self._approver_labels()
            res = super(ApprovalCategory, self.with_context(approver_history=False)).write(vals)
            self._log_approvers(before)
        else:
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

    # Baris yang diubah langsung, bukan lewat formulir kategorinya, tetap tercatat.
    def _logged(self):
        return self.env.context.get('approver_history', True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self._logged():
            return super().create(vals_list)
        categories = self.env['clickerp.approval.category'].browse({vals['category_id'] for vals in vals_list if vals.get('category_id')})
        before = categories._approver_labels()
        lines = super().create(vals_list)
        categories._log_approvers(before)
        return lines

    def write(self, vals):
        if not self._logged() or not {'user_id', 'required', 'category_id'} & set(vals):
            return super().write(vals)
        categories = self.category_id | self.category_id.browse(vals.get('category_id') or [])
        before = categories._approver_labels()
        result = super().write(vals)
        categories._log_approvers(before)
        return result

    def unlink(self):
        if not self._logged():
            return super().unlink()
        categories = self.category_id
        before = categories._approver_labels()
        result = super().unlink()
        categories._log_approvers(before)
        return result

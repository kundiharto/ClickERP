from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

STATUS = [('none', 'Belum Diajukan'), ('pending', 'Menunggu'), ('approved', 'Disetujui'), ('refused', 'Ditolak')]


class ApprovalGate(models.Model):
    _name = 'clickerp.approval.gate'
    _description = 'Gerbang Persetujuan Transaksi'
    _order = 'model_id'

    name = fields.Char(compute='_compute_name', store=True)
    model_id = fields.Many2one('ir.model', 'Transaksi', required=True, ondelete='cascade',
                               help='Transaksi yang aksi kuncinya diblokir sampai disetujui (mis. Konfirmasi Pembelian).')
    category_id = fields.Many2one('clickerp.approval.category', 'Kategori Persetujuan', required=True)
    min_amount = fields.Float('Nominal Minimum', help='Persetujuan wajib bila nominal rekaman ≥ nilai ini. 0 = selalu wajib.')
    amount_field = fields.Char('Field Nominal', default='amount_total', help='Kosongkan bila transaksi tak punya nominal.')
    active = fields.Boolean('Aktif', default=False, help='Dimatikan secara bawaan; aktifkan setelah approver kategori diisi.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    _unique_model = models.Constraint('unique(model_id, company_id)', 'Transaksi ini sudah punya gerbang untuk perusahaan tersebut.')

    @api.depends('model_id')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.model_id.name or ''

    @api.constrains('model_id', 'amount_field')
    def _check_amount_field(self):
        for rec in self:
            if rec.amount_field and rec.model_id.model in self.env and rec.amount_field not in self.env[rec.model_id.model]._fields:
                raise ValidationError(self.env._('Field nominal "%(f)s" tidak ada pada %(m)s.', f=rec.amount_field, m=rec.model_id.model))


class ApprovalMixin(models.AbstractModel):
    """Kunci aksi transaksi sampai disetujui lewat Persetujuan ClickERP.

    Pemakaian pada model: `_inherit = ['clickerp.approval.mixin']`, lalu panggil `self._approval_check()` di awal
    aksi yang harus dijaga. Aturan (aktif/nonaktif, kategori, nominal) diatur di Persetujuan ▸ Konfigurasi ▸ Gerbang.
    Hook `_clickerp_on_approval(request, state)` dipanggil saat permintaan selesai (disetujui/ditolak)."""
    _name = 'clickerp.approval.mixin'
    _description = 'Mixin Persetujuan Transaksi'

    approval_status = fields.Selection(STATUS, compute='_compute_approval_status', string='Status Persetujuan')

    def _approval_requests(self):
        self.ensure_one()
        return self.env['clickerp.approval.request'].sudo().search(
            [('res_model', '=', self._name), ('res_id', '=', self.id)], order='id desc')

    def _approval_state(self):
        """Status terkini tanpa cache: none/pending/approved/refused."""
        self.ensure_one()
        last = self._approval_requests()[:1]
        if not last:
            return 'none'
        return {'approved': 'approved', 'refused': 'refused'}.get(last.state, 'pending' if last.state in ('new', 'pending') else 'none')

    def _compute_approval_status(self):
        for rec in self:
            rec.approval_status = rec._approval_state() if rec.id else 'none'

    def _approval_gate(self):
        self.ensure_one()
        return self.env['clickerp.approval.gate'].sudo().search([
            ('model_id.model', '=', self._name), ('active', '=', True),
            '|', ('company_id', '=', False), ('company_id', '=', self.company_id.id if 'company_id' in self._fields else self.env.company.id)], limit=1)

    def _approval_amount(self, gate):
        self.ensure_one()
        return abs(float(self[gate.amount_field] or 0.0)) if gate.amount_field and gate.amount_field in self._fields else 0.0

    def _approval_required(self):
        self.ensure_one()
        gate = self._approval_gate()
        return bool(gate) and self._approval_amount(gate) >= gate.min_amount

    def _approval_check(self):
        """Panggil di awal aksi yang dijaga; UserError bila wajib tetapi belum disetujui."""
        for rec in self:
            if rec._approval_required() and rec._approval_state() != 'approved':
                gate = rec._approval_gate()
                raise UserError(self.env._(
                    '%(rec)s memerlukan persetujuan "%(cat)s" sebelum dilanjutkan. Gunakan Tindakan ▸ Minta Persetujuan.',
                    rec=rec.display_name, cat=gate.category_id.name))

    def action_request_approval(self):
        self.ensure_one()
        gate = self._approval_gate()
        if not gate:
            raise UserError(self.env._('Belum ada gerbang persetujuan aktif untuk transaksi ini (Persetujuan ▸ Konfigurasi ▸ Gerbang).'))
        state = self._approval_state()
        if state in ('pending', 'approved'):
            raise UserError(self.env._('Persetujuan sudah %s.', dict(STATUS)[state].lower()))
        cat = gate.category_id
        vals = {'category_id': cat.id, 'name': '%s — %s' % (self._description or self._name, self.display_name),
                'request_owner_id': self.env.uid, 'res_model': self._name, 'res_id': self.id}
        if cat.has_amount != 'no':
            vals['amount'] = self._approval_amount(gate)
        if cat.has_reference != 'no':
            vals['reference'] = self.display_name
        request = self.env['clickerp.approval.request'].create(vals)
        # lampiran transaksi ikut, supaya pemohon tidak mengunggah ulang dan penyetuju bisa membacanya
        for attachment in self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', self.id), ('res_field', '=', False)]):
            attachment.copy({'res_model': request._name, 'res_id': request.id})
        request.invalidate_recordset(['attachment_count'])
        request.action_confirm()
        self.message_post(body=self.env._('Persetujuan diminta: %s', request.name)) if hasattr(self, 'message_post') else None
        return {'type': 'ir.actions.act_window', 'res_model': request._name, 'res_id': request.id, 'view_mode': 'form'}

    def _clickerp_on_approval(self, request, state):
        if hasattr(self, 'message_post'):
            label = self.env._('disetujui') if state == 'approved' else self.env._('ditolak')
            self.message_post(body=self.env._('Permintaan persetujuan %(n)s %(s)s.', n=request.name, s=label))

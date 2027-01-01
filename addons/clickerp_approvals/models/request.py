from odoo import api, fields, models
from odoo.exceptions import AccessError, LockError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from .adjust import term

STATES = [('new', 'Baru'), ('pending', 'Terkirim'), ('approved', 'Disetujui'),
          ('refused', 'Ditolak'), ('cancel', 'Dibatalkan')]
APPROVER_STATUS = [('new', 'Baru'), ('pending', 'Untuk Disetujui'), ('approved', 'Disetujui'),
                   ('refused', 'Ditolak'), ('cancel', 'Dibatalkan')]
TODO = 'clickerp_approvals.mail_activity_data_approval'
# isi permintaan: hanya diubah pemiliknya (atau petugas), dan hanya sebelum dikirim
BUSINESS_FIELDS = {'name', 'category_id', 'request_owner_id', 'company_id', 'partner_id', 'date', 'date_start', 'date_end', 'quantity', 'amount',
                   'reference', 'location', 'reason', 'request_properties', 'product_line_ids', 'approver_ids'}
# isi yang berasal dari transaksinya, jadi tidak pernah diubah tangan
# yang boleh dibetulkan penyetuju selagi menunggu keputusannya, beserta aturan kategorinya: isian yang tidak ditampilkan kategorinya tidak bisa diubah diam-diam
ADJUST_RULES = {'amount': 'has_amount', 'quantity': 'has_quantity', 'date': 'has_date', 'date_start': 'has_period', 'date_end': 'has_period', 'location': 'has_location',
                'product_line_ids': 'has_item', 'request_properties': None}
ADJUST_FIELDS = set(ADJUST_RULES)
LINKED_FIELDS = {'name', 'category_id', 'request_owner_id', 'company_id', 'partner_id', 'amount', 'reference', 'product_line_ids', 'approver_ids'}


class DecisionLock(models.AbstractModel):
    """Kolom yang hanya ditulis sistem. Metode resmi memeriksa haknya dulu, lalu menulis dengan sudo; panggilan dari luar tidak pernah
    bersudo, dan tidak ada kunci konteks yang membukanya. `_system_fields`: {kolom: nilai awal yang boleh ikut terkirim formulir}."""
    _name = 'clickerp.approval.lock'
    _description = 'Kunci Keputusan Persetujuan'

    _system_fields = {}

    def _check_system_fields(self, vals_list, creating=False):
        if self.env.su:
            return
        for vals in vals_list:
            if any(name in vals and not (creating and vals[name] == initial) for name, initial in self._system_fields.items()):
                raise AccessError(self.env._('Status, keputusan, dan tautan persetujuan hanya diubah oleh sistem lewat tombolnya.'))

    @api.model
    def default_get(self, fields):
        """Nilai bawaan dari konteks atau yang disimpan pengguna tidak berlaku untuk kolom sistem, juga saat sistem yang membuat rekamannya."""
        names = set(self._system_fields)
        return {**super().default_get([f for f in fields if f not in names]),
                **{f: self._system_fields[f] for f in fields if f in names and self._fields[f].default}}

    @api.model_create_multi
    def create(self, vals_list):
        self._check_system_fields(vals_list, creating=True)
        return super().create(vals_list)

    def write(self, vals):
        self._check_system_fields([vals])
        return super().write(vals)


class ApprovalRequest(models.Model):
    _name = 'clickerp.approval.request'
    _description = 'Permintaan Persetujuan'
    _inherit = ['clickerp.approval.lock', 'clickerp.approval.adjust', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    # `approval_minimum` tidak punya nilai awal yang sah dari luar: selalu dihitung dari kategori
    _system_fields = {'state': 'new', 'forced': False, 'approval_minimum': None, 'rfq_id': False, 'res_model': False, 'res_id': False, 'record_snapshot': None,
                      'refuse_reason': False}

    name = fields.Char('Subjek Persetujuan', tracking=True)
    category_id = fields.Many2one('clickerp.approval.category', 'Kategori', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, required=True)
    request_owner_id = fields.Many2one('res.users', 'Pemilik Permintaan', required=True,
                                       default=lambda s: s.env.user, tracking=True,
                                       domain=[('share', '=', False)])
    state = fields.Selection(STATES, 'Status', default='new', tracking=True, copy=False, index=True, readonly=True)
    reason = fields.Html('Deskripsi')

    # field dinamis menurut kategori
    partner_id = fields.Many2one('res.partner', 'Kontak')
    date = fields.Datetime('Tanggal')
    date_start = fields.Datetime('Tanggal Mulai')
    date_end = fields.Datetime('Tanggal Selesai')
    quantity = fields.Float('Jumlah')
    amount = fields.Float('Nominal')
    reference = fields.Char('Referensi')
    location = fields.Char('Lokasi')
    product_line_ids = fields.One2many('clickerp.approval.product.line', 'request_id', 'Produk')
    request_properties = fields.Properties('Properti', definition='category_id.request_properties_definition', copy=True)

    has_date = fields.Selection(related='category_id.has_date', string='Aturan Tanggal')
    has_period = fields.Selection(related='category_id.has_period', string='Aturan Periode')
    has_item = fields.Selection(related='category_id.has_item', string='Aturan Barang')
    has_quantity = fields.Selection(related='category_id.has_quantity', string='Aturan Jumlah')
    has_amount = fields.Selection(related='category_id.has_amount', string='Aturan Nominal')
    has_reference = fields.Selection(related='category_id.has_reference', string='Aturan Referensi')
    has_partner = fields.Selection(related='category_id.has_partner', string='Aturan Kontak')
    has_location = fields.Selection(related='category_id.has_location', string='Aturan Lokasi')
    has_document = fields.Selection(related='category_id.has_document', string='Aturan Dokumen')

    approver_ids = fields.One2many('clickerp.approval.approver', 'request_id', 'Approver',
                                   compute='_compute_approver_ids', store=True, readonly=False)
    approval_minimum = fields.Integer('Persetujuan Minimum', compute='_compute_minimum', store=True)
    approver_count = fields.Integer(compute='_compute_approver_summary')
    approved_count = fields.Integer(compute='_compute_approver_summary')
    user_status = fields.Selection(APPROVER_STATUS, 'Status Saya', compute='_compute_user_status')
    can_approve = fields.Boolean(compute='_compute_user_status')
    can_delegate = fields.Boolean(compute='_compute_user_status')
    is_officer = fields.Boolean(compute='_compute_user_status')
    attachment_count = fields.Integer('Jumlah Dokumen', compute='_compute_attachment_count')
    forced = fields.Boolean('Disetujui Paksa', copy=False, readonly=True)
    refuse_reason = fields.Char('Alasan Ditolak', copy=False, readonly=True)
    rfq_id = fields.Many2one('purchase.order', 'RFQ', copy=False, readonly=True)
    res_model = fields.Char('Model Terkait', copy=False, index=True, readonly=True)
    res_id = fields.Many2oneReference('Rekaman Terkait', model_field='res_model', copy=False, readonly=True)
    record_snapshot = fields.Json('Isi Saat Diajukan', copy=False, readonly=True)   # diisi sistem; pembanding bila transaksinya diubah

    item_ids = fields.One2many('clickerp.approval.item', 'request_id', 'Yang Disetujui', copy=False)
    item_kind = fields.Char(compute='_compute_item_kind')
    item_hint = fields.Boolean(compute='_compute_item_kind')
    can_adjust = fields.Boolean(compute='_compute_can_adjust')

    # ------------------------------------------------------------------ compute
    @api.depends('category_id', 'request_owner_id')
    def _compute_approver_ids(self):
        for rec in self:
            if rec.state not in ('new', False) or not rec.category_id:
                continue
            rec.approver_ids = [(5, 0, 0), *((0, 0, vals) for vals in rec._category_approvers())]

    def _category_approvers(self):
        self.ensure_one()
        return self.category_id._approvers_for(self.request_owner_id, self._applicants(), self.company_id or self.env.company)

    def _applicants(self):
        """Pemilik permintaan dan pembuatnya. Mengatasnamakan orang lain tidak membuat pembuatnya boleh memutuskan."""
        self.ensure_one()
        return self.request_owner_id | (self.create_uid or self.env.user)

    @api.depends('category_id.approval_minimum')
    def _compute_minimum(self):
        for rec in self:
            if rec.state in ('new', False):
                rec.approval_minimum = rec.category_id.approval_minimum

    @api.depends('approver_ids.status')
    def _compute_approver_summary(self):
        for rec in self:
            rec.approver_count = len(rec.approver_ids)
            rec.approved_count = len(rec.approver_ids.filtered(lambda a: a.status == 'approved'))

    @api.depends_context('uid')
    @api.depends('approver_ids.status', 'approver_ids.user_id', 'state')
    def _compute_user_status(self):
        officer = self.env.user.has_group('clickerp_approvals.group_approval_user')
        for rec in self:
            mine = rec.approver_ids.filtered(lambda a: a.user_id == self.env.user)
            rec.user_status = mine[:1].status if mine else False
            rec.can_approve = bool(mine.filtered(lambda a: a.status == 'pending')) and rec.state == 'pending'
            rec.can_delegate = rec.can_approve and rec.category_id.allow_delegation
            rec.is_officer = officer

    def _compute_attachment_count(self):
        data = self.env['ir.attachment']._read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)], ['res_id'], ['__count'])
        counts = dict(data)
        for rec in self:
            rec.attachment_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------ disetujui dengan perubahan
    @api.depends('item_ids.kind', 'item_ids.hint')
    def _compute_item_kind(self):
        for rec in self:
            rec.item_kind, rec.item_hint = rec.item_ids[:1].kind or False, any(rec.item_ids.mapped('hint'))

    @api.depends_context('uid')
    @api.depends('approver_ids.status', 'state', 'category_id.adjust_mode', 'item_ids')
    def _compute_can_adjust(self):
        for rec in self:
            rec.can_adjust = rec.can_approve and rec.category_id.adjust_mode != 'no' and (not rec.res_model or bool(rec.item_ids))

    def _adjust_depends(self):
        return ['amount', 'quantity', 'date', 'date_start', 'date_end', 'location', 'request_properties', 'product_line_ids.product_id', 'product_line_ids.description',
                'product_line_ids.quantity', 'product_line_ids.uom_id', 'item_ids.ok_qty', 'item_ids.ok_price', 'item_ids.ok_date', 'item_ids.ok_amount', 'item_ids.keep']

    def _adjust_terms(self):
        self.ensure_one()
        _, env, category, out = self.env._, self.env, self.category_id, {}
        if self.res_model:
            for item in self.sudo().item_ids:
                out.update(item._terms())
            return out
        shown = lambda name: category[name] != 'no'
        if shown('has_amount'):
            out['amount'] = term(env, _('Nominal'), self.amount, 'amount', currency=self.company_id.currency_id)
        if shown('has_quantity'):
            out['quantity'] = term(env, _('Jumlah'), self.quantity, 'number')
        if shown('has_date'):
            out['date'] = term(env, _('Tanggal'), self.date, 'date')
        if shown('has_period'):
            out['date_start'], out['date_end'] = term(env, _('Mulai'), self.date_start, 'date'), term(env, _('Selesai'), self.date_end, 'date')
        if shown('has_location'):
            out['location'] = term(env, _('Lokasi'), (self.location or '').strip())
        if shown('has_item'):
            for line in self.product_line_ids:
                key = f'line{line._origin.id or line.id}'
                name = line.description or line.product_id.display_name or '-'
                base = line.product_id.uom_id or line.uom_id
                quantity = line.uom_id._compute_quantity(line.quantity, base, round=False) if line.uom_id and base and line.uom_id != base else line.quantity
                out[key] = term(env, _('Barang'), [line.product_id.id, line.description or ''], text=name)
                out[key + 'q'] = term(env, _('Jumlah %s', name), quantity, 'number', unit=base.name or '')
        values = self.request_properties or {}
        for definition in category.request_properties_definition or []:
            kind, label, value = definition['type'], definition.get('string') or definition['name'], values.get(definition['name'])
            if kind in ('separator', 'html', 'signature'):
                continue
            if kind in ('integer', 'float', 'monetary'):
                out['prop' + definition['name']] = term(env, label, value, 'number')
            else:
                value, text = self._adjust_property(definition, value)
                out['prop' + definition['name']] = term(env, label, value, text=text)
        return out

    def _adjust_property(self, definition, value):
        """(nilai yang bisa dibandingkan, tulisannya) satu isian tambahan."""
        if isinstance(value, models.BaseModel):
            return value.ids, ', '.join(value.sudo().mapped('display_name')) or '-'
        if definition['type'] == 'boolean':
            return bool(value), self.env._('ya') if value else self.env._('tidak')
        if definition['type'] == 'selection':
            return value, dict(definition.get('selection') or []).get(value) or '-'
        if definition['type'] == 'tags':
            names = {tag[0]: tag[1] for tag in definition.get('tags') or []}
            return list(value or []), ', '.join(names.get(tag, tag) for tag in value or []) or '-'
        return (value.isoformat() if hasattr(value, 'isoformat') else value), None if hasattr(value, 'isoformat') else str(value) if value else '-'

    def _adjust_names(self):
        self.ensure_one()
        category = self.sudo().category_id
        return {name for name, rule in ADJUST_RULES.items() if (category[rule] != 'no' if rule else category.request_properties_definition)}

    def _adjust_decider(self):
        self.ensure_one()
        return self.state == 'pending' and bool(self._my_lines(['pending']))

    def _adjust_mode(self):
        return self.sudo().category_id.adjust_mode

    def _adjust_effect(self):
        return self.sudo().category_id.adjust_effect

    def _adjust_owner(self):
        return self.sudo().request_owner_id.sudo(False)

    def _adjust_accept(self):
        self.sudo()._finish('approved')

    def _adjust_ask_again(self, mine):
        """Yang sudah menyetujui ditanya lagi bila sesudah itu nilainya naik atau jenisnya berganti. Nilai yang turun tetap tercakup keputusannya."""
        self.ensure_one()
        again = self.approver_ids.browse()
        for line in self.approver_ids.filtered(lambda a: a.status == 'approved') - mine:
            if line.approved_terms and any(change['move'] != 'down' for change in self._adjust_diff(line.approved_terms)):
                again |= line
        if not again:
            return
        again.write({'status': 'pending', 'asked_at': fields.Datetime.now()})
        names = ', '.join(again.user_id.mapped('name'))
        self.message_post(body=self.env._('Isinya diubah sesudah %s menyetujui, jadi keputusannya diminta lagi.', names))
        for line in again:
            self.activity_schedule(TODO, user_id=line.user_id.id, summary=self.env._('Tinjau lagi, isinya berubah: %s', self.name or self.category_id.name))

    def _adjust_apply(self, record):
        """Terapkan yang disetujui ke transaksinya, lalu catat isi barunya sebagai yang disetujui."""
        self.ensure_one()
        # Diperiksa sebelum diterapkan: isi baru dicatat sebagai yang disetujui, jadi pemasok, rekening, atau barang yang diganti sementara itu tidak boleh ikut lolos.
        since = record._approval_diff(self.record_snapshot, record._approval_content()) if self.record_snapshot and hasattr(record, '_approval_diff') else []
        if since:
            raise UserError(self.env._('%(rec)s berubah sejak diajukan: %(c)s. Tolak permintaan ini, lalu minta diajukan ulang.', rec=record.display_name, c='; '.join(since)))
        record._approval_adjust_apply(self)
        content = record._approval_content() if hasattr(record, '_approval_content') else None
        if content is not None and self.record_snapshot:
            kept = {name: value for name, value in self.record_snapshot.items() if name not in content}
            self.record_snapshot = record._approval_adjust_content(self, {**kept, **content})
        gate = record._approval_gate() if hasattr(record, '_approval_gate') else None
        if gate and self.category_id.has_amount != 'no':
            self.amount = record._approval_adjust_amount(self, gate)

    def _adjust_restore(self):
        """Kembali ke draf: isinya kembali seperti yang diminta, bukan seperti yang sempat diubah penyetuju."""
        for rec in self:
            asked = rec.adjust_asked or {}
            if asked and not rec.res_model and rec._adjust_diff():
                simple = ('amount', 'quantity', 'date', 'date_start', 'date_end', 'location')
                rec.write({name: fields.Datetime.to_datetime(asked[name]['value']) if name.startswith('date') and asked[name]['value'] else asked[name]['value']
                           for name in simple if name in asked})
                for line in rec.product_line_ids:
                    if f'line{line.id}' in asked:
                        product, description = asked[f'line{line.id}']['value']
                        line.product_id = product
                        base = line.product_id.uom_id or line.uom_id
                        line.write({'description': description, 'uom_id': base.id, 'quantity': asked[f'line{line.id}q']['value']})
            rec.write({'adjust_asked': False, 'adjust_waiting': False, 'adjust_accepted': False, 'adjust_note': False, 'adjust_by_id': False})

    # ------------------------------------------------------------------ CRUD
    @api.model
    def default_get(self, fields):
        # Penyetuju berasal dari kategori, bukan dari nilai bawaan yang dibawa klien.
        return super().default_get([f for f in fields if f != 'approver_ids'])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') and vals.get('category_id'):
                cat = self.env['clickerp.approval.category'].browse(vals['category_id'])
                if cat.automated_sequence:
                    cat._ensure_sequence()
                    vals['name'] = cat.sequence_id.sudo().next_by_id()
                else:
                    vals['name'] = cat.name
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and BUSINESS_FIELDS & set(vals):
            self._check_content_editable(linked=bool(LINKED_FIELDS & set(vals)), names=BUSINESS_FIELDS & set(vals))
        for rec in self:
            if rec.state not in ('new',) and ({'category_id', 'request_owner_id'} & set(vals)):
                raise UserError(self.env._('Kategori dan pemilik tidak dapat diubah setelah dikirim.'))
        result = super().write(vals)
        if not self.env.su and ADJUST_FIELDS & set(vals):
            self.filtered(lambda rec: rec.state == 'pending')._adjust_check()
        return result

    def unlink(self):
        if any(r.state == 'approved' for r in self):
            raise UserError(self.env._('Permintaan yang sudah disetujui tidak dapat dihapus, hanya diarsipkan.'))
        return super().unlink()

    def _check_content_editable(self, linked=True, names=None):
        """Isi, baris produk, dan penyetuju hanya disusun pemiliknya (atau petugas) sebelum dikirim, supaya yang diputuskan sama dengan yang diajukan.
        `linked`: perubahannya menyentuh bagian yang ditentukan transaksinya. `names`: isian yang diubah; yang boleh dibetulkan penyetuju dilewatkan
        selama keputusannya ditunggu."""
        if self.env.su:
            return
        officer = self.env.user.has_group('clickerp_approvals.group_approval_user')
        for rec in self:
            if names and names <= rec._adjust_names() and not rec.res_model and rec._adjust_open():
                continue
            if not officer and self.env.user not in rec.request_owner_id | rec.create_uid:
                raise AccessError(self.env._('Hanya pemilik permintaan yang dapat mengubahnya.'))
            if linked and rec.res_model:
                raise AccessError(self.env._('Isi dan penyetuju permintaan ini mengikuti transaksinya. Ubah transaksinya, lalu minta persetujuan lagi.'))
            if rec.state != 'new':
                raise UserError(self.env._('Permintaan yang sudah dikirim tidak dapat diubah. Klik “Batalkan”, lalu “Kembali ke Draft” untuk memperbaikinya.'))

    # ------------------------------------------------------------------ validasi
    def _check_ready(self):
        _ = self.env._
        for rec in self:
            cat = rec.category_id
            missing = []
            checks = [('has_date', rec.date, 'Tanggal'), ('has_item', rec.product_line_ids, 'Barang'),
                      ('has_quantity', rec.quantity, 'Jumlah'), ('has_amount', rec.amount, 'Nominal'),
                      ('has_reference', rec.reference, 'Referensi'), ('has_partner', rec.partner_id, 'Kontak'),
                      ('has_location', rec.location, 'Lokasi')]
            for fname, value, label in checks:
                if cat[fname] == 'required' and not value:
                    missing.append(label)
            if cat.has_period == 'required' and not (rec.date_start and rec.date_end):
                missing.append('Periode')
            if cat.has_document == 'required' and not rec.attachment_count:
                raise UserError(_('Operasi tidak valid: kategori "%s" mewajibkan sedikitnya satu dokumen terlampir.', cat.name))
            if cat.create_rfq and not rec.partner_id:
                missing.append('Kontak (pemasok untuk RFQ)')
            if missing:
                raise UserError(_('Lengkapi dulu isian wajib: %s.', ', '.join(missing)))
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise UserError(_('Tanggal selesai tidak boleh sebelum tanggal mulai.'))
            if not rec.approver_ids:
                raise UserError(_('Tambahkan setidaknya satu approver sebelum mengirim.'))

    def _check_approvers(self):
        """Daftar penyetuju yang disunting pengaju tetap memuat semua penyetuju dari kategorinya, dan pemiliknya tidak menyetujui permintaannya
        sendiri selama masih punya atasan. Permintaan yang penyetujunya disusun modulnya sendiri (diskon, harga, konten) tidak disentuh."""
        for rec in self.sudo().filtered(lambda r: not r.res_model or hasattr(self.env.get(r.res_model), '_approval_gate')):
            expected = {vals['user_id']: vals for vals in rec._category_approvers()}
            if rec.category_id._lacks_superior(rec.request_owner_id, rec.company_id):
                raise guide_error(self.env, self.env._('Atasan %s belum diisi atau akunnya sudah tidak aktif, padahal kategori ini wajib disetujui atasan. Isi di data karyawannya, lalu kirim lagi.',
                                           rec.request_owner_id.name),
                                  'hr.open_view_employee_list_my', self.env._('Buka Data Karyawan'))
            # draf lama: disusun sebelum atasannya tercatat, atau sebelum penyetujunya keluar
            rec.approver_ids.filtered(lambda a: a.user_id.id not in expected and (
                a.user_id in rec._applicants() & rec.category_id.approver_ids.user_id or not a.user_id.active)).unlink()
            gone = self.env['res.users'].sudo().browse(expected).filtered(lambda u: not u.active)
            if gone:
                raise guide_error(self.env, self.env._('%(who)s sudah tidak aktif dan belum ada penggantinya. Ganti di kategori persetujuan “%(category)s”, lalu kirim lagi.',
                                           who=', '.join(gone.mapped('name')), category=rec.category_id.name),
                                  'clickerp_approvals.action_category', self.env._('Buka Kategori Persetujuan'), res_id=rec.category_id.id, record=rec)
            lines = {line.user_id.id: line for line in rec.approver_ids}
            if rec.request_owner_id.id in lines and rec.request_owner_id.id not in expected:
                raise UserError(self.env._('Pemilik permintaan tidak dapat menyetujui permintaannya sendiri.'))
            missing = [vals for user, vals in expected.items() if user not in lines and user != rec.request_owner_id.id]
            for user, vals in expected.items():
                if user in lines and vals['required'] and not lines[user].required:
                    lines[user].required = True
            if missing:
                rec.approver_ids = [(0, 0, vals) for vals in missing]
                names = self.env['res.users'].sudo().browse([vals['user_id'] for vals in missing]).mapped('name')
                rec.message_post(body=self.env._('Penyetuju dari kategori ditambahkan kembali: %s.', ', '.join(names)))

    def _note_own_decision(self):
        """Catat di riwayat siapa yang memutuskan bila pengajunya sendiri penyetuju kategori ini."""
        for rec in self.sudo():
            applicants = rec._applicants()
            if rec.approver_ids.user_id & applicants & rec.category_id.approver_ids.user_id:
                names = ', '.join((rec.approver_ids.user_id & applicants).mapped('name'))
                rec.message_post(body=self.env._('%s memutuskan permintaannya sendiri karena tidak punya atasan yang bisa memutuskan.', names))
                continue
            for user in applicants & rec.category_id.approver_ids.user_id:
                above = rec.category_id._superiors(user, rec.company_id) & rec.approver_ids.user_id
                if above:
                    rec.message_post(body=self.env._('%(a)s mengajukan permintaan ini, jadi yang memutuskan atasannya: %(b)s.', a=user.name, b=above[:1].name))

    # ------------------------------------------------------------------ alur
    def _update_state(self):
        for rec in self:
            if rec.state != 'pending':
                continue
            lines = rec.approver_ids
            if lines.filtered(lambda a: a.status == 'refused'):
                rec._finish('refused')
                continue
            required_ok = all(a.status == 'approved' for a in lines if a.required)
            minimum = min(rec.approval_minimum, len(lines))
            if required_ok and len(lines.filtered(lambda a: a.status == 'approved')) >= minimum:
                if not rec._adjust_hold():
                    rec._finish('approved')
            else:
                rec._ask_next()

    def _ask_next(self):
        """Minta persetujuan. Kategori berurutan: hanya approver berikutnya; selain itu semua yang belum diminta."""
        self.ensure_one()
        waiting = self.approver_ids.filtered(lambda a: a.status == 'new').sorted(lambda a: (a.sequence, a.id))
        if self.category_id.sequential:
            waiting = self.approver_ids.browse() if self.approver_ids.filtered(lambda a: a.status == 'pending') else waiting[:1]
        waiting.write({'status': 'pending', 'asked_at': fields.Datetime.now()})
        for approver in waiting:
            self.activity_schedule(TODO, user_id=approver.user_id.id, summary=self.env._('Tinjau persetujuan: %s', self.name or self.category_id.name))

    def _finish(self, state):
        self.ensure_one()
        self.state = state
        self._clear_activities()
        record = self._linked_record()
        changed = state == 'approved' and self._adjust_diff()
        if changed and record is not None:
            self._adjust_apply(record)
        if record is not None and hasattr(record, '_clickerp_on_approval'):
            record._clickerp_on_approval(self, state)
        if state == 'approved':
            self._adjust_done() if changed else self.message_post(body=self.env._('Permintaan disetujui.'))
            self._on_approved()
        else:
            self.message_post(body=self.env._('Permintaan ditolak. Alasan: %s', self.refuse_reason) if self.refuse_reason else self.env._('Permintaan ditolak.'),
                              partner_ids=(self.request_owner_id - self.env.user).partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _supersede(self, note=None):
        """Tutup permintaan yang tidak berlaku lagi, biasanya karena isinya berubah dan diganti permintaan baru."""
        for rec in self.sudo():
            rec.approver_ids.write({'status': 'cancel'})
            rec._clear_activities()
            rec.state = 'cancel'
            rec.message_post(body=note or self.env._('Digantikan permintaan baru karena isi transaksinya berubah.'))

    def _linked_record(self):
        self.ensure_one()
        if self.res_model and self.res_id and self.res_model in self.env:
            rec = self.env[self.res_model].sudo().browse(self.res_id).exists()
            return rec or None
        return None

    def action_open_linked(self):
        self.ensure_one()
        rec = self._linked_record()
        if rec is None:
            raise UserError(self.env._('Permintaan ini tidak tertaut ke rekaman mana pun.'))
        return {'type': 'ir.actions.act_window', 'res_model': rec._name, 'res_id': rec.id, 'view_mode': 'form'}

    def _clear_activities(self):
        self.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO)).unlink()

    def _on_approved(self):
        self.ensure_one()
        if self.category_id.create_rfq and self.partner_id and not self.rfq_id:
            lines = [(0, 0, {
                'product_id': l.product_id.id, 'name': l.description or l.product_id.display_name,
                'product_qty': l.quantity, 'uom_id': (l.uom_id or l.product_id.uom_id).id,
            }) for l in self.product_line_ids if l.product_id and l.quantity]
            rfq = self.env['purchase.order'].sudo().create({
                'partner_id': self.partner_id.id, 'origin': self.name,
                'company_id': self.company_id.id, 'order_line': lines,
            })
            self.rfq_id = rfq
            self.message_post(body=self.env._('RFQ %s dibuat dari permintaan ini.', rfq.name))

    def action_confirm(self):
        """Kirim (Submit)."""
        for rec in self:
            if rec.state != 'new':
                raise UserError(self.env._('Hanya permintaan berstatus Baru yang dapat dikirim.'))
        self.check_access('write')
        self._check_ready()
        self._check_approvers()
        self._note_own_decision()
        self.mapped('approval_minimum')     # hanya dihitung selagi Baru; permintaan yang dibuat dan dikirim sekaligus belum sempat dihitung
        for rec in self.sudo():
            rec.approver_ids.write({'status': 'new', 'approved_terms': False})
            rec._adjust_freeze()
            rec.state = 'pending'
            rec._ask_next()
        return True

    def _lock_decision(self):
        """Dua penyetuju yang menekan tombol bersamaan diproses bergantian. Tanpa ini keduanya merasa masih menunggu yang lain."""
        try:
            self.sudo().lock_for_update()
        except LockError as error:
            raise UserError(self.env._('Permintaan ini sedang diputuskan orang lain. Muat ulang halamannya, lalu coba lagi.')) from error
        self.invalidate_recordset(['state'])
        self.approver_ids.invalidate_recordset(['status'])

    def _my_lines(self, status):
        self.ensure_one()
        return self.approver_ids.filtered(lambda a: a.user_id == self.env.user and a.status in status)

    def action_approve(self):
        self._lock_decision()
        for rec in self:
            if rec.state != 'pending':
                raise UserError(self.env._('Permintaan tidak sedang menunggu persetujuan.'))
            lines = rec._my_lines(['pending'])
            if not lines:
                raise UserError(self.env._('Anda bukan approver yang menunggu pada permintaan ini.'))
            rec._adjust_check(final=True)
            lines.sudo().write({'status': 'approved', 'approved_terms': rec._adjust_terms()})
            rec.sudo()._adjust_ask_again(lines)
            rec.with_context(approval_skip_activity=True).activity_feedback([TODO], user_id=self.env.uid)
            rec.sudo()._update_state()
        return True

    def action_refuse(self, reason=None):
        """Tolak dengan alasan. Tanpa alasan, jendela isiannya dibuka dan belum ada yang berubah."""
        for rec in self:
            if rec.state != 'pending':
                raise UserError(self.env._('Permintaan tidak sedang menunggu persetujuan.'))
            if not rec._my_lines(['pending']):
                raise UserError(self.env._('Anda bukan approver yang menunggu pada permintaan ini.'))
        reason = (reason or '').strip()
        asked = self.filtered(lambda r: not reason and not r._has_own_decision_note())
        if asked:
            if len(self) > 1:
                raise UserError(self.env._('Tulis alasan penolakannya, atau tolak satu per satu.'))
            return self.env['clickerp.approval.refuse'].create({'request_id': self.id})._open()
        self._lock_decision()
        for rec in self:
            rec.sudo().refuse_reason = reason or rec._linked_record().decision_note
            rec._my_lines(['pending']).sudo().write({'status': 'refused'})
            rec.sudo()._update_state()
        return True

    def _has_own_decision_note(self):
        """Dokumennya punya "Catatan Keputusan" sendiri dan menagihnya saat ditolak, jadi tidak ditanyakan dua kali."""
        self.ensure_one()
        record = self._linked_record()
        return record is not None and 'decision_note' in record._fields

    def action_withdraw(self):
        """Tarik keputusan sendiri; kembali ke Menunggu."""
        for rec in self:
            if rec.state not in ('pending', 'refused'):
                raise UserError(self.env._('Keputusan hanya dapat ditarik saat permintaan berjalan atau ditolak.'))
            lines = rec._my_lines(['approved', 'refused'])
            if not lines:
                raise UserError(self.env._('Anda belum mengambil keputusan pada permintaan ini.'))
            if rec.state == 'refused':
                rec.sudo().write({'state': 'pending', 'refuse_reason': False})
            lines.sudo().write({'status': 'pending', 'asked_at': fields.Datetime.now()})
            if rec.sudo().adjust_waiting:
                rec._adjust_close_activity()
                rec.sudo().adjust_waiting = False
            if rec.category_id.sequential:   # yang sesudahnya kembali menunggu giliran
                later = rec.sudo().approver_ids.filtered(lambda a: a.status == 'pending' and a not in lines and (a.sequence, a.id) > (lines[0].sequence, lines[0].id))
                later.write({'status': 'new'})
                rec.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO) and a.user_id in later.user_id).unlink()
            rec.sudo().activity_schedule(TODO, user_id=self.env.uid,
                                         summary=self.env._('Tinjau persetujuan: %s', rec.name or ''))
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state not in ('pending', 'approved', 'refused'):
                raise UserError(self.env._('Hanya permintaan yang sudah dikirim yang dapat dibatalkan.'))
            if rec.state == 'approved' and rec.rfq_id and rec.rfq_id.state not in ('draft', 'cancel'):
                raise UserError(self.env._('RFQ sudah diproses; batalkan RFQ lebih dulu.'))
            if rec.request_owner_id != self.env.user and not rec.is_officer:
                raise AccessError(self.env._('Hanya pemilik atau petugas yang dapat membatalkan.'))
            rec.sudo().approver_ids.write({'status': 'cancel'})
            rec._adjust_close_activity()
            rec.sudo()._clear_activities()
            rec.sudo().write({'state': 'cancel', 'adjust_waiting': False})
        return True

    def action_draft(self):
        for rec in self:
            if rec.state not in ('cancel', 'refused'):
                raise UserError(self.env._('Hanya permintaan dibatalkan atau ditolak yang dapat dikembalikan ke draf.'))
            rec.sudo().approver_ids.write({'status': 'new', 'approved_terms': False})
            rec.sudo()._adjust_restore()
            rec.sudo().write({'state': 'new', 'forced': False, 'refuse_reason': False})
        return True

    def action_force_approve(self):
        if not self.env.user.has_group('clickerp_approvals.group_approval_user'):
            raise AccessError(self.env._('Hanya petugas persetujuan yang dapat memaksa persetujuan.'))
        self._lock_decision()
        for rec in self:
            if rec.state != 'pending':
                raise UserError(self.env._('Hanya permintaan berstatus Terkirim yang dapat disetujui paksa.'))
            above = self.env['clickerp.approval.category']._superiors(self.env.user, rec.company_id) if self.env.user in rec._applicants() else None
            if above:
                raise UserError(self.env._('Permintaan Anda sendiri diputuskan atasan Anda, %s, jadi tidak bisa disetujui paksa.', above[:1].name))
            if rec._adjust_diff():
                raise UserError(self.env._('Isinya sudah diubah penyetuju, jadi tidak bisa disetujui paksa. Minta penyetuju yang mengubahnya memutuskan.'))
            rec.sudo().forced = True
            rec.sudo().approver_ids.filtered(lambda a: a.status == 'pending').write({'status': 'approved'})
            rec.sudo()._finish('approved')
            rec.message_post(body=self.env._('Disetujui paksa oleh %s.', self.env.user.name))
        return True

    def action_open_attachments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Dokumen'), 'res_model': 'ir.attachment',
            'view_mode': 'list,form',
            'domain': [('res_model', '=', self._name), ('res_id', '=', self.id)],
            'context': {'default_res_model': self._name, 'default_res_id': self.id},
        }


class ApprovalApprover(models.Model):
    _name = 'clickerp.approval.approver'
    _description = 'Approver Permintaan'
    _inherit = ['clickerp.approval.lock']
    _order = 'sequence, id'

    _system_fields = {'status': 'new', 'delegated_by_id': False, 'asked_at': False, 'approved_terms': None}

    request_id = fields.Many2one('clickerp.approval.request', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    user_id = fields.Many2one('res.users', 'Pengguna', required=True, domain=[('share', '=', False)])
    status = fields.Selection(APPROVER_STATUS, 'Status', default='new', required=True, readonly=True)
    required = fields.Boolean('Wajib')
    delegated_by_id = fields.Many2one('res.users', 'Mewakili', readonly=True, copy=False)
    asked_at = fields.Datetime('Diminta Sejak', readonly=True, copy=False, help='Saat permintaan ini mulai menunggu keputusan penyetuju ini.')
    approved_terms = fields.Json(readonly=True, copy=False, groups='base.group_system')      # isi yang ia setujui, pembanding bila penyetuju lain mengubahnya sesudah itu
    company_id = fields.Many2one(related='request_id.company_id', store=True)

    _unique_user = models.Constraint('unique(request_id, user_id)', 'Pengguna ini sudah menjadi approver permintaan.')

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.request_id._check_content_editable()
        lines._check_not_self()
        return lines

    def write(self, vals):
        self.request_id._check_content_editable()
        if 'request_id' in vals and not self.env.su:
            raise AccessError(self.env._('Penyetuju tidak dapat dipindahkan ke permintaan lain.'))
        res = super().write(vals)
        if 'user_id' in vals:
            self._check_not_self()
        return res

    def unlink(self):
        self.request_id._check_content_editable()
        return super().unlink()

    def _check_not_self(self):
        """Pengaju tidak menambahkan dirinya sendiri; yang sudah ditunjuk kategorinya tetap boleh."""
        if self.env.su:
            return
        officer = self.env.user.has_group('clickerp_approvals.group_approval_user')
        for line in self:
            request = line.request_id
            if line.user_id in (request.request_owner_id if officer else request.request_owner_id | self.env.user) \
                    and line.user_id.id not in [vals['user_id'] for vals in request.sudo()._category_approvers()]:
                raise UserError(self.env._('Pemilik permintaan tidak dapat menyetujui permintaannya sendiri.'))


class ApprovalDelegate(models.TransientModel):
    _name = 'clickerp.approval.delegate'
    _description = 'Delegasikan Persetujuan'

    request_id = fields.Many2one('clickerp.approval.request', 'Permintaan', required=True, readonly=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', 'Pengganti', required=True, domain=[('share', '=', False)])
    reason = fields.Char('Alasan', required=True)

    def action_delegate(self):
        self.ensure_one()
        request, _ = self.request_id, self.env._
        request.check_access('read')
        line = request._my_lines(['pending'])[:1]
        if request.state != 'pending' or not line:
            raise UserError(_('Anda bukan approver yang menunggu pada permintaan ini.'))
        if not request.category_id.allow_delegation:
            raise UserError(_('Kategori ini tidak mengizinkan delegasi.'))
        if self.user_id.share or not self.user_id.active or request.company_id not in self.user_id.company_ids:
            raise UserError(_('Pilih pengguna internal aktif di perusahaan yang sama.'))
        if self.user_id in request.sudo()._applicants():
            raise UserError(_('Pemilik permintaan tidak dapat menyetujui permintaannya sendiri.'))
        if self.user_id in request.sudo().approver_ids.user_id:
            raise UserError(_('%s sudah menjadi approver permintaan ini.', self.user_id.name))
        line.sudo().write({'user_id': self.user_id.id, 'delegated_by_id': line.sudo().delegated_by_id.id or self.env.uid, 'asked_at': fields.Datetime.now()})
        todo = self.env.ref(TODO)
        request.sudo().activity_ids.filtered(lambda a: a.activity_type_id == todo and a.user_id == self.env.user).unlink()
        request.sudo().activity_schedule(TODO, user_id=self.user_id.id, summary=_('Tinjau persetujuan: %s', request.name or ''))
        request.sudo().message_post(body=_('%(a)s mendelegasikan persetujuan kepada %(b)s. Alasan: %(r)s', a=self.env.user.name, b=self.user_id.name, r=self.reason))
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.approval.request', 'view_mode': 'list,form', 'name': _('Persetujuan untuk Ditinjau'),
                'context': {'search_default_to_review': 1}}


class ApprovalRefuse(models.TransientModel):
    _name = 'clickerp.approval.refuse'
    _description = 'Tolak Permintaan'

    request_id = fields.Many2one('clickerp.approval.request', 'Permintaan', required=True, readonly=True, ondelete='cascade')
    choice = fields.Selection([('incomplete', 'Data atau lampiran belum lengkap'), ('amount', 'Nominalnya perlu ditinjau'),
                               ('later', 'Belum diperlukan sekarang'), ('duplicate', 'Sudah pernah diajukan')], 'Alasan')
    note = fields.Char('Keterangan')

    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tolak Permintaan'), 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_refuse(self):
        self.ensure_one()
        choice = dict(self._fields['choice']._description_selection(self.env)).get(self.choice)
        reason = '. '.join(filter(None, [choice, (self.note or '').strip()]))
        if not reason:
            raise UserError(self.env._('Pilih alasannya, atau tulis di Keterangan.'))
        self.request_id.action_refuse(reason)
        return {'type': 'ir.actions.act_window_close'}


class ApprovalProductLine(models.Model):
    _name = 'clickerp.approval.product.line'
    _description = 'Baris Produk Permintaan'

    request_id = fields.Many2one('clickerp.approval.request', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Produk')
    description = fields.Char('Deskripsi', compute='_compute_description', store=True, readonly=False)
    quantity = fields.Float('Kuantitas', default=1.0)
    uom_id = fields.Many2one('uom.uom', 'Satuan', compute='_compute_uom', store=True, readonly=False)

    @api.depends('product_id')
    def _compute_description(self):
        for rec in self:
            if rec.product_id:
                rec.description = rec.product_id.display_name

    @api.depends('product_id')
    def _compute_uom(self):
        for rec in self:
            rec.uom_id = rec.product_id.uom_id

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.request_id._check_content_editable()
        return lines

    def write(self, vals):
        adjusting = set(vals) <= {'product_id', 'description', 'quantity', 'uom_id'}
        self.request_id._check_content_editable(names={'product_line_ids'} if adjusting else None)
        if not self.env.su and vals.get('quantity', 0) < 0:
            raise UserError(self.env._('Jumlahnya tidak boleh negatif.'))
        res = super().write(vals)
        if 'request_id' in vals:   # juga permintaan tujuannya
            self.request_id._check_content_editable()
        if not self.env.su:
            self.request_id.filtered(lambda request: request.state == 'pending')._adjust_check()
        return res

    def unlink(self):
        self.request_id._check_content_editable()
        return super().unlink()


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def _action_done(self, feedback=False, attachment_ids=None):
        """Menandai aktivitas "Persetujuan" selesai oleh approver = menyetujui permintaan."""
        if not self.env.context.get('approval_skip_activity'):
            approval_type = self.env.ref('clickerp_approvals.mail_activity_data_approval', raise_if_not_found=False)
            for act in self.filtered(lambda a: a.activity_type_id == approval_type
                                     and a.res_model == 'clickerp.approval.request' and not a.date_done):
                req = self.env['clickerp.approval.request'].browse(act.res_id)
                if req.state == 'pending' and req._my_lines(['pending']):
                    req.with_context(approval_skip_activity=True).action_approve()
        return super()._action_done(feedback=feedback, attachment_ids=attachment_ids)

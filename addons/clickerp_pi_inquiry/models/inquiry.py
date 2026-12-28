from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .lost import EMPTY

ORIGINS = [('customer', 'Pelanggan'), ('internal', 'Internal')]
PURPOSES = [('price_check', 'Cek harga/ketersediaan terbaru'), ('product_exploration', 'Eksplorasi produk baru / riset pasar'),
            ('content_info', 'Kebutuhan informasi pemasaran/konten'), ('internal_procurement', 'Pengadaan untuk kebutuhan internal')]
STATES = [('new', 'Baru'), ('analyzing', 'Menganalisis'), ('matched', 'Produk Cocok'), ('sourcing', 'Mencari Sumber'),
          ('quoted', 'Sudah Ditawarkan'), ('won', 'Menang'), ('lost', 'Kalah'), ('unfulfillable', 'Tidak Bisa Dipenuhi'),
          ('cancelled', 'Dibatalkan')]
CLOSED = ('won', 'lost', 'cancelled')
SALES = 'clickerp_pi_core.group_pi_sales'


class InquiryChannel(models.Model):
    _name = 'pi.inquiry.channel'
    _description = 'Kanal Inquiry'
    _order = 'sequence, id'

    name = fields.Char('Kanal', required=True, translate=True)
    code = fields.Char('Kode', required=True)
    connector = fields.Selection([('none', 'Dicatat manual'), ('email_alias', 'Email masuk'), ('web_form', 'Formulir web'), ('api', 'API')],
                                 'Cara Masuk', default='none', required=True,
                                 help='Kanal baru cukup ditambahkan di sini; konektor otomatis dibuat terpisah.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('unique(code)', 'Kode kanal harus unik.')


class Inquiry(models.Model):
    _name = 'pi.inquiry'
    _description = 'Inquiry Produk'
    _inherit = ['pi.owner.mixin', 'mail.thread', 'mail.activity.mixin', 'clickerp.smartfill.mixin', 'clickerp.lost.mixin']
    _order = 'id desc'

    # Zero-Friction (docs/STANDAR_ZERO_FRICTION.md): penanda saja — tidak mengubah aturan bisnis
    _zf_ui_tier = {
        'origin': 'primary', 'partner_id': 'primary', 'customer_name': 'primary', 'requester_id': 'primary', 'purpose_kind': 'primary',
        'purpose_text': 'primary', 'email_from': 'secondary', 'phone': 'secondary', 'channel_id': 'secondary', 'priority': 'secondary',
        'deadline': 'secondary', 'budget': 'secondary', 'location': 'secondary', 'contact_id': 'advanced', 'channel_ref': 'advanced',
        'department_id': 'advanced', 'owner_id': 'advanced', 'lead_id': 'advanced'}
    _zf_derived = {'lead_id': 'dibuat otomatis dari pelanggan (create)', 'requester_id': 'pengguna saat ini', 'department_id': 'departemen pemohon',
                   'partner_id': 'lead / pencocokan anti-duplikat', 'owner_id': 'pengguna saat ini'}
    _zf_draft_required = {'asal Pelanggan': ['customer_name'], 'asal Internal': ['purpose_kind', 'purpose_text']}
    _zf_preset_fields = ['purpose_kind', 'channel_id', 'priority', 'location', 'department_id']

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru')
    origin = fields.Selection(ORIGINS, 'Asal', required=True, default='customer', tracking=True,
                              help='Internal = tanpa pelanggan (mis. cek harga); tidak pernah menghasilkan penawaran pelanggan.')
    state = fields.Selection(STATES, 'Status', default='new', required=True, readonly=True, copy=False, tracking=True, index=True)
    lead_id = fields.Many2one('crm.lead', 'Lead / Peluang', ondelete='restrict', index=True, copy=False,
                              help='Untuk inquiry pelanggan. Bila kosong, sistem membuat lead otomatis.')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', tracking=True, index=True)
    contact_id = fields.Many2one('res.partner', 'Kontak Orang', domain="[('parent_id', '=', partner_id)]")
    customer_name = fields.Char('Nama Pelanggan Baru', help='Isi bila pelanggan belum ada di daftar kontak.')
    email_from = fields.Char('Email')
    phone = fields.Char('Telepon')
    requester_id = fields.Many2one('res.users', 'Pemohon', domain=[('share', '=', False)],
                                   help='Wajib untuk inquiry internal.')
    department_id = fields.Many2one('hr.department', 'Departemen')
    purpose_kind = fields.Selection(PURPOSES, 'Tujuan')
    purpose_text = fields.Text('Uraian Tujuan')
    channel_id = fields.Many2one('pi.inquiry.channel', 'Kanal', ondelete='restrict')
    channel_ref = fields.Char('Referensi Pesan', help='Mis. nomor WhatsApp, subjek email, atau tautan pesan asli.')
    priority = fields.Selection([('0', 'Normal'), ('1', 'Tinggi'), ('2', 'Mendesak')], 'Prioritas', default='0')
    owner_id = fields.Many2one('res.users', 'PIC', default=lambda s: s.env.user, domain=[('share', '=', False)], tracking=True)
    deadline = fields.Date('Tenggat')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id, required=True)
    budget = fields.Monetary('Anggaran')
    location = fields.Char('Lokasi Kebutuhan')
    note = fields.Text('Catatan')
    lost_reason = fields.Char('Alasan Kalah/Batal')
    state_before_won = fields.Selection(STATES, 'Status Sebelum Menang', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    line_ids = fields.One2many('pi.inquiry.line', 'inquiry_id', 'Kebutuhan', copy=True)
    line_count = fields.Integer(compute='_compute_counts')
    ready_count = fields.Integer('Baris Siap', compute='_compute_counts')
    sale_order_ids = fields.Many2many('sale.order', compute='_compute_orders', compute_sudo=True, string='Penawaran')
    sale_order_count = fields.Integer(compute='_compute_orders', compute_sudo=True)
    similar_count = fields.Integer(compute='_compute_similar')

    @api.depends('line_ids.match_status')
    def _compute_counts(self):
        for rec in self:
            rec.line_count = len(rec.line_ids)
            rec.ready_count = len(rec.line_ids.filtered(lambda l: l.match_status == 'ready'))

    @api.depends('line_ids.sale_line_id')
    def _compute_orders(self):
        for rec in self:
            orders = rec.line_ids.sale_line_id.order_id
            rec.sale_order_ids = orders
            rec.sale_order_count = len(orders)

    @api.depends('partner_id', 'state', 'origin')
    def _compute_similar(self):
        for rec in self:
            domain = [('id', '!=', rec._origin.id), ('state', 'not in', CLOSED), ('partner_id', '=', rec.partner_id.id)]
            rec.similar_count = self.search_count(domain) if rec.partner_id else 0

    # ------------------------------------------------------------------ aturan asal
    @api.constrains('origin', 'lead_id', 'partner_id', 'requester_id', 'department_id', 'purpose_kind', 'purpose_text')
    def _check_origin(self):
        for rec in self:
            if rec.origin == 'internal':
                if rec.lead_id or rec.partner_id:
                    raise ValidationError(self.env._('Inquiry internal tidak boleh punya pelanggan atau lead. Buat inquiry asal Pelanggan.'))
                missing = [label for value, label in ((rec.requester_id, 'Pemohon'), (rec.department_id, 'Departemen'),
                                                      (rec.purpose_kind, 'Tujuan'), ((rec.purpose_text or '').strip(), 'Uraian Tujuan'))
                           if not value]
                if missing:
                    raise ValidationError(self.env._('Inquiry internal wajib mengisi: %s.', ', '.join(missing)))
            elif not rec.lead_id:
                raise ValidationError(self.env._('Inquiry pelanggan harus terhubung ke lead.'))

    def _check_customer_rights(self):
        if not (self.env.su or self.env.user.has_group(SALES)):
            raise AccessError(self.env._('Inquiry pelanggan hanya dapat dibuat oleh peran Penjualan & Pemasaran. '
                                         'Pilih asal "Internal" bila ini kebutuhan internal.'))

    @api.model_create_multi
    def create(self, vals_list):
        from_lead, notes = [], []
        for vals in vals_list:
            origin = vals.get('origin') or self.default_get(['origin']).get('origin')
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].sudo().next_by_code('pi.inquiry') or 'Baru'
            vals.pop('state', None)
            if origin == 'customer':
                self._check_customer_rights()
                if vals.get('lead_id'):
                    for name, value in self.env['crm.lead'].browse(vals['lead_id'])._pi_inquiry_defaults().items():
                        if not vals.get(name):
                            vals[name] = value
                    if vals.get('partner_id'):
                        vals.pop('customer_name', None)
                from_lead.append(vals.get('lead_id'))
                notes.append(False if vals.get('lead_id') else self._ensure_lead(vals))
            else:
                from_lead.append(False)
                notes.append(False)
                vals.setdefault('requester_id', self.env.uid)
                if not vals.get('department_id'):
                    user = self.env['res.users'].browse(vals['requester_id'])
                    vals['department_id'] = user.sudo().employee_id.department_id.id or False
        records = super().create(vals_list)
        for record, note in zip(records, notes):
            if note:
                record.message_post(body=note)
        for record, lead_id in zip(records, from_lead):
            if lead_id:
                self.env['clickerp.smartfill.service'].copy_attachments(self.env['crm.lead'].browse(lead_id), record)
        if not self.env.su:   # "pemakaian terakhir" untuk Terapkan Preset; gagal diam-diam tidak boleh mengganggu pembuatan
            for vals in vals_list[:1]:
                try:
                    with self.env.cr.savepoint():
                        self.env['clickerp.smartfill.preset'].remember(self._name, vals)
                except Exception:  # noqa: BLE001
                    pass
        return records

    @api.onchange('lead_id')
    def _onchange_lead_carry_over(self):
        for rec in self:
            if rec.lead_id and rec.origin == 'customer':
                for name, value in rec.lead_id._origin._pi_inquiry_defaults().items():
                    if not rec[name]:
                        rec[name] = value

    def _zf_preset_scope(self):
        self.ensure_one()
        return {'partner_id': self.partner_id.id, 'category': self.origin}

    def _ensure_lead(self, vals):
        """Cek duplikat pelanggan, lalu buat lead (asumsi kerja: setiap permintaan pelanggan punya lead)."""
        partner = self.env['res.partner'].browse(vals.get('partner_id')) if vals.get('partner_id') else self.env['res.partner']
        name = vals.get('customer_name') or partner.name
        if not name:
            raise ValidationError(self.env._('Isi "Pelanggan" atau "Nama Pelanggan Baru" (atau pilih lead) lebih dulu.'))
        candidates, note = [], False
        if not partner:
            candidates = self.env['partner.dedupe.service'].find_candidates(
                {'name': name, 'email': vals.get('email_from'), 'phone': vals.get('phone'), 'is_company': True},
                company_id=vals.get('company_id') or self.env.company.id, limit=5)
            strong = [c for c in candidates if set(c.get('matched_reasons') or []) & {'email', 'phone', 'npwp'}]
            if len(strong) == 1:
                partner = self.env['res.partner'].browse(strong[0]['partner_id']).commercial_partner_id
                vals['partner_id'] = partner.id
                reasons = {'email': 'email', 'phone': 'nomor telepon', 'npwp': 'NPWP'}
                note = self.env._('Pelanggan dikaitkan otomatis ke %(p)s karena %(r)s sama (sumber: data kontak, keyakinan tinggi). '
                                  'Periksa dan ganti bila keliru.', p=partner.display_name,
                                  r=', '.join(reasons[k] for k in reasons if k in strong[0]['matched_reasons']))
        # Jenisnya mengikuti pengaturan CRM: tanpa fitur Lead, permintaan langsung tampil di Pipeline
        lead = self.env['crm.lead'].create({
            'name': self.env._('Permintaan produk — %s', partner.name or name), 'partner_id': partner.id or False,
            'partner_name': False if partner else name, 'email_from': vals.get('email_from'), 'phone': vals.get('phone'),
            'user_id': vals.get('owner_id') or self.env.uid, 'company_id': vals.get('company_id') or self.env.company.id})
        vals['lead_id'] = lead.id
        if candidates and not partner:
            lead.message_post(body=self.env._(
                'Periksa kemungkinan pelanggan yang sama: %s.', ', '.join(c['name'] for c in candidates[:3])))
        return note

    def write(self, vals):
        if {'state', 'state_before_won'} & set(vals) and not self.env.su:
            raise UserError(self.env._('Status inquiry berubah otomatis atau lewat tombol (mis. "Batalkan").'))
        if vals.get('origin') == 'customer':
            self._check_customer_rights()
        return super().write(vals)

    def unlink(self):
        if any(r.state != 'new' or r.line_ids.sale_line_id for r in self):
            raise UserError(self.env._('Hanya inquiry Baru tanpa penawaran yang dapat dihapus. Gunakan "Batalkan".'))
        return super().unlink()

    def _set_state(self, state):
        for rec in self:
            if rec.state != state:
                super(Inquiry, rec.sudo()).write({'state': state, **({'state_before_won': rec.state} if state == 'won' else {})})

    def _update_state(self):
        """Turunkan status dari baris. `quoted`/`won` hanya ditetapkan oleh penawaran yang lolos kelayakan."""
        for rec in self:
            if rec.state in CLOSED + ('quoted',) or not rec.line_ids:
                continue
            statuses = set(rec.line_ids.mapped('match_status'))
            if rec.line_ids.filtered('discovery_task_id').filtered(lambda l: l.match_status == 'unmatched'):
                rec._set_state('sourcing')
            elif statuses == {'ready'}:
                rec._set_state('matched')
            elif statuses == {'unfulfillable'}:
                rec._set_state('unfulfillable')
            elif any(l.matched_at for l in rec.line_ids):
                rec._set_state('analyzing')

    # ------------------------------------------------------------------ tindakan
    def action_analyze(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError(self.env._('Tambahkan minimal satu kebutuhan produk di tab "Kebutuhan".'))
            rec.line_ids.filtered(lambda l: not l.sale_line_id)._match()
        return True

    def action_cancel(self):
        self.check_access('write')
        self._set_state('cancelled')
        return True

    def action_lost(self):
        self.check_access('write')
        for rec in self:
            if rec.origin != 'customer':
                raise UserError(self.env._('Inquiry internal tidak punya status Kalah; gunakan "Batalkan".'))
        self.ensure_one()
        return self.env['crm.lead.lost']._open(inquiry_id=self.id)

    def action_close_cancel(self):
        """“Batalkan” untuk Inquiry pelanggan: peluang dan penawarannya bisa ikut ditutup dari jendela yang sama."""
        self.ensure_one()
        self.check_access('write')
        return self.env['crm.lead.lost']._open(inquiry_id=self.id, cancelling=True)

    def action_reopen(self):
        self.check_access('write')
        for rec in self.filtered(lambda r: r.state in ('cancelled', 'lost')):
            if rec.lost_reason or rec.lost_competitor:
                rec.message_post(body=self.env._('Dibuka kembali. Alasan sebelumnya: %s.', ', '.join(filter(None, [rec.lost_reason, rec.lost_competitor]))))
                rec.write({**EMPTY, 'lost_reason': False})
            rec._set_state('new')
            rec._update_state()
        return True

    def _announce_discovery(self, state, product, items):
        """Satu aktivitas untuk PIC begitu pencarian produknya selesai, ditemukan ataupun tidak. `items`: pasangan (baris, catatan)."""
        self.ensure_one()
        user = self.owner_id if self.owner_id.active else self.create_uid
        if self.state in CLOSED or not user.active or user._is_superuser():
            return
        names = ', '.join(line.name for line, _note in items)
        if state == 'resolved':
            summary = self.env._('Produk ditemukan: %s', product.display_name) if product else self.env._('Produk ditemukan untuk %s', names)
        elif state == 'cannot_fulfill':
            summary = self.env._('Tidak ada produk untuk %s', names)
        else:
            summary = self.env._('Pencarian dibatalkan: %s', names)
        note = Markup('<ul>%s</ul>') % Markup('').join(Markup('<li>%s: %s</li>') % (line.name, text) for line, text in items)
        self.sudo().activity_schedule('clickerp_pi_inquiry.activity_discovery_result', user_id=user.id, summary=summary[:200], note=note)

    def action_share_result(self):
        """Inquiry internal: kirim ringkasan hasil ke pemohon."""
        for rec in self:
            if rec.origin != 'internal':
                raise UserError(self.env._('"Bagikan Hasil" hanya untuk inquiry internal.'))
            labels = dict(rec.line_ids._fields['match_status']._description_selection(self.env))
            rows = Markup('').join(Markup('<li>%s: %s (%s)</li>') % (l.name, l.product_tmpl_id.name or '-', labels[l.match_status])
                                   for l in rec.line_ids)
            rec.message_post(body=Markup('<p>Hasil inquiry:</p><ul>%s</ul>') % rows, partner_ids=rec.requester_id.partner_id.ids,
                             message_type='comment', subtype_xmlid='mail.mt_comment')
        return True

    def _create_contact(self):
        """Kontak pelanggan baru dari data Inquiry, dipakai saat penawaran dibuat. Berhenti bila ada kontak yang mirip."""
        self.ensure_one()
        Partner = self.env['res.partner']
        name = (self.customer_name or self.lead_id.partner_name or '').strip()
        if not name:
            return Partner
        values = {'name': name, 'email': self.email_from, 'phone': self.phone, 'is_company': True}
        blockers = Partner._dedupe_blockers(dict(values, company_id=self.company_id.id))
        if blockers:
            raise UserError(self.env._(
                'Kontak yang mirip dengan "%(n)s" sudah ada: %(c)s. Pilih kontak itu di isian Pelanggan. Bila memang perusahaan lain, '
                'buat kontaknya dari isian Pelanggan dan isi alasannya.', n=name, c=', '.join(c['name'] for c in blockers[:3])))
        partner = Partner.create(dict(values, user_id=self.owner_id.id))
        self.partner_id = partner
        self.lead_id.partner_id = partner
        self.message_post(body=self.env._('Kontak %s dibuat dari data inquiry ini. Lengkapi alamat dan NPWP-nya sebelum menagih.', partner.name))
        return partner

    def action_quick_quote(self):
        self.ensure_one()
        order = self.env['pi.quote.builder']._from_inquiry(self)
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}

    def action_open_orders(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penawaran'), 'res_model': 'sale.order', 'view_mode': 'list,form',
                'domain': [('id', 'in', self.sale_order_ids.ids)]}

    def action_open_similar(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Inquiry serupa'), 'res_model': self._name,
                'view_mode': 'list,form',
                'domain': [('id', '!=', self.id), ('state', 'not in', list(CLOSED)), ('partner_id', '=', self.partner_id.id)]}

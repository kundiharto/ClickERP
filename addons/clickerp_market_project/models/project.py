"""Proyek pasar: kesempatan yang ditemukan sales sebelum pembelinya diketahui.

Bukan proyek pelaksanaan, dan bukan hak atas pengadaan. Yang dijaga hanya siapa menemukannya, siapa mengembangkannya, dan permintaan mana yang termasuk di dalamnya."""
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

from ..lib.matching import number_key, prepare

WRITE_DENIED_MODELS.update({'clickerp.market.project', 'clickerp.market.party', 'clickerp.market.evidence', 'clickerp.market.match', 'clickerp.market.handover'})
MANAGER = 'sales_team.group_sale_manager'
STAGES = [('detected', 'Terdeteksi'), ('registered', 'Terdaftar'), ('checking', 'Diperiksa'), ('qualified', 'Layak'), ('development', 'Pengembangan'), ('procurement', 'Pengadaan'), ('awarded', 'Ada Pemenang'),
          ('execution', 'Pelaksanaan'), ('fulfilled', 'Terpenuhi'), ('closed', 'Ditutup'), ('dormant', 'Tidur'), ('cancelled', 'Batal')]
NEXT = {'detected': ('registered', 'cancelled'), 'registered': ('checking', 'cancelled', 'dormant'), 'checking': ('qualified', 'registered', 'cancelled'), 'qualified': ('development', 'procurement', 'awarded', 'dormant', 'cancelled'),
        'development': ('procurement', 'awarded', 'dormant', 'cancelled'), 'procurement': ('awarded', 'dormant', 'cancelled'), 'awarded': ('execution', 'closed', 'cancelled'), 'execution': ('fulfilled', 'awarded', 'development', 'closed', 'cancelled'),
        'fulfilled': ('execution', 'closed'), 'closed': (), 'dormant': ('registered', 'development', 'procurement', 'cancelled'), 'cancelled': ('registered',)}
CONFIRMED = ('qualified', 'development', 'procurement', 'awarded', 'execution', 'fulfilled')      # hanya untuk yang sudah terverifikasi
OPEN = tuple(key for key, _label in STAGES if key not in ('closed', 'cancelled'))
GUARD = {'detected': 'none', 'registered': 'date', 'checking': 'temporary', 'closed': 'credit', 'fulfilled': 'credit', 'cancelled': 'credit'}
VERIFY = [('none', 'Belum Diajukan'), ('pending', 'Menunggu Pemeriksaan'), ('more', 'Perlu Bukti Tambahan'), ('verified', 'Terverifikasi'), ('rejected', 'Ditolak')]
SYSTEM = {'stage': 'detected', 'verify_state': 'none', 'verified_by': False, 'verified_on': False, 'last_touch': False, 'review_on': False, 'co_finder_ids': False, 'submitted_by': False, 'merged_into_id': False,
          'rematch': True}
FIXED = {'end_user_id', 'end_user_name', 'segment', 'parent_id'}      # dasar verifikasinya
TODO = 'clickerp_market_project.activity_project'


class MarketProject(models.Model):
    _name = 'clickerp.market.project'
    _description = 'Proyek Pasar'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'clickerp.ownership.mixin']
    _order = 'review_on, id desc'
    _parent_store = True

    name = fields.Char('Nama Proyek', required=True, tracking=True)
    code = fields.Char('Nomor', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, index=True)
    parent_id = fields.Many2one('clickerp.market.project', 'Proyek Induk', index=True, ondelete='restrict', domain="[('parent_id', '=', False), ('id', '!=', id)]")
    parent_path = fields.Char(index=True)
    package_ids = fields.One2many('clickerp.market.project', 'parent_id', 'Paket')
    aliases = fields.Text('Sebutan Lain', help='Satu sebutan per baris. Nama lama masuk sendiri saat proyeknya berganti nama.')
    segment = fields.Selection([('b2g', 'Pemerintah'), ('b2b', 'Swasta')], 'Jenis', default='b2b', required=True)
    end_user_id = fields.Many2one('res.partner', 'Pengguna Akhir', tracking=True, index=True, ondelete='restrict')
    end_user_name = fields.Char('Nama Pengguna Akhir', help='Bila belum ada di Kontak.')
    city = fields.Char('Kota')
    need = fields.Text('Kebutuhan')
    fiscal_year = fields.Char('Tahun Anggaran', size=4, help='Isi hanya bila sudah pasti. Permintaan yang menyebut tahun lain dianggap kurang cocok.')
    tender_system = fields.Char('Sistem Pengadaan', help='Misalnya: SPSE, e-Katalog, atau portal pengadaan perusahaan.')
    tender_no = fields.Char('Nomor Pengadaan', tracking=True)
    tender_key = fields.Char(compute='_compute_tender_key', store=True, index='btree_not_null')
    currency_id = fields.Many2one(related='company_id.currency_id')
    value = fields.Monetary('Perkiraan Nilai', tracking=True)
    value_total = fields.Monetary('Nilai Seluruhnya', compute='_compute_value_total', store=True, recursive=True, help='Jumlah paketnya bila ada, supaya nilai induknya tidak terhitung dua kali.')
    user_id = fields.Many2one('res.users', 'PJ', required=True, default=lambda s: s.env.user, tracking=True, index=True, domain="[('share', '=', False)]")
    first_touch_user_id = fields.Many2one(string='Penemu', help='Yang pertama mencatat. Terkunci, dan tetap tersimpan walau PJ-nya berganti.')
    co_finder_ids = fields.Many2many('res.users', 'clickerp_market_co_finder', string='Penemu Lain', readonly=True, copy=False)
    member_ids = fields.Many2many('res.users', 'clickerp_market_member', string='Anggota', domain="[('share', '=', False)]")
    stage = fields.Selection(STAGES, 'Tahap', default='detected', required=True, readonly=True, copy=False, tracking=True, index=True, group_expand=True)
    guard = fields.Selection([('none', 'Belum ada'), ('date', 'Tanggal pencatatannya saja'), ('temporary', 'Sementara, selama diperiksa'), ('full', 'Penuh'), ('credit', 'Pengakuan penemunya')], 'Perlindungan', compute='_compute_guard')
    verify_state = fields.Selection(VERIFY, 'Pemeriksaan', default='none', required=True, readonly=True, copy=False, tracking=True, index=True)
    verify_note = fields.Text('Catatan Pemeriksaan', copy=False)
    submitted_by = fields.Many2one('res.users', readonly=True, copy=False)
    verified_by = fields.Many2one('res.users', 'Diperiksa Oleh', readonly=True, copy=False)
    verified_on = fields.Datetime('Diperiksa Pada', readonly=True, copy=False)
    milestone = fields.Char('Tonggak Berikutnya', tracking=True)
    milestone_on = fields.Date('Tanggal Tonggak', tracking=True)
    review_on = fields.Date('Ditinjau Lagi', readonly=True, copy=False, index=True)
    last_touch = fields.Date('Kegiatan Terakhir', readonly=True, copy=False)
    party_ids = fields.One2many('clickerp.market.party', 'project_id', 'Pihak Terkait')
    winner_ids = fields.Many2many('res.partner', compute='_compute_winner_ids', string='Pemenang')
    evidence_ids = fields.One2many('clickerp.market.evidence', 'project_id', 'Bukti')
    lead_ids = fields.One2many('crm.lead', 'market_project_id', 'Peluang')
    inquiry_ids = fields.One2many('pi.inquiry', 'market_project_id', 'Inquiry')
    order_ids = fields.One2many('sale.order', 'market_project_id', 'Penawaran dan Pesanan')
    match_ids = fields.One2many('clickerp.market.match', 'project_id', 'Kecocokan')
    match_view_ids = fields.Many2many('clickerp.market.match', compute='_compute_match_view_ids', string='Semua Kecocokan')
    merged_into_id = fields.Many2one('clickerp.market.project', 'Digabung ke', readonly=True, copy=False, ondelete='set null')
    rematch = fields.Boolean(default=True, readonly=True, copy=False)      # permintaan lama belum diperiksa
    confirmed = fields.Boolean('Sudah Terverifikasi', compute='_compute_confirmed', recursive=True)
    match_open = fields.Integer('Kecocokan Belum Diputuskan', compute='_compute_counts', compute_sudo=True)
    sold_total = fields.Monetary('Sudah Menjadi Pesanan', compute='_compute_counts', compute_sudo=True)
    can_verify = fields.Boolean(compute='_compute_can_verify')

    _tender_unique = models.UniqueIndex("(company_id, tender_key) WHERE tender_key IS NOT NULL AND tender_key != '' AND parent_id IS NULL AND stage != 'cancelled'",
                                        'Nomor pengadaan ini sudah terdaftar sebagai proyek lain.')

    # ------------------------------------------------------------------ hitung
    @api.depends('name', 'code')
    @api.depends_context('uid')
    def _compute_display_name(self):
        for rec in self:
            shown = rec._shown_name()
            rec.display_name = f'{rec.code} · {shown}' if shown and rec.code and rec.code != '/' else shown or rec.code

    def _shown_name(self):
        """Nama proyeknya, kecuali perusahaan memilih menutupnya bagi yang bukan anggota. Nama relasi dibaca sistem, jadi haknya diperiksa di sini."""
        self.ensure_one()
        if not self._origin.id or self.env['clickerp.market.rule'].sudo().search([('company_id', '=', self.sudo().company_id.id)], limit=1).visibility != 'closed' or self.env.user._is_superuser():
            return self.name
        return self.name if self._origin.sudo(False).has_access('read') else False

    @api.depends('verify_state', 'parent_id.confirmed')
    def _compute_confirmed(self):
        for rec in self:
            rec.confirmed = rec.verify_state == 'verified' or rec.parent_id.confirmed

    def _match_rows(self):
        return self.env['clickerp.market.match'].sudo().search(['|', ('project_id', 'in', self._origin.ids), ('twin_id', 'in', self._origin.ids)])

    @api.depends('match_ids.state')
    def _compute_match_view_ids(self):
        for rec in self:
            rec.match_view_ids = rec._match_rows().sudo(self.env.su)

    @api.depends('tender_no')
    def _compute_tender_key(self):
        for rec in self:
            rec.tender_key = number_key(rec.tender_no) or False

    @api.depends('value', 'package_ids.value_total', 'package_ids.stage')
    def _compute_value_total(self):
        for rec in self:
            packages = rec.package_ids.filtered(lambda p: p.stage != 'cancelled')
            rec.value_total = sum(packages.mapped('value_total')) if packages else rec.value

    @api.depends('stage', 'confirmed')
    def _compute_guard(self):
        for rec in self:
            rec.guard = GUARD.get(rec.stage, 'full' if rec.confirmed else 'date')

    @api.depends('party_ids.role', 'party_ids.partner_id')
    def _compute_winner_ids(self):
        for rec in self:
            rec.winner_ids = rec.party_ids.filtered(lambda p: p.role == 'winner').partner_id

    @api.depends('match_ids.state', 'order_ids.state', 'package_ids.order_ids.state')
    def _compute_counts(self):
        for rec in self:
            rec.match_open = len(rec._match_rows().filtered(lambda m: m.state == 'open'))
            orders = (rec.order_ids | rec.package_ids.order_ids).filtered(lambda o: o.state == 'sale')
            rec.sold_total = sum(o.currency_id._convert(o.amount_untaxed, rec.currency_id, rec.company_id, o.date_order or fields.Date.today()) for o in orders)

    @api.depends_context('uid')
    @api.depends('verify_state')
    def _compute_can_verify(self):
        for rec in self:
            rec.can_verify = rec.verify_state == 'pending' and rec._may_judge()

    def _involved(self):
        return self.first_touch_user_id | self.co_finder_ids | self.user_id | self.submitted_by

    def _may_judge(self):
        """Manajer Penjualan yang bukan penemu, PJ, atau pengajunya."""
        self.ensure_one()
        return self.env.user.has_group(MANAGER) and self.env.user not in self.sudo()._involved()

    def _manager(self):
        """Ketua tim PJ-nya bila ia Manajer Penjualan yang tidak terlibat, atau manajer lain di perusahaan itu."""
        self.ensure_one()
        rec = self.sudo()
        able = self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and rec.company_id in u.company_ids).sorted(lambda u: u.has_group('base.group_system'))      # administrator paling akhir
        free = able - rec._involved()
        leader = rec.user_id.sale_team_id.user_id
        return leader if leader in free else free[:1] or able[:1]

    def _remind(self, person, text, note=None, days=0):
        rec = self.sudo()
        rec.activity_unlink([TODO])
        if person:
            rec.activity_schedule(TODO, rec.company_id._clickerp_local_day() + timedelta(days=days), summary=text, user_id=person.id, note=note)

    @api.constrains('fiscal_year')
    def _check_fiscal_year(self):
        if any(rec.fiscal_year and not re.fullmatch(r'20[2-4]\d', rec.fiscal_year) for rec in self):
            raise ValidationError(self.env._('Tulis tahun anggarannya empat angka, misalnya 2027.'))

    @api.constrains('parent_id')
    def _check_depth(self):
        for rec in self:
            if rec.parent_id.parent_id or rec.parent_id and rec.package_ids:
                raise ValidationError(self.env._('Paket tidak punya paket lagi di dalamnya.'))

    # ------------------------------------------------------------------ simpan
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                vals.update(SYSTEM)     # ditulis tegas, supaya nilai bawaan dari konteks pun tidak terpakai
            if not self.env.su or vals.get('code', '/') == '/':
                vals['code'] = self.env['ir.sequence'].sudo().next_by_code('clickerp.market.project') or '/'
        records = super().create(vals_list)
        records._check_parent()
        for rec in records.sudo():
            rec._touch()
            if rec._described() or rec.parent_id:
                rec._go('registered')
            if rec.parent_id.confirmed:
                super(MarketProject, rec).write({'stage': 'qualified'})     # paket ikut induknya yang sudah diperiksa
                rec._touch()
            rec._find_twins()
        records._rematch_soon()
        return records

    def _check_parent(self):
        """Menambah paket berarti ikut mengubah proyek induknya."""
        if not self.env.su:
            for parent in self.sudo().parent_id:
                parent.sudo(False).check_access('write')

    def _rematch_soon(self):
        rows = self.sudo().filtered(lambda p: p.stage in OPEN and not p.merged_into_id)
        if rows:
            super(MarketProject, rows).write({'rematch': True})
            self.env.ref('clickerp_market_project.cron_match')._trigger()

    def write(self, vals):
        if not self.env.su:
            if set(SYSTEM) & set(vals) or 'code' in vals:
                raise AccessError(self.env._('Tahap dan pemeriksaannya berubah lewat tombol.'))
            if 'user_id' in vals and self.filtered(lambda r: r.user_id.id != vals['user_id']) and not self.env.user.has_group(MANAGER):
                if any(self.env['clickerp.market.rule']._for(r.company_id).pj_change == 'approval' for r in self):
                    raise AccessError(self.env._('PJ proyek diganti lewat “Ganti PJ”, lalu disetujui Manajer Penjualan.'))
        if not self.env.su and FIXED & set(vals) and not self.env.user.has_group(MANAGER) and self.filtered('confirmed'):
            raise AccessError(self.env._('Pengguna akhir, jenis, dan induknya menjadi dasar pemeriksaan. Setelah terverifikasi, hanya Manajer Penjualan yang mengubahnya.'))
        renamed = {rec: rec.name for rec in self} if 'name' in vals else {}
        res = super().write(vals)
        if 'parent_id' in vals:
            self._check_parent()
        for rec, old in renamed.items():
            if old and old != rec.name and old not in (rec.aliases or '').split('\n'):
                rec.sudo().aliases = '\n'.join(part for part in (rec.aliases, old) if part)
        if {'milestone', 'milestone_on', 'tender_no', 'value', 'need', 'end_user_id'} & set(vals):
            self.sudo()._touch()
        for rec in self.sudo().filtered(lambda r: r.stage == 'detected' and r._described()):
            rec._go('registered')
        if {'name', 'tender_no', 'end_user_id', 'end_user_name'} & set(vals):
            for rec in self.sudo():
                rec._find_twins()
            self._rematch_soon()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        if self.filtered(lambda r: r.stage != 'detected' or r.verify_state != 'none' or r.package_ids):
            raise UserError(self.env._('Proyek yang sudah terdaftar tidak dihapus. Klik “Batalkan”; penemunya tetap tercatat.'))

    def _described(self):
        """Lima isian awalnya sudah cukup untuk dikenali orang lain."""
        return bool(self.name and (self.end_user_id or self.end_user_name or self.city) and self.need)

    def _touch(self):
        """Ada kegiatan nyata: tanggal tinjaunya bergeser."""
        for rec in self.sudo():
            today, rule = rec.company_id._clickerp_local_day(), self.env['clickerp.market.rule']._for(rec.company_id)
            days = {'detected': rule.review_registered, 'registered': rule.review_registered, 'checking': 14, 'qualified': rule.review_active, 'development': rule.review_active, 'dormant': rule.dormant_days}.get(rec.stage, rule.review_tender)
            review = rec.milestone_on if rec.milestone_on and rec.milestone_on > today and rec.stage in ('procurement', 'awarded', 'execution') else today + timedelta(days=days)
            super(MarketProject, rec).write({'last_touch': today, 'review_on': review if rec.stage not in ('closed', 'cancelled') else False})
            if rec.verify_state != 'pending':       # tugas pemeriksanya tetap ada walau proyeknya diubah lagi
                rec.activity_unlink([TODO])

    # ------------------------------------------------------------------ tahap
    def _go(self, stage, note=None):
        self.ensure_one()
        rec = self.sudo()
        if stage not in NEXT[rec.stage]:
            labels = dict(STAGES)
            raise UserError(self.env._('Dari tahap %(a)s tidak bisa langsung ke %(b)s.', a=labels[rec.stage], b=labels[stage]))
        if stage in CONFIRMED and not rec.confirmed:
            raise UserError(self.env._('Proyek ini belum diverifikasi. Lengkapi buktinya, lalu klik “Ajukan Pemeriksaan”.'))
        super(MarketProject, rec).write({'stage': stage})
        rec._touch()
        if stage in ('closed', 'cancelled'):
            rec._match_rows().filtered(lambda m: m.state == 'open').unlink()
        if note:
            rec.message_post(body=note)

    def _work(self):
        """Yang boleh mengerjakan proyeknya: PJ, penemu, anggota, dan manajer."""
        self.ensure_one()
        self.check_access('write')

    def action_submit(self):
        self._work()
        rule = self.env['clickerp.market.rule']._for(self.company_id)
        if self.stage not in ('registered', 'detected') or self.confirmed:
            raise UserError(self.env._('Proyek ini sudah melewati pemeriksaan.'))
        if not self._described():
            raise UserError(self.env._('Isi dulu pengguna akhir atau kotanya, dan kebutuhannya.'))
        official = rule.official_enough and self.evidence_ids._official()
        if not official and len(self.evidence_ids) < rule.commercial_needed:
            raise UserError(self.env._('Tambahkan bukti dulu: %(need)s, atau %(n)s bukti lain. Sekarang ada %(now)s.', n=rule.commercial_needed, now=len(self.evidence_ids),
                                       need=self.env._('satu pengumuman resmi beserta tautan atau nomornya') if rule.official_enough else self.env._('bukti yang lebih lengkap')))
        rec = self.sudo()
        super(MarketProject, rec).write({'verify_state': 'pending', 'submitted_by': self.env.uid})
        if rec.stage != 'checking':
            rec._go('checking')
        person = rec._manager()
        if not person or person in rec._involved():
            raise UserError(self.env._('Belum ada Manajer Penjualan lain yang bisa memeriksanya.'))
        rec._remind(person, self.env._('Periksa proyek %s', rec.name), days=3)

    def _judge(self, state, stage, need_note=True):
        self.ensure_one()
        self.sudo().lock_for_update()
        self.invalidate_recordset(['verify_state'])
        if self.verify_state != 'pending':
            raise UserError(self.env._('Proyek ini tidak sedang menunggu pemeriksaan.'))
        if not self._may_judge():
            raise AccessError(self.env._('Yang memeriksa harus Manajer Penjualan yang bukan penemu, PJ, atau pengajunya.'))
        if need_note and not (self.verify_note or '').strip():
            raise UserError(self.env._('Tulis alasannya di “Catatan Pemeriksaan”.'))
        rec = self.sudo()
        super(MarketProject, rec).write({'verify_state': state, 'verified_by': self.env.uid, 'verified_on': fields.Datetime.now()})
        rec._go(stage)
        self.env['pi.decision']._log('market_project', rec, state, self.env._('Pemeriksaan proyek %(p)s: %(s)s', p=rec.name, s=dict(VERIFY)[state]), reason=self.verify_note, user=self.env.user,
                                     evidence={'finder': rec.first_touch_user_id.id, 'evidence': rec.evidence_ids.ids})
        rec.message_post(body=self.env._('%(s)s oleh %(u)s. %(n)s', s=dict(VERIFY)[state], u=self.env.user.name, n=self.verify_note or ''), partner_ids=(rec.user_id | rec.first_touch_user_id | rec.submitted_by).partner_id.ids)

    def action_verify(self):
        clash = self._match_rows().filtered(lambda m: m.kind == 'twin' and m.state == 'open')
        if clash:
            raise UserError(self.env._('Putuskan dulu dugaan proyek ganda di tab Kecocokan.'))
        self._judge('verified', 'qualified', need_note=False)
        rec = self.sudo()
        (rec.party_ids | rec.package_ids.party_ids).cleared = True
        for package in rec.package_ids.filtered(lambda p: p.stage in ('detected', 'registered')):
            super(MarketProject, package).write({'stage': 'qualified'})
            package._touch()

    def action_need_more(self):
        self._judge('more', 'registered')

    def action_reject(self):
        self._judge('rejected', 'registered')

    def action_develop(self):
        self._work()
        self._go('development')

    def action_procure(self):
        self._work()
        if not (self.tender_no or self.evidence_ids._official()) and self.segment == 'b2g':
            raise UserError(self.env._('Isi nomor pengadaannya, atau tambahkan pengumuman resminya sebagai bukti.'))
        self._go('procurement')

    def action_award(self):
        self._work()
        if 'awarded' not in NEXT[self.stage] or not self.confirmed:
            self._go('awarded')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ada Pemenang'), 'res_model': 'clickerp.market.winner', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_project_id': self.id}}

    def action_execute(self):
        self._work()
        self._go('execution')

    def action_close(self):
        self._work()
        self._go('closed')

    def action_reopen(self):
        """Yang dibatalkan atau tidur diperiksa lagi. Penemunya tidak berubah."""
        self._work()
        if self.merged_into_id:
            raise UserError(self.env._('Proyek ini sudah digabung ke %s. Lanjutkan di sana.', self.merged_into_id.sudo().display_name))
        rec = self.sudo()
        super(MarketProject, rec).write({'verify_state': 'none'})
        self._go('registered', self.env._('Dibuka lagi oleh %s.', self.env.user.name))
        rec._find_twins()
        rec._rematch_soon()

    def _close_merged(self, kept):
        super().write({'stage': 'cancelled', 'review_on': False, 'merged_into_id': kept.id, 'rematch': False, **({'verify_state': 'none'} if self.verify_state == 'pending' else {})})
        self.activity_unlink([TODO])
        self.message_post(body=self.env._('Digabung ke %s.', kept.display_name))

    def _sleep(self, note):
        """Tidur berarti ditinjau atasan sekarang, lalu berkala. Bukan hilang."""
        rec = self.sudo()
        super(MarketProject, rec).write({'stage': 'dormant'})
        rec._touch()
        rec.message_post(body=note)
        rec._remind(rec._manager(), self.env._('Tinjau proyek yang ditidurkan: %s', rec.name), self.env._('Lanjutkan, alihkan PJ-nya, atau batalkan. Penemunya tetap tercatat.'))

    def _ask_reason(self, kind, title):
        self._work()
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': 'clickerp.market.reason', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_project_id': self.id, 'default_kind': kind}}

    def action_cancel(self):
        return self._ask_reason('cancelled', self.env._('Batalkan Proyek'))

    def action_sleep(self):
        return self._ask_reason('dormant', self.env._('Tidurkan Proyek'))

    def action_change_owner(self):
        return self._ask_reason('owner', self.env._('Ganti PJ Proyek'))

    def action_open_leads(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Peluang'), 'res_model': 'crm.lead', 'domain': [('market_project_id', 'child_of', self.id)], 'views': [(False, 'list'), (False, 'form')], 'context': {'default_market_project_id': self.id, 'default_type': 'opportunity'}}

    def action_open_orders(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penawaran dan Pesanan'), 'res_model': 'sale.order', 'domain': [('market_project_id', 'child_of', self.id)], 'views': [(False, 'list'), (False, 'form')]}

    # ------------------------------------------------------------------ mengikuti pesanan dan waktu
    def _follow_orders(self, dropped=False):
        """Pesanan memajukan proyeknya. `dropped`: ada pesanan yang batal, jadi proyeknya mungkin perlu mundur."""
        for rec in self.sudo():
            if not rec.confirmed or rec.stage not in ('qualified', 'development', 'procurement', 'awarded', 'execution', 'fulfilled'):
                continue
            orders, packages = rec.order_ids | rec.package_ids.order_ids, rec.package_ids.filtered(lambda p: p.stage != 'cancelled')
            sold = orders.filtered(lambda o: o.state == 'sale')
            moved, waiting = sold.filtered('delivery_status'), orders.filtered(lambda o: o.state in ('draft', 'sent'))
            finished = moved and all(o.delivery_status == 'full' for o in moved) and not waiting and all(p.stage in ('fulfilled', 'closed') for p in packages)
            if sold and not finished and rec.stage != 'execution':
                super(MarketProject, rec).write({'stage': 'execution'})
                rec._touch()
                rec.message_post(body=self.env._('Ada pesanan terkonfirmasi yang belum selesai, jadi proyeknya masuk Pelaksanaan.'))
            elif finished and rec.stage != 'fulfilled':
                super(MarketProject, rec).write({'stage': 'fulfilled'})
                rec._touch()
                rec.message_post(body=self.env._('Semua pesanannya sudah terkirim.'))
            elif dropped and not sold and rec.stage in ('execution', 'fulfilled'):
                super(MarketProject, rec).write({'stage': 'awarded' if rec.winner_ids else 'development'})
                rec._touch()
                rec.message_post(body=self.env._('Pesanannya batal, jadi proyeknya kembali ke tahap sebelumnya.'))

    @api.model
    def _cron_review(self):
        """Lewat tanggal tinjau: PJ-nya diingatkan. Lama tanpa kegiatan: masuk Tidur dan ditinjau manajer. Tidak ada yang hilang diam-diam."""
        kind = self.env.ref(TODO)
        for rec in self.sudo().search([('stage', 'in', OPEN), ('stage', 'not in', ('detected', 'fulfilled')), ('review_on', '!=', False)]):
            rec._follow_orders()
            today, rule = rec.company_id._clickerp_local_day(), self.env['clickerp.market.rule']._for(rec.company_id)
            if rec.review_on > today or rec.stage == 'fulfilled':
                continue
            asked, waiting_for = rec.activity_ids.filtered(lambda a: a.activity_type_id == kind), rec.milestone_on and rec.milestone_on >= today
            if rec.stage in ('checking', 'dormant'):
                if not asked:
                    rec._remind(rec._manager(), self.env._('Periksa proyek %s', rec.name) if rec.stage == 'checking' else self.env._('Tinjau proyek yang masih tidur: %s', rec.name))
            elif rec.stage not in ('awarded', 'execution') and not waiting_for and rec.last_touch and rec.last_touch + timedelta(days=rule.dormant_days) <= today:
                rec._sleep(self.env._('Tidak ada kegiatan selama %s hari, jadi proyeknya ditidurkan.', rule.dormant_days))
            elif not asked:
                rec._remind(rec.user_id if rec.user_id.active else rec._manager(), self.env._('Perbarui proyek %s', rec.name), self.env._('Tambahkan kegiatan terbarunya, atau ganti tonggak berikutnya.'))

    # ------------------------------------------------------------------ pencocokan
    @api.model
    def _open_domain(self, company):
        return Domain('company_id', '=', company.id) & Domain('stage', 'in', OPEN)

    def _facts(self):
        """Isi proyek untuk mesin pencocokan."""
        self.ensure_one()
        rec = self.sudo()
        return prepare({'number': rec.tender_key or '', 'name': rec.name, 'names': [rec.name, *(rec.aliases or '').split('\n')], 'end_user': rec.end_user_id.name or rec.end_user_name or '', 'city': rec.city or '',
                        'year': int(rec.fiscal_year or 0), 'need': rec.need or '', 'parties': set(rec.party_ids.partner_id.commercial_partner_id.ids) | set(rec.end_user_id.commercial_partner_id.ids)})

    def _find_twins(self):
        self.ensure_one()
        if self.parent_id or self.stage in ('closed', 'cancelled'):
            return
        mine = self._facts()
        text = ' '.join([*mine['names'], mine['need'], mine['end_user'], mine['city']])
        others = self.sudo().search(self._open_domain(self.company_id) & Domain('parent_id', '=', False) & Domain('id', '!=', self.id))
        self.env['clickerp.market.match']._look([(self, {'text': text, 'need': mine['need'], 'number': mine['number'], 'city': mine['city'], 'year': mine['year'], 'end_user': mine['end_user'], 'partner': self.end_user_id.commercial_partner_id.id})], others)

    @api.model
    def _cron_match(self):
        """Permintaan yang datang lebih dulu dari pendaftaran proyeknya."""
        for company, projects in self.sudo().search([('rematch', '=', True), ('stage', 'in', OPEN)]).grouped('company_id').items():
            months = self.env['clickerp.market.rule']._for(company).match_months
            projects = projects.with_company(company)
            if months:
                since = [('company_id', 'in', (False, company.id)), ('market_project_id', '=', False), ('create_date', '>=', fields.Datetime.now() - timedelta(days=30 * months))]
                inquiries = self.env['pi.inquiry'].sudo().search([*since, ('origin', '=', 'customer'), ('state', 'not in', ('won', 'lost', 'cancelled'))])
                leads = self.env['crm.lead'].sudo().search([*since, ('won_status', '=', 'pending'), ('id', 'not in', inquiries.lead_id.ids)])
                for records in (inquiries, leads):
                    self.env['clickerp.market.match']._look([(rec, rec._market_ask()) for rec in records], projects, tell=False)
            super(MarketProject, projects).write({'rematch': False})

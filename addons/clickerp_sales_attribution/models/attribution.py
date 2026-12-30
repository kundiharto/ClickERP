"""Satu pesanan, satu catatan: siapa ikut menghasilkan, berapa bagiannya, dan apa keputusannya."""
import logging
from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, pi_timezone

from ..lib import sharing

_logger = logging.getLogger(__name__)
APPROVER = 'clickerp_sales_attribution.group_approver'
STATES = [('recorded', 'Tercatat'), ('pending', 'Menunggu Persetujuan'), ('approved', 'Pembagian Disetujui'), ('rejected', 'Tetap untuk Penjualnya'), ('cancelled', 'Pesanan Batal')]
CHATTER = {'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}
BATCH = 200
TRIES = 5
SELLING = ('finder', 'qualify', 'develop', 'quote')


class Attribution(models.Model):
    _name = 'clickerp.attribution'
    _description = 'Pembagian Kontribusi'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'pi.sourcing.approvable']
    _order = 'date desc, id desc'
    _rec_name = 'order_id'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, index=True)
    lead_id = fields.Many2one('crm.lead', 'Peluang', readonly=True)
    seller_id = fields.Many2one('res.users', 'Penjual', readonly=True, index=True)
    date = fields.Date('Tanggal Pesanan', readonly=True, index=True)
    amount = fields.Monetary('Nilai Sebelum Pajak', readonly=True)
    state = fields.Selection(STATES, 'Status', default='recorded', required=True, readonly=True, index=True, tracking=True)
    contribution_ids = fields.One2many('clickerp.contribution', 'attribution_id', 'Kontribusi')
    share_ids = fields.One2many('clickerp.attribution.share', 'attribution_id', 'Pembagian')
    people_ids = fields.Many2many('res.users', 'clickerp_attribution_people_rel', string='Yang Terlibat', readonly=True)
    others = fields.Integer('Bagian Orang Lain (%)', readonly=True, help='Di luar penjual di pesanannya.')
    total = fields.Integer('Jumlah (%)', compute='_compute_total')
    policy_version = fields.Integer('Versi Aturan', readonly=True)
    formula = fields.Json('Isi Aturan', readonly=True)
    decision_note = fields.Text('Catatan Keputusan')
    hold_reason = fields.Char('Keterangan', readonly=True)
    agreed = fields.Json(readonly=True)     # [[orang, karyawan, persen, sebab]] yang terakhir disetujui; berlaku sampai ada keputusan baru
    unapplied = fields.Boolean(readonly=True, index='btree_not_null')
    tries = fields.Integer(readonly=True)
    can_decide = fields.Boolean(compute='_compute_can_decide')
    split_ids = fields.Many2many('hcm.commission.split', string='Pembagian Komisi per Faktur', compute='_compute_split_ids', compute_sudo=True, groups='sales_team.group_sale_manager,clickerp_payroll.group_payroll_user')

    _once = models.Constraint('unique(order_id)', 'Pesanan ini sudah punya catatan kontribusi.')

    @api.depends('share_ids.percent')
    def _compute_total(self):
        for rec in self:
            rec.total = sum(rec.share_ids.mapped('percent'))

    @api.depends('order_id.invoice_ids')
    def _compute_split_ids(self):
        for rec in self:
            rec.split_ids = self.env['hcm.commission.split'].search([('invoice_id', 'in', rec.order_id.invoice_ids.ids)])

    @api.depends('order_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = rec.sudo().order_id.name or ''

    @api.depends_context('uid')
    @api.depends('state', 'people_ids', 'share_ids.user_id', 'approval_request_id.approver_ids.status')
    def _compute_can_decide(self):
        for rec in self:
            waiting = rec.sudo().approval_request_id.approver_ids.filtered(lambda a: a.status == 'pending').user_id
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting - rec.sudo()._interested()      # juga bila ia menggantikan penyetuju yang cuti

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Catatan ini dibuat sistem saat pesanannya dikonfirmasi.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - {'share_ids', 'decision_note'} - CHATTER:
                raise AccessError(self.env._('Isi catatan ini dibaca dari dokumennya.'))
            if {'share_ids', 'decision_note'} & set(vals) and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Pembagiannya hanya bisa diubah penyetuju yang sedang ditunggu.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        if not is_internal(self.env):
            raise UserError(self.env._('Catatan kontribusi tidak dihapus, supaya riwayatnya utuh.'))

    def _interested(self):
        return self.people_ids | self.share_ids.user_id | self.seller_id

    def _check_changeable(self):
        if self.filtered(lambda r: r.state in ('approved', 'cancelled')):
            raise UserError(self.env._('Pembagiannya sudah disetujui. Klik “Tinjau Ulang” dulu bila ada yang perlu diubah.'))

    # ------------------------------------------------------------------ mencatat
    @api.model
    def _cron_collect(self):
        """Pesanan yang baru dikonfirmasi dicatat, dan yang batal ditandai. Satu yang gagal tidak menahan yang lain."""
        for company in self.env['res.company'].sudo().search([]):
            policy = self.env['clickerp.contribution.policy']._for(company)
            if policy.mode == 'off':
                continue
            mine = internal(self.sudo())
            self._safely(company.name, lambda c=company: self._finders(c))
            for rec in mine.search([('company_id', '=', company.id), ('state', '!=', 'cancelled'), ('order_id.state', '=', 'cancel')]):
                self._safely(rec.order_id.name, rec._cancel)
            for rec in mine.search([('company_id', '=', company.id), ('state', '=', 'cancelled'), ('order_id.state', '=', 'sale')]):
                self._safely(rec.order_id.name, rec._revive)
            for rec in mine.search([('company_id', '=', company.id), ('tries', '>', 0), ('tries', '<', TRIES), ('write_date', '<', fields.Datetime.now() - timedelta(hours=12))], limit=BATCH):
                rec.tries = rec.tries + 1 if not self._safely(rec.order_id.name, rec._refresh) else 0
            since = datetime.combine(policy.since, time.min, tzinfo=ZoneInfo(str(pi_timezone(self.env, company)))).astimezone(UTC).replace(tzinfo=None)
            self.env.flush_all()
            self.env.cr.execute("""SELECT s.id FROM sale_order s WHERE s.company_id = %s AND s.state = 'sale' AND s.date_order >= %s AND s.user_id IS NOT NULL
                                   AND NOT EXISTS (SELECT 1 FROM clickerp_attribution a WHERE a.order_id = s.id) ORDER BY s.id LIMIT %s""", [company.id, since, BATCH])
            ids = [row[0] for row in self.env.cr.fetchall()]
            for order in self.env['sale.order'].sudo().browse(ids):
                if not self._safely(order.name, lambda o=order, p=policy: self._collect(o, p)):
                    self._safely(order.name, lambda o=order, p=policy: self._head(o, p).write({'tries': 1, 'hold_reason': self.env._('Belum bisa dibaca, dan akan dicoba lagi. Rinciannya ada di log server.')}))
                self.env['ir.cron']._commit_progress(1)
            if len(ids) == BATCH:
                self.env.ref('clickerp_sales_attribution.cron_collect')._trigger()

    @api.model
    def _safely(self, name, work):
        try:
            with self.env.cr.savepoint():
                work()
            return True
        except Exception:
            _logger.exception('Kontribusi %s gagal diproses', name)
            return False

    @api.model
    def _finders(self, company):
        """Penemu Proyek Pasar diakui begitu proyeknya terverifikasi, walau belum ada pesanannya."""
        projects = self.env['clickerp.market.project'].sudo().search([('company_id', '=', company.id), ('verify_state', '=', 'verified'), ('parent_id', '=', False), ('first_touch_user_id', '!=', False)])
        known = self.env['clickerp.contribution'].sudo().search([('project_id', 'in', projects.ids), ('attribution_id', '=', False)]).project_id
        internal(self.env['clickerp.contribution'].sudo()).create([
            {'project_id': project.id, 'company_id': company.id, 'user_id': project.first_touch_user_id.id, 'kind_name': self.env._('Menemukan proyek'), 'source': 'project', 'happened_at': project.create_date,
             'evidence': self.env._('Pencatat pertama proyek %s, yang sudah terverifikasi.', project.code or project.name)} for project in projects - known])

    @api.model
    def _head(self, order, policy):
        company = order.company_id
        day = company._clickerp_local_day(order.date_order)
        return internal(self.sudo().with_company(company)).create({
            'order_id': order.id, 'company_id': company.id, 'partner_id': order.partner_id.commercial_partner_id.id, 'lead_id': order.opportunity_id.id, 'seller_id': order.user_id.id, 'date': day,
            'amount': order.currency_id._convert(order.amount_untaxed, company.currency_id, company, day), 'policy_version': policy.version, 'formula': policy._formula()})

    @api.model
    def _collect(self, order, policy):
        """Catat satu pesanan beserta semua buktinya."""
        rec = self._head(order, policy)
        rec._read_evidence(policy)
        rec._share()
        return rec

    def _refresh(self):
        """Baca ulang dokumennya, misalnya setelah penjual di pesanannya dibetulkan. Yang dicatat orang tetap ada."""
        self.ensure_one()
        rec, order = internal(self.sudo()), self.sudo().order_id
        policy, company = self.env['clickerp.contribution.policy']._for(rec.company_id), rec.company_id
        day = company._clickerp_local_day(order.date_order)
        rec.write({'lead_id': order.opportunity_id.id, 'seller_id': order.user_id.id, 'date': day, 'partner_id': order.partner_id.commercial_partner_id.id, 'policy_version': policy.version, 'formula': policy._formula(),
                   'amount': order.currency_id._convert(order.amount_untaxed, company.currency_id, company, day), 'hold_reason': False})
        rec.contribution_ids.filtered(lambda c: c.source != 'manual').unlink()
        rec._read_evidence(policy)
        rec._share()

    def _read_evidence(self, policy):
        rec, rows = self, []
        for kind in policy.kind_ids.filtered(lambda k: k.source != 'manual'):
            found = [row for row in getattr(rec, f'_from_{kind.source}')() if row[0] and not row[0].share and not row[0]._is_superuser()]
            if policy.who == 'team' and kind.source in SELLING:
                found = [row for row in found if row[0] == rec.seller_id or row[0].sudo().with_context(active_test=False).crm_team_member_ids]
            whole = sum(part for _user, part, _at, _why in found)
            for user, part, at, why in found:
                part = part / whole
                rows.append({'attribution_id': rec.id, 'company_id': rec.company_id.id, 'user_id': user.id, 'kind_id': kind.id, 'kind_name': kind.name, 'source': kind.source, 'weight': kind.weight, 'part': part,
                             'happened_at': at or rec.order_id.date_order, 'evidence': why, 'amount': rec.currency_id.round(rec.amount * kind.weight * part / 100)})
        internal(self.env['clickerp.contribution'].sudo()).create(rows)

    # --- sumber bukti: [(orang, bobot relatif, waktu, buktinya)]
    def _from_close(self):
        return [(self.seller_id, 1, self.order_id.date_order, self.env._('Penjual di pesanan %s.', self.order_id.name))]

    def _from_finder(self):
        lead = self.lead_id
        return [(lead.first_touch_user_id, 1, lead.create_date, self.env._('Mencatat peluang “%s” pertama kali.', lead.name))] if lead else []

    def _inquiries(self):
        lines = self.env['pi.inquiry.line'].search([('sale_line_id', 'in', self.order_id.order_line.ids)])
        return (lines.inquiry_id or self.env['pi.inquiry'].search([('lead_id', '=', self.lead_id.id)] if self.lead_id else [('id', '=', 0)])).filtered(lambda i: i.origin == 'customer')

    def _from_qualify(self):
        """PIC pertama Inquiry-nya. Mengganti PJ pelanggan ikut mengganti PIC, dan itu tidak memindahkan pekerjaan yang sudah dilakukan."""
        return self._merged([(ask.first_pic_id or ask.owner_id, 1, ask.create_date, self.env._('PIC %s.', ask.name)) for ask in self._inquiries()])

    def _changes(self, record):
        """Perpindahan pemegangnya. Riwayat peluang lain yang digabungkan ke sini tidak ikut, karena itu garis waktu yang berbeda."""
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', record._name), ('res_id', '=', record.id), ('kind', 'in', ('owner', 'merged'))], order='changed_at, id')
        merged = set(history.filtered(lambda h: h.kind == 'merged').mapped('create_date'))
        return [(h.changed_at, h.previous_owner_id.id, h.new_owner_id.id) for h in history if h.kind == 'owner' and h.create_date not in merged]

    def _from_develop(self):
        """Peluang yang berpindah tangan diakui menurut lamanya tiap orang memegangnya, sampai pesanannya jadi."""
        lead = self.lead_id
        if not lead:
            return []
        end = max(min(self.order_id.date_order, fields.Datetime.now()), lead.create_date)
        parts = sharing.held(self._changes(lead), lead.create_date, end, lead.user_id.id)
        days = max((end - lead.create_date).days, 0)
        return [(self.env['res.users'].browse(uid), part, lead.create_date, self.env._('Memegang peluangnya %(p)s%% dari %(d)s hari.', p=round(100 * part), d=days or 1)) for uid, part in parts.items() if part >= 0.05]

    def _from_quote(self):
        versions = self.env['clickerp.quotation.version'].search([('order_id', '=', self.order_id.id), ('sent_by', '!=', False)], order='revision, id')
        return self._merged([(v.sent_by, 1, v.sent_at, self.env._('Mengirim penawaran revisi %s.', v.revision)) for v in versions])

    def _from_demo(self):
        loans = self.env['clickerp.demo.loan'].search([('company_id', '=', self.company_id.id), ('partner_id.commercial_partner_id', '=', self.partner_id.id), ('state', 'in', ('out', 'done')), '|', ('order_id', '=', self.order_id.id), '&',
                                                       ('create_date', '>=', self.order_id.date_order - timedelta(days=180)), ('create_date', '<=', self.order_id.date_order)])
        wanted = self.order_id.order_line.product_id
        loans = loans.filtered(lambda l: l.order_id == self.order_id or l.line_ids.product_id & wanted)
        return self._merged([(loan.user_id, 1, loan.create_date, self.env._('Meminjamkan unit demo %s.', loan.display_name)) for loan in loans])

    def _from_relation(self):
        changes, owner = self._changes(self.partner_id), self.partner_id.user_id
        for at, before, _after in changes:
            if at > self.order_id.date_order:
                owner = self.env['res.users'].browse(before or [])
                break
        return [(owner, 1, self.order_id.date_order, self.env._('PJ pelanggannya saat pesanan dikonfirmasi.'))] if owner else []

    def _from_project(self):
        project = self.order_id.market_project_id or self.lead_id.market_project_id
        return [(project.first_touch_user_id, 1, project.create_date, self.env._('Pencatat pertama proyek %s.', project.code or project.name))] if project.confirmed else []

    @staticmethod
    def _merged(rows):
        """Beberapa bukti dari orang yang sama menjadi satu baris."""
        out = {}
        for user, part, at, why in rows:
            if user in out:
                out[user][0] += part
                out[user][2].append(why)
            else:
                out[user] = [part, at, [why]]
        return [(user, part, at, ' '.join(why[:3]) + (' …' if len(why) > 3 else '')) for user, (part, at, why) in out.items()]

    # ------------------------------------------------------------------ membagi
    def _unpaid(self):
        """{orang: sebab}. Yang tidak bisa menerima komisi: belum punya data karyawan, atau tidak ada di skema komisi yang berlaku. None bila perusahaan belum punya skema sama sekali."""
        plans = self.env['hcm.commission.plan'].sudo().search([('company_id', '=', self.company_id.id), ('date_from', '<=', self.date)]).filtered(lambda p: not p.date_to or p.date_to >= self.date)
        if not plans:
            return None
        out = {}
        for user in self.contribution_ids.user_id | self.share_ids.user_id:
            employee = self.env['hcm.commission.period']._seller(user, self.company_id)
            if not employee:
                out[user] = self.env._('%s belum punya data karyawan', user.name)
            elif not plans.filtered(lambda p, e=employee: p._names(e)):
                out[user] = self.env._('%s tidak ada di skema komisi', user.name)
        return out

    def _share(self):
        """Hitung ulang bagian tiap orang, lalu ajukan bila bagian orang lain cukup berarti."""
        self.ensure_one()
        rec = internal(self.sudo())
        policy, formula = self.env['clickerp.contribution.policy']._for(rec.company_id), rec.formula or {}
        if rec.state == 'pending':
            rec.approval_request_id._supersede(self.env._('Kontribusinya berubah, jadi dihitung ulang.'))
        rec.state = 'recorded'
        counted = rec.contribution_ids.filtered(lambda c: c.state == 'recorded')
        for kind, same in counted.filtered(lambda c: c.source == 'manual').grouped('kind_id').items():
            same.write({'part': 1 / len(same)})
            for row in same:
                row.amount = rec.currency_id.round(rec.amount * row.weight * row.part / 100)
        unpaid, rows, names, notes = rec._unpaid(), [], defaultdict(list), []
        for row in counted.filtered('weight'):
            if unpaid and row.user_id in unpaid and row.user_id != rec.seller_id:
                notes.append(unpaid[row.user_id])       # tetap diakui, tetapi bagiannya ikut ke penjual, bukan hilang
                continue
            rows.append((row.user_id.id, row.weight, row.part))
            names[row.user_id.id].append(row.kind_name)
        percent = sharing.percents(rows, rec.seller_id.id, formula.get('remainder', policy.remainder) == 'spread', formula.get('least', policy.least))
        hold = self.env._('Belum ada skema komisi, jadi cukup dicatat.') if unpaid is None else self.env._('%s, jadi kontribusinya diakui tanpa bagian komisi.', ' dan '.join(dict.fromkeys(notes))) if notes else False
        rec.write({'share_ids': [(5, 0, 0), *((0, 0, {'user_id': uid, 'percent': value, 'why': ', '.join(names[uid]) or self.env._('Penjualnya')}) for uid, value in sorted(percent.items(), key=lambda item: -item[1]))],
                   'people_ids': [(6, 0, list({rec.seller_id.id, *rec.contribution_ids.user_id.ids}))], 'others': 100 - percent.get(rec.seller_id.id, 0), 'hold_reason': hold})
        if policy.mode == 'propose' and unpaid is not None and rec.others >= policy.min_other and not rec._waiting():
            if not rec._judges():
                rec.hold_reason = self.env._('Belum ada penyetuju yang tidak ikut menerima bagian.')
            else:
                self._safely(rec.order_id.name, rec._ask_decision)

    def _waiting(self):
        return self.contribution_ids.filtered(lambda c: c.state == 'asked')

    def _ask_decision(self):
        """Angkanya dari sistem, jadi yang mengajukan juga sistem. Dengan begitu satu penyetuju yang tidak berkepentingan sudah cukup."""
        internal(self.sudo()).decision_note = False
        internal(self.with_user(SUPERUSER_ID))._submit_approval()

    def _judges(self):
        return self.env.ref(APPROVER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and not u._is_superuser() and self.company_id in u.company_ids) - self.sudo()._interested()

    def _tell_judges(self, row):
        for user in self._judges()[:3]:
            self.sudo().activity_schedule('clickerp_sales_attribution.activity_claim', user_id=user.id, summary=self.env._('Periksa kontribusi %s', row.user_id.name), note=row.evidence)

    def action_propose(self):
        """Manajer mengajukannya sendiri, misalnya saat aturannya “Catat saja”."""
        self.ensure_one()
        self.check_access('write')
        if self.state not in ('recorded', 'rejected'):
            raise UserError(self.env._('Pembagian ini sedang diajukan atau sudah diputuskan.'))
        if self._waiting():
            raise UserError(self.env._('Masih ada kontribusi yang menunggu diperiksa.'))
        if self.sudo()._unpaid() is None:
            raise guide_error(self.env, self.env._('Perusahaan ini belum punya Skema Komisi, jadi belum ada komisi yang bisa dibagi. Buat di Payroll ▸ Konfigurasi ▸ Skema Komisi.'),
                              'clickerp_hcm_commission.action_plan', self.env._('Buka Skema Komisi'), record=self)
        if not self.others and not self.agreed:
            raise UserError(self.env._('Seluruh bagiannya memang milik penjualnya, jadi tidak ada yang perlu diajukan.'))
        self._ask_decision()

    def action_refresh(self):
        self.ensure_one()
        self.check_access('write')
        self._check_changeable()
        self._refresh()

    def action_review_again(self):
        """Perubahan setelah disetujui melewati persetujuan lagi. Pembagian yang lama tetap berlaku sampai ada keputusan."""
        self.ensure_one()
        if self.state != 'approved' or not self.env.user.has_group('sales_team.group_sale_manager'):
            raise AccessError(self.env._('Hanya Manajer Penjualan yang bisa meminta peninjauan ulang.'))
        internal(self.sudo()).write({'state': 'recorded', 'decision_note': False})
        self.message_post(body=self.env._('Diminta ditinjau ulang oleh %s. Pembagian yang lama berlaku sampai ada keputusan.', self.env.user.name))

    def _cancel(self):
        rec = internal(self.sudo())
        if rec.state == 'pending':
            rec.approval_request_id._supersede(self.env._('Pesanannya dibatalkan.'))
        rec.state = 'cancelled'

    def _revive(self):
        """Pesanan yang batal lalu dikonfirmasi lagi. Pembagian yang pernah disetujui berlaku kembali."""
        rec = internal(self.sudo())
        if rec.agreed:
            rec.state = 'approved'
        else:
            rec._refresh()

    # ------------------------------------------------------------------ kait persetujuan
    def _approval_group(self):
        return APPROVER

    def _approval_category(self):
        return 'clickerp_sales_attribution.category_attribution'

    def _approval_amount(self):
        return self.amount

    def _approval_pending_state(self):
        return 'pending'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada penyetuju yang tidak ikut menerima bagian. Beri peran “Penyetuju Kontribusi Penjualan” kepada orang lain.')

    def _submit_approval(self, only=None):
        able = self._judges()
        return super()._submit_approval(only=able if only is None else able & only)

    def _on_approved(self, request, actor):
        if actor in self._interested():
            raise UserError(self.env._('Anda ikut dalam pesanan ini, jadi keputusannya harus diambil orang lain.'))
        if self._waiting():
            raise UserError(self.env._('Masih ada kontribusi yang menunggu diperiksa di “Siapa Mengerjakan Apa”.'))
        if self.total != 100:
            raise UserError(self.env._('Pembagiannya harus berjumlah 100%%. Sekarang %s%%.', self.total))
        rec = internal(self.sudo())
        unpaid = rec._unpaid() or {}
        wrong = [unpaid[s.user_id] for s in rec.share_ids if s.user_id in unpaid and s.user_id != rec.seller_id]
        if wrong or not all(s.employee_id for s in rec.share_ids):
            raise UserError(self.env._('Ada penerima yang tidak bisa menerima komisi: %s. Lengkapi dulu, atau hapus dari pembagiannya.', '; '.join(wrong) or self.env._('belum punya data karyawan')))
        rec.write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now(), 'people_ids': [(4, user.id) for user in rec.share_ids.user_id], 'hold_reason': False,
                   'agreed': [[s.user_id.id, s.employee_id.id, s.percent, s.why] for s in rec.share_ids], 'others': 100 - sum(rec.share_ids.filtered(lambda s: s.user_id == rec.seller_id).mapped('percent'))})
        skipped = rec._apply()
        text = ', '.join(f'{s.user_id.name} {s.percent}%' for s in rec.share_ids)
        self.env['pi.decision']._log('attribution', rec, 'approved', self.env._('Pembagian %(o)s: %(t)s', o=rec.order_id.name, t=text), reason=rec.decision_note, approval=request, user=actor,
                                     evidence={'shares': {s.user_id.id: s.percent for s in rec.share_ids}, 'version': rec.policy_version})
        body = self.env._('Pembagiannya disetujui %(who)s: %(text)s.', who=actor.name, text=text)
        if skipped:
            body += ' ' + self.env._('Tidak diterapkan ke %s, karena komisinya sudah diperiksa atau pembagiannya diisi tangan.', ', '.join(skipped.mapped('name')))
        rec.message_post(body=body, partner_ids=(rec.share_ids.user_id | rec.seller_id).filtered('active').partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _apply(self):
        """Terapkan ke faktur yang sudah terbit. Yang komisinya sedang diperiksa dicoba lagi bila periodenya ditarik."""
        rec = internal(self.sudo())
        skipped = rec.order_id.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')._split_by_contribution()
        rec.unapplied = bool(skipped)
        return skipped

    def _on_refused(self, request, actor):
        if actor in self._interested():
            raise UserError(self.env._('Anda ikut dalam pesanan ini, jadi keputusannya harus diambil orang lain.'))
        if not (self.decision_note or '').strip():
            raise UserError(self.env._('Tulis alasannya di “Catatan Keputusan”, lalu klik “Tolak”.'))
        rec = internal(self.sudo())
        if rec.agreed:      # yang ditolak perubahannya; pembagian sebelumnya tetap berlaku
            rec.write({'state': 'approved', 'share_ids': [(5, 0, 0), *((0, 0, {'user_id': user, 'percent': percent, 'why': why}) for user, _employee, percent, why in rec.agreed)]})
        else:
            rec.state = 'rejected'
        rec.write({'approved_by': actor.id, 'approved_at': self.env.cr.now()})
        self.env['pi.decision']._log('attribution', self, 'rejected', self.env._('Pembagian %s tidak diubah', self.order_id.name) if rec.agreed else self.env._('Komisi %s tetap untuk penjualnya', self.order_id.name), reason=self.decision_note, approval=request, user=actor)
        self.message_post(body=self.env._('Ditolak %(who)s: %(why)s', who=actor.name, why=self.decision_note), message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_cancelled(self, request):
        internal(self).write({'state': 'recorded'})

    def _decide(self, approve):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'pending':
            raise UserError(self.env._('Pembagian ini sudah diputuskan.'))
        if not self.can_decide:
            raise AccessError(self.env._('Anda bukan penyetuju yang ditunggu.'))
        return self.approval_request_id.action_approve() if approve else self.approval_request_id.action_refuse()

    def action_approve(self):
        return self._decide(True)

    def action_reject(self):
        return self._decide(False)

    def action_add(self):
        self.ensure_one()
        self._check_changeable()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Catat Kontribusi'), 'res_model': 'clickerp.contribution', 'views': [(self.env.ref('clickerp_sales_attribution.view_contribution_claim').id, 'form')], 'target': 'new',
                'context': {'default_attribution_id': self.id, 'default_company_id': self.company_id.id, 'default_user_id': self.env.uid}}


class AttributionShare(models.Model):
    _name = 'clickerp.attribution.share'
    _description = 'Bagian Kontribusi'
    _order = 'percent desc, id'

    attribution_id = fields.Many2one('clickerp.attribution', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='attribution_id.company_id', store=True)
    user_id = fields.Many2one('res.users', 'Orangnya', required=True, domain="[('share', '=', False)]", ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', compute='_compute_employee_id', compute_sudo=True)
    percent = fields.Integer('Bagian (%)', required=True)
    why = fields.Char('Karena', readonly=True)

    _once = models.Constraint('unique(attribution_id, user_id)', 'Orang yang sama cukup satu baris.')
    _range = models.Constraint('CHECK(percent BETWEEN 1 AND 100)', 'Bagian antara 1 dan 100 persen.')

    @api.depends('user_id')
    def _compute_employee_id(self):
        for rec in self:
            rec.employee_id = self.env['hcm.commission.period']._seller(rec.user_id, rec.company_id)

    def _guard(self):
        if not is_internal(self.env) and self.filtered(lambda s: not s.attribution_id.can_decide):
            raise AccessError(self.env._('Pembagiannya hanya bisa diubah penyetuju yang sedang ditunggu.'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._guard()
        return records

    def write(self, vals):
        self._guard()
        res = super().write(vals)
        self._guard()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_guard(self):
        self._guard()

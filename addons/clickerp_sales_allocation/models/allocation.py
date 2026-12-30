"""Pembagi prospek. Setiap keputusan menyimpan semua calonnya, sebab yang tidak dipilih, dan aturan yang dipakai.

Dalam mode bayangan hasilnya hanya dicatat. Dijalankan lewat pekerjaan terjadwal, jadi pembuatan Inquiry tidak pernah menunggu atau gagal karenanya."""
import logging
from collections import Counter, defaultdict
from datetime import UTC, datetime, time, timedelta
from html import unescape
from zoneinfo import ZoneInfo

from psycopg2 import OperationalError
from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, LockError, UserError
from odoo.fields import Domain
from odoo.tools import html2plaintext

from odoo.addons.clickerp_guide.navigation import guide_note
from odoo.addons.clickerp_pi_core.models.util import pi_timezone

from ..lib import queue, scoring
from .policy import MANAGER, RUNNING, SPLIT
from .workload import STEPS

_logger = logging.getLogger(__name__)
OUTCOMES = [('picked', 'Dibagi'), ('owned', 'Tetap ke PJ-nya'), ('project', 'Ke PJ Proyek'), ('nobody', 'Belum Ada yang Bisa'), ('error', 'Gagal Dihitung')]
WHY = [('ok', 'Memenuhi syarat'), ('off', 'Tidak ikut menerima prospek'), ('away', 'Sedang tidak tersedia'), ('full', 'Bebannya sudah penuh'), ('daily', 'Batas hariannya tercapai'), ('rule', 'Bukan pemegang bidangnya'),
       ('refused', 'Pelanggan tidak ingin dilayaninya')]
BATCH = 100
CONTACT = ('email_normalized', 'phone_sanitized')
TRIES = 5
FRESH = timedelta(minutes=5)       # peluang atau kontak yang lahir bersama Inquiry-nya bukan urusan lama


class AllocationDecision(models.Model):
    _name = 'clickerp.allocation.decision'
    _description = 'Usulan Pembagian Prospek'
    _order = 'asked_at desc, id desc'
    _rec_name = 'inquiry_id'

    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    asked_at = fields.Datetime('Masuk', required=True, readonly=True, index=True)
    partner_id = fields.Many2one(related='inquiry_id.partner_id', string='Pelanggan')
    outcome = fields.Selection(OUTCOMES, 'Hasil', required=True, readonly=True, index=True)
    picked_id = fields.Many2one('res.users', 'Usulan Sistem', readonly=True, index=True)
    first_owner_id = fields.Many2one('res.users', 'Pemegang Saat Masuk', readonly=True)
    handler_id = fields.Many2one('res.users', 'Yang Menangani', compute='_compute_handler_id', store=True, index=True, compute_sudo=True, help='Pemegangnya sekarang, juga bila peluang atau Inquiry-nya sudah dialihkan.')
    tries = fields.Integer(readonly=True)
    same = fields.Boolean('Sama', compute='_compute_same', store=True)
    reason = fields.Char('Sebabnya', readonly=True)
    candidate_ids = fields.One2many('clickerp.allocation.candidate', 'decision_id', 'Calon', readonly=True)
    cost = fields.Float('Jatah Terpakai', readonly=True, default=1.0)
    policy_version = fields.Integer('Versi Rumus Indeks', readonly=True)
    settings = fields.Json('Isi Aturan', readonly=True)
    settled_id = fields.Many2one('res.users', 'Diserahkan ke', readonly=True, index='btree_not_null')
    settled_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    settled_at = fields.Datetime('Diputuskan', readonly=True)
    pending = fields.Boolean('Menunggu Keputusan', compute='_compute_pending', search='_search_pending')
    can_make_rule = fields.Boolean(compute='_compute_can_make_rule')
    blocked_by_rule = fields.Boolean(compute='_compute_can_make_rule', help='Yang menanganinya ditolak oleh aturan khusus yang sudah ada.')

    _once = models.Constraint('unique(inquiry_id)', 'Inquiry ini sudah punya usulan.')

    @api.depends('inquiry_id')
    def _compute_display_name(self):
        for rec in self:        # manajer yang tidak membaca Inquiry tetap melihat nomornya
            rec.display_name = rec.sudo().inquiry_id.name or ''

    @api.depends('first_owner_id', 'inquiry_id.owner_id', 'inquiry_id.lead_id.user_id')
    def _compute_handler_id(self):
        """Peluang dan Inquiry bisa dialihkan sendiri-sendiri. Yang sudah berubah sejak masuk itulah yang berlaku."""
        for rec in self:
            seller = rec.inquiry_id.lead_id.user_id
            rec.handler_id = seller if seller and seller != rec.first_owner_id else rec.inquiry_id.owner_id

    @api.depends('picked_id', 'handler_id')
    def _compute_same(self):
        for rec in self:
            rec.same = bool(rec.picked_id) and rec.picked_id == rec.handler_id

    @api.depends('outcome', 'same', 'handler_id', 'candidate_ids.why')
    def _compute_can_make_rule(self):
        for rec in self:
            differs = rec.outcome in ('picked', 'nobody') and not rec.same and bool(rec.handler_id)
            rec.blocked_by_rule = differs and any(c.why == 'rule' for c in rec.candidate_ids if c.user_id == rec.handler_id)
            rec.can_make_rule = differs and not rec.blocked_by_rule

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Usulan dihitung sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('Usulan yang sudah tercatat tidak diubah.'))
        return super().write(vals)

    # ------------------------------------------------------------------ mode dibantu: atasan yang memutuskan
    @api.model
    def _pending_domain(self):
        """Hanya usulan sejak mode Dibantu menyala, yang orangnya berbeda dan Inquiry-nya masih berjalan."""
        parts = [[('company_id', '=', p.company_id.id), ('asked_at', '>=', p.assist_since)] for p in self.env['clickerp.allocation.policy'].sudo().search([('mode', '=', 'assist'), ('assist_since', '!=', False)])]
        return Domain.OR(parts) & Domain([('picked_id.active', '=', True), ('same', '=', False), ('settled_at', '=', False), ('inquiry_id.state', 'not in', ('won', 'lost', 'cancelled'))])

    @api.depends('same', 'settled_at', 'picked_id', 'inquiry_id.state')
    def _compute_pending(self):
        waiting = self.sudo().filtered_domain(self._pending_domain())
        for rec in self:
            rec.pending = rec.sudo() in waiting

    def _search_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        # Dicari sebagai sistem: manajer yang tidak membaca Inquiry tetap bisa menyaringnya. Hak atas usulannya sendiri tetap berlaku.
        return [('id', 'in' if True in value else 'not in', self.sudo()._search(self._pending_domain()))]

    def _may_settle(self, user):
        """Manajer Penjualan untuk semua orang, ketua tim untuk orang yang dipimpinnya."""
        self.ensure_one()
        return self.env.user.has_group(MANAGER) or user.id in self.env['clickerp.sales.report.access'].with_company(self.sudo().company_id)._led_user_ids()

    def action_accept(self):
        for rec in self:
            rec._settle(rec.sudo().picked_id)

    def action_keep(self):
        """Tetap di yang menanganinya. Juga keputusan, supaya tidak ditanyakan lagi."""
        for rec in self:
            rec._settle(rec.sudo().handler_id)

    def _settle(self, user):
        """Inquiry dan peluangnya berpindah. PJ kontak pelanggannya tidak disentuh: itu punya persetujuannya sendiri."""
        self.ensure_one()
        rec, _ = self.sudo(), self.env._
        if not (self._may_settle(user) and (user == rec.picked_id or self._may_settle(rec.picked_id))):
            raise AccessError(_('Yang menyerahkan prospek adalah Manajer Penjualan, atau ketua tim untuk anggotanya.'))
        rec.env['clickerp.allocation.policy']._for(rec.company_id).lock_for_update()
        rec.invalidate_recordset(['settled_at', 'same'])
        if not rec.pending:
            raise UserError(_('Usulan ini tidak lagi menunggu keputusan. Muat ulang halamannya.'))
        inquiry, before, follows = rec.inquiry_id, rec.handler_id, user == rec.picked_id
        rec.write({'settled_id': user.id, 'settled_by_id': self.env.uid, 'settled_at': fields.Datetime.now()})
        if rec.outcome == 'picked' and not follows:      # gilirannya berpindah ke yang benar-benar menerima
            profiles = rec.env['clickerp.sales.capacity'].search([('company_id', '=', rec.company_id.id), ('user_id', 'in', (rec.picked_id | user).ids)])
            for profile in profiles:
                profile.credit += rec.cost if profile.user_id == rec.picked_id else -rec.cost
        if user != before:
            context = {'ownership_reason': _('Pembagian prospek'), 'mail_activity_quick_update': True}
            inquiry.with_context(**context).owner_id = user
            inquiry.lead_id.with_context(**context).user_id = user
            if user != self.env.user:
                inquiry.with_context(**context).activity_schedule('mail.mail_activity_data_todo', user_id=user.id, date_deadline=rec.company_id._clickerp_local_day() + timedelta(days=1), summary=_('Prospek baru untuk Anda'),
                                                                  note=_('Diserahkan %s. Balas pelanggannya lebih dulu.', self.env.user.name))
        text = _('Diserahkan ke %(u)s, sesuai usulan.', u=user.name) if follows else _('Tetap ditangani %(u)s. Usulannya %(p)s.', u=user.name, p=rec.picked_id.name) if user == before else _('Diserahkan ke %(u)s. Usulannya %(p)s.', u=user.name, p=rec.picked_id.name)
        inquiry.message_post(body=text, author_id=self.env.user.partner_id.id)
        rec._nudge(rec.company_id)

    @api.model
    def _nudge(self, company):
        """Satu pengingat selama ada yang menunggu, dan hilang sendiri setelah semuanya diputuskan."""
        policy, kind = self.env['clickerp.allocation.policy'].sudo()._for(company), self.env.ref('clickerp_sales_allocation.activity_pending', raise_if_not_found=False)
        if not kind:
            return
        open_ones, waiting = policy.activity_ids.filtered(lambda a: a.activity_type_id == kind), self.sudo().search_count([('company_id', '=', company.id), ('pending', '=', True)], limit=1)
        if waiting and not open_ones and policy._person():
            policy.with_context(mail_activity_quick_update=True).activity_schedule('clickerp_sales_allocation.activity_pending', date_deadline=company._clickerp_local_day(), user_id=policy._person().id,
                                                                                     summary=self.env._('Ada prospek yang menunggu diserahkan'), note=guide_note(self.env, self.env._('Saring “Menunggu Keputusan” di CRM ▸ Laporan ▸ Usulan Pembagian.'), 'clickerp_sales_allocation.action_decision', self.env._('Buka Usulan Pembagian'), policy._person()))
        elif not waiting:
            open_ones.unlink()

    def _others(self):
        """Dua calon berikutnya, supaya atasan punya pembanding tanpa membuka layar lain."""
        rows = self.candidate_ids.filtered(lambda c: c.why == 'ok' and c.user_id != self.picked_id and c.user_id != self.handler_id)[:2]
        return ', '.join(self.env._('%(u)s (beban %(b)s%%)', u=row.user_id.name, b=round(row.used)) for row in rows)

    # ------------------------------------------------------------------ usulan yang keliru menjadi aturan
    def action_make_rule(self):
        """Aturan Khusus baru, terisi kebutuhan dan sales yang menanganinya. Kotanya tidak diisikan: semua syarat harus terpenuhi, jadi aturannya akan diam-diam terbatas di kota itu."""
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Aturan khusus dibuat Manajer Penjualan.'))
        needs, channel = self._needs(), self.sudo().inquiry_id.channel_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Khusus dari %s', self.display_name), 'res_model': 'clickerp.allocation.rule', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_company_id': self.company_id.id, 'default_name': needs[0] if needs else channel.name, 'default_keywords': ', '.join(needs), 'default_user_ids': [(6, 0, self.handler_id.ids)],
                            **({'default_channel_ids': [(6, 0, channel.ids)]} if channel and not needs else {})}}      # manajer yang tidak membaca Inquiry juga tidak boleh menulis kanalnya

    def action_open_blocking_rule(self):
        """Aturan yang menolaknya. Menambah aturan kedua tidak menolong, karena semua aturan "Hanya mereka" berlaku bersamaan."""
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Aturan khusus dibuat Manajer Penjualan.'))
        ask = self.sudo()._ask(self.sudo().inquiry_id, self.env['clickerp.allocation.policy']._for(self.company_id))
        rules = self.env['clickerp.allocation.rule'].search([('company_id', '=', self.company_id.id), ('kind', '=', 'must')]).filtered(lambda r: r._fits(ask) and self.handler_id not in r.user_ids)
        if not rules:
            raise UserError(self.env._('Aturannya sudah diubah atau diarsipkan sejak usulan ini dibuat. Usulan berikutnya memakai aturan yang sekarang.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Khusus'), 'res_model': 'clickerp.allocation.rule', 'res_id': rules[:1].id, 'views': [(False, 'form')], 'target': 'current'}

    def _needs(self):
        """Nama barang yang diminta. Koma memisahkan kata di aturan, jadi hanya bagian sebelum koma yang dipakai."""
        names = [line.name.split(',')[0].strip() for line in self.sudo().inquiry_id.line_ids if line.name]
        return list({name.casefold(): name for name in names if name}.values())[:5]

    # ------------------------------------------------------------------ antrean
    @api.model
    def _cron_decide(self):
        """Inquiry yang belum punya usulan, berurutan sejak mode bayangan menyala. Satu yang gagal tidak menahan yang lain."""
        for policy in self.env['clickerp.allocation.policy'].sudo().search([('mode', 'in', RUNNING)]):
            failed = self.sudo().search([('company_id', '=', policy.company_id.id), ('outcome', '=', 'error'), ('tries', '<', TRIES), ('write_date', '<', fields.Datetime.now() - timedelta(hours=1))], limit=BATCH)
            waiting = self._waiting(policy, BATCH)
            for inquiry in failed.inquiry_id | waiting:
                before = failed.filtered(lambda d, i=inquiry: d.inquiry_id == i)
                try:
                    with self.env.cr.savepoint():
                        before.unlink()
                        self._decide(inquiry, policy)
                except UniqueViolation:       # proses lain sudah mencatatnya
                    continue
                except (LockError, OperationalError):       # aturannya sedang dipakai proses lain: dicoba lagi pada giliran berikutnya
                    self.env['ir.cron']._commit_progress()
                    self.env.ref('clickerp_sales_allocation.cron_decide')._trigger(fields.Datetime.now() + timedelta(minutes=2))
                    break
                except Exception:
                    _logger.exception('Usulan pembagian untuk %s gagal dihitung', inquiry.name)
                    if before:
                        before.tries += 1
                    else:
                        self.sudo().create({'inquiry_id': inquiry.id, 'company_id': policy.company_id.id, 'asked_at': inquiry.create_date, 'outcome': 'error', 'first_owner_id': inquiry.owner_id.id, 'tries': 1,
                                            'reason': self.env._('Belum bisa dihitung, dan akan dicoba lagi. Rinciannya ada di log server.')})
                self.env['ir.cron']._commit_progress(1)
                if policy.mode not in RUNNING:
                    break
            if len(waiting) == BATCH and policy.mode in RUNNING:
                self.env.ref('clickerp_sales_allocation.cron_decide')._trigger()
            if policy.mode == 'assist':
                self._nudge(policy.company_id)

    @api.model
    def _waiting(self, policy, limit):
        self.env.flush_all()
        self.env.cr.execute("""SELECT i.id FROM pi_inquiry i WHERE i.company_id = %s AND i.origin = 'customer' AND i.create_date >= %s AND i.state != 'cancelled'
                               AND NOT EXISTS (SELECT 1 FROM clickerp_allocation_decision d WHERE d.inquiry_id = i.id) ORDER BY i.id LIMIT %s""", [policy.company_id.id, policy.shadow_since, limit])
        return self.env['pi.inquiry'].sudo().browse([row[0] for row in self.env.cr.fetchall()])

    # ------------------------------------------------------------------ memutuskan
    @api.model
    def _decide(self, inquiry, policy):
        """Satu Inquiry, satu keputusan. Aturan perusahaan dikunci selama menghitung, supaya dua proses tidak memakai jatah yang sama."""
        company = policy.company_id
        self = self.sudo().with_company(company).with_context(allowed_company_ids=company.ids)
        policy = policy.with_env(self.env)
        policy.lock_for_update()
        if self.search_count([('inquiry_id', '=', inquiry.id)], limit=1):
            return self.browse()
        inquiry = inquiry.with_env(self.env)
        base = {'inquiry_id': inquiry.id, 'company_id': company.id, 'asked_at': inquiry.create_date, 'first_owner_id': inquiry.owner_id.id, 'policy_version': policy.version, 'settings': {**{name: policy[name] for name in SPLIT}, 'curve': [(p.used, p.factor) for p in policy.curve_ids]}}
        kept = self._kept(inquiry, policy)
        if kept:
            outcome, user, reason = kept
            return self.create({**base, 'outcome': outcome, 'picked_id': user.id, 'reason': reason})
        ask = self._ask(inquiry, policy)
        rows = self._candidates(inquiry, policy, ask)
        able = {row['user_id']: row for row in rows if row['why'] == 'ok'}
        portion = queue.shares({uid: row['weight'] for uid, row in able.items()}, policy.least_share / 100, policy.most_share / 100)
        profiles = self.env['clickerp.sales.capacity'].search([('company_id', '=', company.id), ('user_id', 'in', list(portion))]).grouped(lambda p: p.user_id.id)
        winner, credits = queue.choose({uid: p.credit for uid, p in profiles.items()}, portion, {uid: fields.Datetime.to_string(p.last_picked) if p.last_picked else '' for uid, p in profiles.items()}, inquiry.id, ask['cost'])
        for uid, row in able.items():
            row.update(share=100 * portion.get(uid, 0.0), credit_before=profiles[uid].credit, credit_after=credits.get(uid, 0.0), picked=uid == winner)
        for uid, credit in credits.items():
            profiles[uid].write({'credit': credit, **({'last_picked': self.env.cr.now()} if uid == winner else {})})
        reason = self._explain(able[winner], len(able)) if winner else self.env._('Tidak ada sales yang memenuhi syarat. Lihat sebabnya per orang.')
        return self.create({**base, 'outcome': 'picked' if winner else 'nobody', 'picked_id': winner, 'reason': reason, 'cost': ask['cost'], 'candidate_ids': [(0, 0, row) for row in rows]})

    @api.model
    def _kept(self, inquiry, policy):
        """Yang tidak dibagi: permintaan proyek yang sudah ada PJ-nya, dan pelanggan yang sudah dilayani seseorang."""
        _, partner, start, company = self.env._, inquiry.partner_id.commercial_partner_id, inquiry.create_date, policy.company_id
        project = self._project_of(inquiry) if policy.project_rule else None
        if project:
            return 'project', project.user_id, _('Permintaannya terkait proyek yang dipegang %s.', project.user_id.name)
        lead = inquiry.lead_id
        if lead.create_date < start - FRESH or self.search_count([('inquiry_id.lead_id', '=', lead.id)], limit=1):
            user = self._serving(lead)
            if user.active and user not in partner.owner_refused_ids:
                return 'owned', user, _('Peluangnya sudah dikerjakan %s sebelum Inquiry ini.', user.name)
        owner = self._owner_before(partner, start) if partner else self.env['res.users']
        if owner.active and owner not in partner.owner_refused_ids:
            live, day = self.env['clickerp.customer.protection']._live_for(partner, company).get(partner.id), company._clickerp_local_day(start)
            # Penawaran yang lahir dari Inquiry ini sendiri bukan perlindungan lama
            live = live and live.filtered(lambda p: p.date_from < day or (p.date_from == day and (not (doc := p.order_id or p.move_id) or doc.create_date < start)))
            if live:
                return 'owned', owner, _('Pelanggan ini dipegang %(u)s %(t)s.', u=owner.name, t=live._text())
            if policy.owned_rule == 'any':
                return 'owned', owner, _('Pelanggan ini sudah punya PJ, yaitu %s.', owner.name)
        if partner:
            same = [('partner_id.commercial_partner_id', '=', partner.id)]
        else:
            same = [(name, '=', lead[name]) for name in CONTACT if lead[name]]
            same = ['|'] * (len(same) - 1) + same
        if not same:
            return None
        other = self.env['crm.lead'].search([*same, ('won_status', '=', 'pending'), ('id', '!=', lead.id), ('create_date', '<', start), ('user_id.active', '=', True), ('company_id', 'in', (False, company.id))], order='create_date desc', limit=1)
        user = self._serving(other)
        if not user.active or user in partner.owner_refused_ids:
            return None
        return 'owned', user, _('Pelanggan ini sedang dilayani %s untuk permintaan lain.', user.name) if partner else _('Email atau nomornya sama dengan permintaan yang sedang dilayani %s.', user.name)

    @api.model
    def _project_of(self, inquiry):
        """Proyek yang ditautkan orang, atau proyek terverifikasi yang sangat mungkin cocok."""
        project = inquiry.market_project_id or inquiry.market_match_ids.filtered(lambda m: m.state == 'open' and m.level in ('exact', 'high') and m.project_id.confirmed).project_id[:1]
        return project if project.user_id.active and project.stage not in ('closed', 'cancelled') else None

    @api.model
    def _serving(self, lead):
        """Siapa yang melayaninya seandainya usulan sebelumnya dijalankan. Tanpa usulan, pemegang peluangnya."""
        last = self.search([('inquiry_id.lead_id', '=', lead.id), ('outcome', '=', 'picked')], limit=1) if lead else self.browse()
        return last.settled_id or last.picked_id or lead.user_id

    @api.model
    def _owner_before(self, partner, moment):
        """PJ sebelum permintaan ini masuk. Kontak yang dibuat bersama Inquiry-nya bukan kepemilikan lama."""
        changes = self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', partner.id), ('kind', '=', 'owner')], order='changed_at, id')
        return self.env['res.users'].browse(self._owner_at([(h.changed_at, h.previous_owner_id.id) for h in changes], partner, moment) or [])

    @api.model
    def _owner_at(self, changes, partner, moment):
        """changes: [(waktu, id PJ sebelumnya)], yang paling lama lebih dulu. Riwayat dicatat sampai detik saja."""
        for changed_at, before in changes:
            if changed_at >= moment.replace(microsecond=0) or (not before and changed_at >= moment - FRESH):
                return before or None
        return partner.user_id.id if changes or partner.create_date < moment - FRESH else None

    @api.model
    def _ask(self, inquiry, policy):
        lead, partner = inquiry.lead_id, inquiry.partner_id
        text = ' '.join(part for part in (*inquiry.line_ids.mapped('name'), inquiry.note, inquiry.purpose_text, html2plaintext(lead.description or '')) if part)
        place = inquiry.location or ' '.join(part for part in (partner.city, partner.state_id.name, lead.city, lead.state_id.name) if part)
        big = policy.complex_amount and max(inquiry.budget, sum(inquiry.line_ids.mapped('budget')), lead.expected_revenue) >= policy.complex_amount
        return {'text': unescape(text).casefold(), 'place': place.casefold(), 'channel': inquiry.channel_id.id, 'cost': 2.0 if big else 1.0}

    @api.model
    def _candidates(self, inquiry, policy, ask):
        """[baris calon]. Syarat diperiksa dulu; indeks yang rendah tidak pernah menjadi alasan ditolak."""
        company, partner = policy.company_id, inquiry.partner_id.commercial_partner_id
        profiles = self.env['clickerp.sales.capacity']._ensure(company)
        rules = self.env['clickerp.allocation.rule'].search([('company_id', '=', company.id)]).filtered(lambda r: r._fits(ask))
        must, prefer = rules.filtered(lambda r: r.kind == 'must'), rules.filtered(lambda r: r.kind == 'prefer').user_ids
        loads, today = self._loads(company, profiles.user_id.ids, inquiry), self._today_counts(company)
        scores = {p.user_id.id: p.score if p.scored else None for p in profiles}
        known = [scores[p.user_id.id] for p in profiles if p.receives and p.scored]
        average, curve, rows = sum(known) / len(known) if known else None, [(p.used, p.factor) for p in policy.curve_ids], []
        for profile in profiles:
            user = profile.user_id
            points = loads[user.id]
            used = 100 * points / profile.full_points if profile.full_points else 100.0
            room = scoring.on_curve(curve, used) / 100
            index = queue.trusted(scores[user.id], average, profile.confidence)
            performance = queue.push(index, average, float(policy.perf_push))
            expertise = 1 + policy.prefer_boost / 100 if user in prefer else 1.0
            limit = profile.daily_max or policy.daily_max
            why, note = 'ok', False
            if not profile.receives:
                why = 'off'
            elif profile.presence != 'ready':
                why, note = 'away', ' '.join(part for part in (dict(profile._fields['presence']._description_selection(self.env))[profile.presence] + '.', profile.presence_note) if part)
            elif must and any(user not in rule.user_ids for rule in must):
                why, note = 'rule', ', '.join(must.mapped('name'))
            elif user in partner.owner_refused_ids:
                why = 'refused'
            elif room <= 0:
                why = 'full'
            elif limit and today.get(user.id, 0) >= limit:
                why, note = 'daily', self.env._('%(a)s dari %(b)s', a=today.get(user.id, 0), b=limit)
            rows.append({'user_id': user.id, 'why': why, 'note': note, 'index': scores[user.id] or 0.0, 'indexed': scores[user.id] is not None, 'used': used, 'performance': performance, 'capacity': room, 'expertise': expertise,
                         'weight': performance * room * expertise if why == 'ok' else 0.0, 'credit_before': profile.credit, 'credit_after': profile.credit, 'last_picked': profile.last_picked})
        return rows

    @api.model
    def _loads(self, company, ids, inquiry):
        """Beban seandainya semua usulan sebelumnya memang dijalankan. Permintaan yang sedang dibagi belum dihitung milik siapa pun."""
        policy = self.env['clickerp.allocation.policy']._for(company)

        def key(row):
            return ('lead', row.lead_id.id) if row.lead_id else ('ask', row.id)
        moved = self.search([('company_id', '=', company.id), ('inquiry_id.state', 'not in', ('won', 'lost', 'cancelled')), ('picked_id', '!=', False)], order='id')
        asks = moved.inquiry_id
        # Pemegang sebenarnya bisa siapa saja, termasuk yang mencatatkan Inquiry-nya dan bukan anggota tim
        cases, _dead = self.env['clickerp.sales.workload']._open_cases(company, {*ids, *asks.owner_id.ids, *asks.lead_id.user_id.ids})
        holders = defaultdict(list)
        for uid, own in cases.items():
            for case in own:
                holders[case].append(uid)
        target = {key(decision.inquiry_id): (decision.settled_id or decision.picked_id).id for decision in moved}
        target[key(inquiry)] = None
        for case, uid in target.items():
            steps = [cases[holder].pop(case) for holder in holders.get(case, ())]
            if uid and steps:
                cases[uid][case] = max(steps, key=STEPS.index)
        weight = {step: policy[f'p_{step}'] for step in STEPS}
        return defaultdict(float, {uid: sum(weight[step] for step in cases[uid].values()) for uid in ids})

    @api.model
    def _today_counts(self, company):
        zone = ZoneInfo(str(pi_timezone(self.env, company)))
        start = datetime.combine(company._clickerp_local_day(), time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
        return Counter((d.settled_id or d.picked_id).id for d in self.search([('company_id', '=', company.id), ('outcome', '=', 'picked'), ('create_date', '>=', start)]))

    @api.model
    def _explain(self, row, count):
        _ = self.env._
        parts = [_('bebannya %s%%', round(row['used']))]
        if row['indexed']:
            parts.insert(0, _('indeksnya %s', f'{row["index"]:.0f}'))
        if row['expertise'] > 1:
            parts.append(_('memegang bidangnya'))
        return _('Gilirannya, dari %(n)s calon: %(why)s, dan bagiannya %(s)s%% dari prospek.', n=count, why=', '.join(parts), s=round(row['share']))

    @api.model
    def _remind(self, company):
        """Dua minggu setelah bayangan menyala, manajer diingatkan sekali untuk membandingkan hasilnya."""
        policy = self.env['clickerp.allocation.policy']._for(company)
        if policy.mode not in RUNNING or not policy.review_on or policy.review_on > company._clickerp_local_day():
            return
        person = policy._person()
        if person:
            policy.activity_schedule('clickerp_sales_allocation.activity_review', date_deadline=company._clickerp_local_day(), user_id=person.id, summary=self.env._('Tinjau hasil pembagian bayangan'),
                                     note=guide_note(self.env, self.env._('Bandingkan usulan sistem dengan pembagian yang sebenarnya di CRM ▸ Laporan ▸ Perbandingan Pembagian.'), 'clickerp_sales_allocation.action_compare', self.env._('Buka Perbandingan Pembagian'), person))
            policy.review_on = False


class AllocationCandidate(models.Model):
    _name = 'clickerp.allocation.candidate'
    _description = 'Calon Penerima Prospek'
    _order = 'picked desc, weight desc, id'

    decision_id = fields.Many2one('clickerp.allocation.decision', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='decision_id.company_id', store=True)
    user_id = fields.Many2one('res.users', 'Sales', required=True, readonly=True, index=True)
    picked = fields.Boolean('Diusulkan', readonly=True)
    why = fields.Selection(WHY, 'Syarat', required=True, readonly=True)
    note = fields.Char('Keterangan', readonly=True)
    indexed = fields.Boolean(readonly=True)
    index = fields.Float('Indeks', readonly=True, digits=(5, 1))
    used = fields.Float('Beban (%)', readonly=True, digits=(6, 0))
    performance = fields.Float('Indeks ×', readonly=True, digits=(4, 2), help='Di atas 1 bila indeksnya di atas rata-rata tim.')
    capacity = fields.Float('Ruang ×', readonly=True, digits=(4, 2), help='Makin penuh, makin kecil.')
    expertise = fields.Float('Bidang ×', readonly=True, digits=(4, 2), help='Di atas 1 bila ia didahulukan oleh Aturan Khusus.')
    weight = fields.Float('Bobot', readonly=True, digits=(6, 3))
    share = fields.Float('Bagian (%)', readonly=True, digits=(5, 1))
    credit_before = fields.Float('Jatah Sebelum', readonly=True, digits=(12, 9))
    credit_after = fields.Float('Jatah Sesudah', readonly=True, digits=(12, 9))
    last_picked = fields.Datetime('Terakhir Diusulkan', readonly=True)
    can_choose = fields.Boolean(compute='_compute_can_choose')

    _once = models.Constraint('unique(decision_id, user_id)', 'Satu calon cukup satu baris.')

    @api.depends('decision_id.pending', 'user_id')
    def _compute_can_choose(self):
        for rec in self:
            rec.can_choose = rec.decision_id.pending and rec.user_id.active and rec.user_id != rec.decision_id.handler_id

    def action_choose(self):
        self.ensure_one()
        self.decision_id._settle(self.sudo().user_id)


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    allocation_note = fields.Char(compute='_compute_allocation_note')

    @api.depends('owner_id', 'state')
    @api.depends_context('uid')
    def _compute_allocation_note(self):
        """Hanya untuk atasan yang boleh memutuskan. Sales tidak melihat apa pun."""
        found = {d.inquiry_id.id: d for d in self.env['clickerp.allocation.decision'].sudo().search([('inquiry_id', 'in', self._origin.ids), ('pending', '=', True)])} if self._origin else {}
        for rec in self:
            decision = found.get(rec._origin.id)
            if not decision or not decision.sudo(False)._may_settle(decision.picked_id):
                rec.allocation_note = False
                continue
            others = decision._others()
            rec.allocation_note = ' '.join(filter(None, (self.env._('Usulan sistem: %s.', decision.picked_id.name), decision.reason, others and self.env._('Calon lain: %s.', others))))

    def _allocation(self):
        """Usulannya, tanpa menuntut hak membaca daftar usulan: ketua tim memutuskan dari Inquiry. Haknya diperiksa di `_settle`."""
        self.ensure_one()
        decision = self.env['clickerp.allocation.decision'].sudo().search([('inquiry_id', '=', self.id)], limit=1)
        if not decision:
            raise UserError(self.env._('Usulannya belum dihitung.'))
        return decision.sudo(False)

    def action_allocation_accept(self):
        self._allocation().action_accept()

    def action_allocation_keep(self):
        self._allocation().action_keep()

    def action_allocation_choose(self):
        decision = self._allocation()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pilih Penerima'), 'res_model': decision._name, 'res_id': decision.id, 'views': [(False, 'form')], 'target': 'current'}

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        companies = records.filtered(lambda r: r.origin == 'customer').company_id
        if companies and self.env['clickerp.allocation.policy'].sudo().search_count([('company_id', 'in', companies.ids), ('mode', 'in', RUNNING)], limit=1):
            cron = self.env.ref('clickerp_sales_allocation.cron_decide', raise_if_not_found=False)
            if cron:
                cron.sudo()._trigger()
        return records

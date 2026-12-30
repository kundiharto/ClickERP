from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import pi_timezone

from ..lib import queue, replay
from .allocation import FRESH
from .policy import SPLIT

LONGEST = 366
# Susunan yang dicoba bersama aturan yang berlaku: (nama, pengaruh indeks, paling sedikit, paling banyak). Hanya titik awal; barisnya bisa diubah.
OPTIONS = [('Merata', '0', 10, 30), ('Sedikit mengikuti indeks', '1', 5, 35), ('Mengikuti indeks', '3', 5, 35), ('Mengutamakan performa', '6', 5, 50)]
TRIED = ('perf_push', 'least_share', 'most_share', 'daily_max')


class AllocationSimulation(models.TransientModel):
    """Inquiry yang sudah lewat dibagi ulang dengan aturan yang sedang dicoba. Tidak mengubah dokumen apa pun."""
    _name = 'clickerp.allocation.simulation'
    _description = 'Simulasi Pembagian Prospek'

    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda s: s.env.company)
    date_from = fields.Date('Dari', required=True, default=lambda s: s.env.company._clickerp_local_day() - timedelta(days=90))
    date_to = fields.Date('Sampai', required=True, default=lambda s: s.env.company._clickerp_local_day())
    owned_rule = fields.Selection(lambda s: s.env['clickerp.allocation.policy']._fields['owned_rule'].selection, 'Pelanggan yang Tetap ke PJ-nya', required=True)
    perf_push = fields.Selection(lambda s: s.env['clickerp.allocation.policy']._fields['perf_push'].selection, 'Pengaruh Indeks Performa', required=True)
    least_share = fields.Integer('Bagian Paling Sedikit (%)')
    most_share = fields.Integer('Bagian Paling Banyak (%)')
    daily_max = fields.Integer('Prospek Baru per Hari, per Orang')
    prefer_boost = fields.Integer('Tambahan bagi yang Didahulukan (%)')
    line_ids = fields.One2many('clickerp.allocation.simulation.line', 'simulation_id', 'Hasil', readonly=True)
    option_ids = fields.One2many('clickerp.allocation.simulation.option', 'simulation_id', 'Susunan')
    project_rule = fields.Boolean('Permintaan dari Proyek Pasar ke PJ Proyeknya')
    tried = fields.Json(readonly=True)
    done = fields.Boolean(readonly=True)
    fresh = fields.Boolean(compute='_compute_fresh', help='Hasil di layar memang berasal dari isian yang sekarang.')
    kept = fields.Integer('Tetap ke PJ-nya', readonly=True)
    split = fields.Integer('Dibagi', readonly=True)
    nobody = fields.Integer('Belum Ada yang Bisa', readonly=True)
    top_actual = fields.Float('Bagian Terbesar, Kenyataan (%)', readonly=True, digits=(5, 0))
    top_proposed = fields.Float('Bagian Terbesar, Simulasi (%)', readonly=True, digits=(5, 0))

    @api.model
    def default_get(self, names):
        values = super().default_get(names)
        policy = self.env['clickerp.allocation.policy']._for(self.env.company)
        return {**{name: policy[name] for name in SPLIT if name in names and name in self._fields}, **values}

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Simulasi Pembagian Prospek')

    def _inputs(self):
        self.ensure_one()
        return {name: str(self[name]) for name in ('date_from', 'date_to', *SPLIT)}

    @api.depends('tried', 'date_from', 'date_to', *SPLIT)
    def _compute_fresh(self):
        for rec in self:
            rec.fresh = bool(rec.tried) and rec.tried == rec._inputs()

    @api.constrains('date_from', 'date_to', 'least_share', 'most_share', 'daily_max', 'prefer_boost')
    def _check_input(self):
        for rec in self:
            if not 0 <= (rec.date_to - rec.date_from).days <= LONGEST:
                raise ValidationError(self.env._('Pilih rentang paling lama satu tahun, dengan tanggal akhir sesudah tanggal awal.'))
            if not (0 <= rec.least_share <= 50 and 10 <= rec.most_share <= 100 and rec.least_share < rec.most_share and rec.daily_max >= 0 and 0 <= rec.prefer_boost <= 400):
                raise ValidationError(self.env._('Periksa lagi bagian prospeknya.'))

    def action_run(self):
        self.ensure_one()
        self.check_access('write')
        asks, others, people = self._material([self.perf_push])
        result = self._replay(asks, others, people[self.perf_push], self)
        rows, split = result['rows'], result['split']

        def share(count):
            return 100 * count / split if split else 0.0
        lines = [{'user_id': uid, 'joins': True, 'actual': row['actual'], 'proposed': row['proposed'], 'actual_share': share(row['actual']), 'proposed_share': share(row['proposed']), **{name: row[name] for name in row if name.startswith(('load_', 'peak_'))}}
                 for uid, row in rows.items()]
        lines += [{'user_id': uid, 'actual': count, 'actual_share': share(count)} for uid, count in result['outside'].items()]
        self.sudo().write({'done': True, 'tried': self._inputs(), 'kept': result['kept'], 'split': split, 'nobody': result['nobody'], 'top_actual': max(line['actual_share'] for line in lines), 'top_proposed': max(line.get('proposed_share', 0.0) for line in lines),
                           'line_ids': [(5, 0, 0), *((0, 0, line) for line in lines)]})
        return self._reopen()

    def _material(self, pushes):
        """Prospeknya dibaca sekali, berapa pun susunan yang dicoba."""
        asks, others, people = self.sudo()._history(pushes)
        if not asks:
            raise UserError(self.env._('Tidak ada Inquiry pelanggan pada rentang ini.'))
        if not people:
            raise guide_error(self.env, self.env._('Belum ada sales yang menerima prospek. Periksa di Laporan Penjualan ▸ Performa dan Beban.'),
                              'clickerp_sales_allocation.action_capacity', self.env._('Buka Performa dan Beban'), operation='read')
        return asks, others, people

    def _replay(self, asks, others, people, settings):
        """`settings`: simulasi ini, atau salah satu susunannya."""
        policy = self.env['clickerp.allocation.policy']._for(self.company_id)
        active = set(self.env['res.users'].sudo().search([('share', '=', False)]).ids)
        return replay.run(asks, others, people, active, [(p.used, p.factor) for p in policy.curve_ids], settings.least_share / 100, settings.most_share / 100, settings.daily_max)

    def action_compare(self):
        """Beberapa susunan diputar sekaligus. Tidak ada aturan yang berubah."""
        self.ensure_one()
        self.check_access('write')
        if not self.option_ids:
            self.option_ids = [(0, 0, vals) for vals in self._first_options()]
        self.option_ids._check_input()
        asks, others, people = self._material(sorted(set(self.option_ids.mapped('perf_push'))))
        for option in self.option_ids:
            result = self._replay(asks, others, people[option.perf_push], option)
            rows, split = result['rows'].values(), result['split']
            option.sudo().write({'nobody': result['nobody'], 'peak': max((row['peak_proposed'] for row in rows), default=0.0), 'top': 100 * max((row['proposed'] for row in rows), default=0) / split if split else 0.0, 'tried': option._inputs()})
        winner = min(self.option_ids, key=lambda o: (o.nobody, round(o.peak), round(o.top), o.sequence, o.id))
        for option in self.option_ids:
            option.sudo().best = option == winner
        return self._reopen()

    def _first_options(self):
        """Aturan yang berlaku lebih dulu, lalu isian di layar bila berbeda, lalu titik awal lainnya."""
        policy, _ = self.env['clickerp.allocation.policy']._for(self.company_id), self.env._
        names = {'Merata': _('Merata'), 'Sedikit mengikuti indeks': _('Sedikit mengikuti indeks'), 'Mengikuti indeks': _('Mengikuti indeks'), 'Mengutamakan performa': _('Mengutamakan performa')}
        wanted = [(_('Aturan yang berlaku'), *(policy[name] for name in TRIED)), (_('Isian di layar ini'), *(self[name] for name in TRIED)), *((names[name], push, least, most, policy.daily_max) for name, push, least, most in OPTIONS)]
        unique = {}
        for name, *values in wanted:
            unique.setdefault(tuple(values), name)
        return [{'sequence': number, 'name': name, **dict(zip(TRIED, values))} for number, (values, name) in enumerate(unique.items())]

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Simulasi'), 'res_model': self._name, 'res_id': self.id, 'views': [(False, 'form')], 'target': 'current'}

    def action_apply(self):
        """Pengaturan yang dicoba dijadikan aturan yang berlaku."""
        self.ensure_one()
        if not self.fresh:
            raise UserError(self.env._('Isiannya berubah sejak simulasi terakhir. Klik “Jalankan” dulu supaya hasilnya terlihat.'))
        policy = self.env['clickerp.allocation.policy']._for(self.company_id).with_env(self.env)
        policy.write({name: self[name] for name in SPLIT if name in self._fields})
        return policy._open()

    # ------------------------------------------------------------------ bahan
    def _history(self, pushes):
        """Indeks dan kapasitasnya memakai keadaan sekarang. Beban tiap hari diperkirakan dari jumlah peluang yang saat itu terbuka."""
        company, Decision = self.company_id, self.env['clickerp.allocation.decision']
        self = self.with_company(company).with_context(allowed_company_ids=company.ids)
        policy, zone = self.env['clickerp.allocation.policy']._for(company), ZoneInfo(str(pi_timezone(self.env, company)))
        begin, finish = (datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None) for day in (self.date_from, self.date_to + timedelta(days=1)))
        inquiries = self.env['pi.inquiry'].search([('company_id', '=', company.id), ('origin', '=', 'customer'), ('state', '!=', 'cancelled'), ('create_date', '>=', begin), ('create_date', '<', finish)], order='create_date, id')
        profiles = self.env['clickerp.sales.capacity']._ensure(company).filtered(lambda p: p.receives and p.presence != 'gone')
        if not inquiries or not profiles:
            return [], [], {}
        rules = self.env['clickerp.allocation.rule'].search([('company_id', '=', company.id)])
        partners = inquiries.partner_id.commercial_partner_id
        spans, owners, asks, born = self._protections(company), self._owners(partners), [], set()
        for inquiry in inquiries:
            partner, moment, lead, ask = inquiry.partner_id.commercial_partner_id, inquiry.create_date, inquiry.lead_id, Decision._ask(inquiry, policy)
            day = moment.replace(tzinfo=UTC).astimezone(zone).date()
            owner = Decision._owner_at(owners.get(partner.id, []), partner, moment) if partner else None
            covered = self.owned_rule == 'any' or any((begin_day < day or (begin_day == day and made < moment)) and day <= until and seller in (None, owner) for begin_day, made, until, seller in spans.get(partner.id, ()))
            project = Decision._project_of(inquiry) if self.project_rule else None
            fits = rules.filtered(lambda r, a=ask: r._fits(a))
            must = [set(rule.user_ids.ids) for rule in fits if rule.kind == 'must']
            if lead.create_date >= moment - FRESH:
                born.add(lead.id)
            asks.append({'id': inquiry.id, 'at': moment, 'day': day, 'end': self._closed(lead), 'case': lead.id, 'find': self._tags(partner.id, lead.email_normalized, lead.phone_sanitized), 'partner': partner.id,
                         'actual': (lead.user_id if lead.user_id and lead.user_id != inquiry.create_uid else inquiry.owner_id).id, 'project': project.user_id.id if project else None, 'owner': owner if covered else None, 'cost': ask['cost'],
                         'must': set.intersection(*must) if must else None, 'prefer': set(fits.filtered(lambda r: r.kind == 'prefer').user_ids.ids), 'refused': set(partner.owner_refused_ids.ids)})
        self.env.cr.execute("""SELECT l.create_date, CASE WHEN l.won_status = 'pending' AND l.active THEN NULL ELSE COALESCE(l.date_closed, l.write_date) END, l.user_id, l.id, p.commercial_partner_id, l.email_normalized, l.phone_sanitized
                               FROM crm_lead l LEFT JOIN res_partner p ON p.id = l.partner_id
                               WHERE (l.company_id = %s OR l.company_id IS NULL) AND l.user_id IS NOT NULL AND l.create_date < %s AND ((l.won_status = 'pending' AND l.active) OR COALESCE(l.date_closed, l.write_date) > %s) AND NOT l.id = ANY(%s)""",
                            [company.id, finish, begin, list(born)])
        others = [(start, end, uid, lead, self._tags(partner, email, phone)) for start, end, uid, lead, partner, email, phone in self.env.cr.fetchall()]
        return asks, others, {push: self._people(profiles, begin, finish, push) for push in pushes}

    @staticmethod
    def _closed(lead):
        return None if lead.won_status == 'pending' and lead.active else lead.date_closed or lead.write_date

    @staticmethod
    def _tags(partner, email, phone):
        """Tanda pengenal pelanggan. Yang belum menjadi kontak dikenali dari email atau nomornya."""
        return [('partner', partner)] if partner else [(kind, value) for kind, value in (('email', email), ('phone', phone)) if value]

    def _people(self, profiles, begin, finish, push):
        company, hours = self.company_id, self.env['clickerp.work.hours']
        open_now = {user.id: count for user, count in self.env['crm.lead']._read_group([('user_id', 'in', profiles.user_id.ids), ('won_status', '=', 'pending'), ('company_id', 'in', (False, company.id))], ['user_id'], ['__count'])}
        # Berapa poin rata-rata satu peluang di tim ini sekarang; dipakai menerjemahkan kapasitas menjadi jumlah peluang
        points = sum(profiles.mapped('points')) / sum(open_now.values()) if open_now else 0.0
        known = [p.score for p in profiles if p.scored]
        self.env.cr.execute('SELECT user_id, MIN(create_date) FROM crm_lead WHERE user_id = ANY(%s) AND (company_id = %s OR company_id IS NULL) GROUP BY user_id', [profiles.user_id.ids, company.id])
        first = dict(self.env.cr.fetchall())        # sebelum peluang pertamanya, ia dianggap belum bergabung
        average, people = sum(known) / len(known) if known else None, {}
        for profile in profiles:
            employee = hours._employee(profile.user_id, company)
            index = queue.trusted(profile.score if profile.scored else None, average, profile.confidence)
            full = profile.full_points / (profile.hours_share / 100) if profile.hours_share else profile.base_points or self.env['clickerp.allocation.policy']._for(company)._base()
            people[profile.user_id.id] = {'full': full / (points or 1.0), 'performance': queue.push(index, average, float(push)), 'boost': 1 + self.prefer_boost / 100, 'daily': profile.daily_max,
                                          'away': [(begin, max(first.get(profile.user_id.id, finish), begin)), *(self.env['clickerp.work.capacity.service']._absences(employee, begin, finish) if employee else [])]}
        return people

    @api.model
    def _protections(self, company):
        """{pelanggan: [(hari mulai, saat dicatat, berlaku sampai, penjual | None)]}, menurut aturan Perlindungan Pelanggan yang berlaku sekarang."""
        out, local, rules = defaultdict(list), company._clickerp_local_day, self.env['clickerp.sale.control'].sudo()._protection(company)
        for rec in self.env['clickerp.customer.protection'].search([('company_id', '=', company.id), ('basis', '=', 'deal')]):
            out[rec.partner_id.id].append((rec.date_from, rec.create_date, rec.ended_on or rec.date_to, None))
        if rules.protect_mode == 'off':
            return out
        months, run = relativedelta(months=rules.protect_buy_months), self.env.execute_query
        if rules.protect_buy_months:
            if rules.protect_buy_on == 'order' or rules.protect_open_order:
                for partner, moment, made in run(SQL("""SELECT p.commercial_partner_id, so.date_order, so.create_date FROM sale_order so JOIN res_partner p ON p.id = so.partner_id
                                                        WHERE so.company_id = %s AND so.state = 'sale' AND so.amount_untaxed > 0""", company.id)):
                    out[partner].append((local(moment), made, local(moment) + months, None))
            if rules.protect_buy_on != 'order':
                paid = SQL("AND m.payment_state IN ('paid', 'in_payment')") if rules.protect_buy_on == 'paid' else SQL('')
                for partner, day, made in run(SQL("""SELECT p.commercial_partner_id, m.invoice_date, m.create_date FROM account_move m JOIN res_partner p ON p.id = m.partner_id
                                                     WHERE m.company_id = %s AND m.move_type = 'out_invoice' AND m.state = 'posted' AND m.invoice_date IS NOT NULL AND COALESCE(m.payment_state, '') != 'reversed' %s
                                                       AND EXISTS (SELECT 1 FROM account_move_line l WHERE l.move_id = m.id AND l.display_type = 'product' AND NOT COALESCE(l.is_downpayment, FALSE) AND l.price_subtotal > 0)""", company.id, paid)):
                    out[partner].append((day, made, day + months, None))
        if rules.protect_quote_days:
            for partner, moment, made, seller in run(SQL("""SELECT p.commercial_partner_id, COALESCE(MIN(v.sent_at), so.date_order), so.create_date, so.user_id FROM sale_order so JOIN res_partner p ON p.id = so.partner_id
                                                            LEFT JOIN clickerp_quotation_version v ON v.order_id = so.id WHERE so.company_id = %s AND (so.state = 'sent' OR v.id IS NOT NULL) GROUP BY p.commercial_partner_id, so.id""", company.id)):
                out[partner].append((local(moment), made, local(moment) + timedelta(days=rules.protect_quote_days), seller or 0))
        return out

    @api.model
    def _owners(self, partners):
        """{pelanggan: [(waktu, PJ sebelumnya)]}, yang paling lama lebih dulu."""
        out = defaultdict(list)
        for row in self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', 'in', partners.ids), ('kind', '=', 'owner')], order='changed_at, id'):
            out[row.res_id].append((row.changed_at, row.previous_owner_id.id))
        return out


class AllocationSimulationOption(models.TransientModel):
    _name = 'clickerp.allocation.simulation.option'
    _description = 'Susunan Aturan yang Dibandingkan'
    _order = 'sequence, id'

    simulation_id = fields.Many2one('clickerp.allocation.simulation', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=100)
    name = fields.Char('Susunan', required=True)
    perf_push = fields.Selection(lambda s: s.env['clickerp.allocation.policy']._fields['perf_push'].selection, 'Pengaruh Indeks', required=True, default='3')
    least_share = fields.Integer('Sedikitnya (%)', default=5)
    most_share = fields.Integer('Sebanyaknya (%)', default=35)
    daily_max = fields.Integer('Per Hari', help='Prospek baru per hari, per orang. 0 berarti tanpa batas.')
    tried = fields.Json(readonly=True)
    ran = fields.Boolean(compute='_compute_ran', help='Hasilnya memang berasal dari angka yang sekarang.')
    top = fields.Float('Bagian Terbesar (%)', readonly=True, digits=(5, 0))
    peak = fields.Float('Puncak Beban (%)', readonly=True, digits=(5, 0))
    nobody = fields.Integer('Tidak Kebagian', readonly=True)
    best = fields.Boolean('Paling Merata', readonly=True)

    def _inputs(self):
        self.ensure_one()
        shared = {name: str(self.simulation_id[name]) for name in ('date_from', 'date_to', 'owned_rule', 'project_rule', 'prefer_boost')}
        return {**shared, **{name: str(self[name]) for name in TRIED}}

    @api.depends('tried', *TRIED, *(f'simulation_id.{name}' for name in ('date_from', 'date_to', 'owned_rule', 'project_rule', 'prefer_boost')))
    def _compute_ran(self):
        for rec in self:
            rec.ran = bool(rec.tried) and rec.tried == rec._inputs()

    @api.constrains('least_share', 'most_share', 'daily_max')
    def _check_input(self):
        for rec in self:
            if not (0 <= rec.least_share <= 50 and 10 <= rec.most_share <= 100 and rec.least_share < rec.most_share and rec.daily_max >= 0):
                raise ValidationError(self.env._('Periksa lagi bagian prospek di susunan “%s”.', rec.name))

    def action_use(self):
        """Mengisi simulasinya dan menampilkan hasil per orang. Aturan yang berlaku baru berubah lewat tombolnya sendiri."""
        self.ensure_one()
        self.simulation_id.write({name: self[name] for name in TRIED})
        return self.simulation_id.action_run()


class AllocationSimulationLine(models.TransientModel):
    _name = 'clickerp.allocation.simulation.line'
    _description = 'Hasil Simulasi per Sales'
    _order = 'proposed desc, id'

    simulation_id = fields.Many2one('clickerp.allocation.simulation', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', 'Sales', readonly=True)
    joins = fields.Boolean(readonly=True)
    actual = fields.Integer('Kenyataan', readonly=True)
    proposed = fields.Integer('Simulasi', readonly=True)
    actual_share = fields.Float('Kenyataan (%)', readonly=True, digits=(5, 0))
    proposed_share = fields.Float('Simulasi (%)', readonly=True, digits=(5, 0))
    load_actual = fields.Float('Beban Dulu (%)', readonly=True, digits=(5, 0))
    load_proposed = fields.Float('Beban Simulasi (%)', readonly=True, digits=(5, 0))
    peak_actual = fields.Float('Puncak Dulu (%)', readonly=True, digits=(5, 0))
    peak_proposed = fields.Float('Puncak Simulasi (%)', readonly=True, digits=(5, 0))

"""Angka mentah tiap sales pada satu jendela waktu. Omzet dan target dibaca dari Laporan Penjualan, supaya tidak ada dua angka untuk hal yang sama.

Setiap ukuran menghasilkan (berhasil, jumlah, pembanding). Pembandingnya hasil seluruh tim pada jendela yang sama."""
import calendar
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from odoo import api, models

from odoo.addons.clickerp_performance.lib import intervals
from odoo.addons.clickerp_sales_marketing_report.lib.periods import TZ_NAME, Period
from odoo.addons.clickerp_sales_marketing_report.models.engine import Scope
from odoo.addons.clickerp_sales_marketing_report.models.facts import Facts

from ..lib import scoring

FOLLOWED = ('crm.lead', 'pi.inquiry', 'sale.order', 'res.partner')


class Window:
    """Jendela bergulir yang dimengerti mesin Laporan Penjualan. `end` tidak ikut dihitung."""

    def __init__(self, end, days):
        self.end, self.days, self.start = end, days, end - timedelta(days=days)
        self.last_day = end - timedelta(days=1)

    def holds(self, day):
        return day is not None and self.start <= day < self.end

    def shift(self, days):
        return Window(self.end - timedelta(days=days), self.days)

    @property
    def utc(self):
        zone = ZoneInfo(TZ_NAME)
        return tuple(datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None) for day in (self.start, self.end))

    @property
    def months(self):
        """[(Period bulan, hari yang termasuk, seluruh hari di bulan itu)]"""
        out, day = [], self.start
        while day < self.end:
            size = calendar.monthrange(day.year, day.month)[1]
            stop = min(date(day.year, day.month, 1) + timedelta(days=size), self.end)
            out.append((Period('month', day.year, day.month), (stop - day).days, size))
            day = stop
        return out


class SalesMeasures(models.AbstractModel):
    _name = 'clickerp.sales.measures'
    _description = 'Ukuran Performa Sales'

    @api.model
    def _collect(self, company, users, end, policy, facts=None):
        """→ {hari: {bagian: {user_id: {'good', 'count', 'expected', 'points', 'note'}}}} untuk 30 dan 90 hari."""
        # Jadwal dan kebijakan yang diarsipkan tidak boleh ikut terpakai, jadi active_test hanya dimatikan di kueri yang memerlukannya.
        env = self.sudo().with_company(company).with_context(allowed_company_ids=company.ids).env
        self = self.with_env(env)
        windows = {days: Window(end, days) for days in (30, 90)}
        facts = facts or env['clickerp.sales.report.facts']._load(company, windows[90].start)
        away = {user.id: self._away(user, company, windows[90]) for user in users}
        ids, out = users.ids, {}
        for days, window in windows.items():
            out[days] = {
                'conversion': self._conversion(company, ids, window.shift(policy.mature_days), policy),
                'revenue': self._revenue(company, users, window, policy, facts, away),
                'response': self._response(company, ids, window, policy, away),
                'followup': self._followup(company, ids, window, policy, away),
                'satisfaction': self._satisfaction(company, ids, window, policy),
                'compliance': self._compliance(company, ids, window, policy, facts),
            }
        return out

    @api.model
    def _away(self, user, company, window):
        """Selang waktu cuti pada jendela terpanjang."""
        employee = self.env['clickerp.work.hours']._employee(user, company)
        start, end = window.utc
        return self.env['clickerp.work.capacity.service']._absences(employee, start, end + timedelta(days=1)) if employee else []

    @staticmethod
    def _during(moment, spans):
        return any(start <= moment < end for start, end in spans)

    @api.model
    def _changes(self, model, ids):
        """{id dokumen: perpindahan pemiliknya menurut waktu}"""
        out = defaultdict(list)
        if ids:
            self.env.cr.execute("""SELECT res_id, previous_owner_id AS old, new_owner_id AS new, changed_at AS at FROM clickerp_ownership_history
                                   WHERE res_model = %s AND kind = 'owner' AND res_id = ANY(%s) ORDER BY changed_at, id""", [model, list(ids)])
            for row in self.env.cr.dictfetchall():
                out[row['res_id']].append(SimpleNamespace(**row))
        return out

    @staticmethod
    def _longest(changes, start, end, current):
        """Yang paling lama memegang antara dua waktu. Mengoper peluang buruk di hari terakhir tidak memindahkan hasilnya."""
        if not changes:
            return current
        held, owner, since = defaultdict(float), changes[0].old or changes[0].new, start
        for change in changes:
            at = min(max(change.at, start), end)
            held[owner] += (at - since).total_seconds()
            owner, since = change.new, at
        held[owner] += (end - since).total_seconds()
        return max(held, key=held.get)

    @api.model
    def _rate(self, rows, ids, strength, note=''):
        """rows: {user_id: [berhasil, jumlah]} → nilai = persentase yang sudah diratakan ke hasil tim."""
        good, count = (sum(row[i] for row in rows.values()) for i in (0, 1))
        team = good / count if count else None
        out = {}
        for uid in ids:
            mine = rows.get(uid, [0, 0])
            points = scoring.smooth(mine[0], mine[1], team, strength) if team is not None and mine[1] else None
            out[uid] = {'good': mine[0], 'count': mine[1], 'expected': team or 0.0, 'points': None if points is None else 100 * points, 'note': note if mine[1] else ''}
        return out

    # ------------------------------------------------------------------ konversi
    @api.model
    def _conversion(self, company, ids, window, policy):
        """Prospek yang sudah cukup umur pada jendela ini. Menang berarti ada pesanannya, bukan hanya ditandai. Dibandingkan dengan prospek sejenis: kanalnya sama, dan sama-sama pelanggan baru atau lama."""
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT l.id, l.user_id, l.create_date, l.date_closed, l.won_status = 'won' AND l.date_closed <= l.create_date + make_interval(days => %(mature)s)
                        AND EXISTS (SELECT 1 FROM sale_order s WHERE s.opportunity_id = l.id AND s.state = 'sale') AS won,
                   COALESCE(i.channel_id::text, 's' || l.source_id::text, '-') || CASE WHEN EXISTS (
                       SELECT 1 FROM account_move m JOIN res_partner p ON p.id = m.partner_id JOIN res_partner q ON q.id = l.partner_id
                        WHERE m.company_id = %(company)s AND m.move_type = 'out_invoice' AND m.state = 'posted' AND p.commercial_partner_id = q.commercial_partner_id AND m.invoice_date < l.create_date::date) THEN '+' ELSE '' END AS segment
              FROM crm_lead l LEFT JOIN crm_lost_reason r ON r.id = l.lost_reason_id
              LEFT JOIN LATERAL (SELECT channel_id FROM pi_inquiry WHERE lead_id = l.id ORDER BY id LIMIT 1) i ON TRUE
             WHERE (l.company_id = %(company)s OR l.company_id IS NULL) AND l.create_date >= %(start)s AND l.create_date < %(end)s AND l.user_id IS NOT NULL
               AND NOT (l.won_status = 'lost' AND COALESCE(r.not_a_prospect, FALSE)) AND (l.active OR l.won_status = 'lost')""",
                            {'company': company.id, 'start': window.utc[0], 'end': window.utc[1], 'mature': policy.mature_days})
        leads = self.env.cr.dictfetchall()
        history = self._changes('crm.lead', [lead['id'] for lead in leads])
        segments, whole = defaultdict(lambda: [0, 0]), [0, 0]
        for lead in leads:
            # Menang: pemegangnya saat ditutup. Selain itu: yang paling lama memegangnya selama masa penilaian.
            limit, changes = lead['create_date'] + timedelta(days=policy.mature_days), history.get(lead['id'], [])
            lead['owner'] = Facts._owner(changes, lead['date_closed'], lead['user_id']) if lead['won'] else self._longest(changes, lead['create_date'], limit, lead['user_id'])
            for row in (segments[lead['segment']], whole):
                row[0] += bool(lead['won'])
                row[1] += 1
        overall = whole[0] / whole[1] if whole[1] else 0.0
        rates = {key: scoring.smooth(row[0], row[1], overall, policy.strength / 4) or 0.0 for key, row in segments.items()}
        mine = defaultdict(lambda: [0, 0, 0.0])
        for lead in leads:
            row = mine[lead['owner']]
            row[0] += bool(lead['won'])
            row[1] += 1
            row[2] += rates[lead['segment']]
        out = {}
        for uid in ids:
            won, count, hoped = mine.get(uid, (0, 0, 0.0))
            expected = hoped / count if count else overall
            rate = scoring.smooth(won, count, expected, policy.strength) if count else None
            out[uid] = {'good': won, 'count': count, 'expected': expected, 'points': scoring.relative(rate, expected, policy.par), 'note': ''}
        return out

    # ------------------------------------------------------------------ omzet
    @api.model
    def _revenue(self, company, users, window, policy, facts, away):
        """Memakai mesin dan target Laporan Penjualan. Hanya hari yang punya target yang dibandingkan, dan targetnya dikurangi hari cuti."""
        engine, Target = self.env['clickerp.sales.report.engine'], self.env['clickerp.sales.target']
        settings, key, out = self.env['clickerp.sales.report.policy']._for(company)._values(), policy.revenue_basis, {}
        hours = self.env['clickerp.work.hours']
        for user in users:
            uid, target, actual, days = user.id, 0.0, 0.0, 0.0
            schedule = hours._resolve(user, company) if away[uid] else None
            for period, part, size in window.months:
                line = next((row for row in Target._resolve(company, period, 'user', uid)['lines'] if row['key'] == key), None)
                if not line or not line['target']:
                    continue
                piece, present = Window(min(period.end, window.end), part), 1.0
                if schedule:
                    planned = hours._windows(schedule, *piece.utc)
                    present = intervals.seconds(intervals.subtract(planned, away[uid])) / intervals.seconds(planned) if intervals.seconds(planned) else 1.0
                target += float(line['target']) * part / size * present
                actual += float(engine._compute(facts, piece, Scope('user', uid), settings, light=True).value(key) or 0)
                days += part * present
            enough = target > 0 and days >= window.days / 4
            out[uid] = {'good': actual, 'count': round(days) if enough else 0, 'expected': target, 'points': max(0.0, min(100.0, 100 * actual / target)) if enough else None,
                        'note': '' if enough else self.env._('Sebagian besar waktunya cuti.') if target > 0 or away[uid] else self.env._('Targetnya belum diisi di Laporan Penjualan.')}
        return out

    # ------------------------------------------------------------------ respons pertama
    @api.model
    def _response(self, company, ids, window, policy, away):
        """Balasan pertama yang benar-benar terkirim ke pelanggan, dalam jam kerja. Mengubah status Inquiry saja tidak dianggap merespons.

        Yang tidak punya bukti apa pun berarti tidak diketahui, bukan gagal: balasannya mungkin diketik langsung di OmniCRM."""
        self.env.flush_all()
        self.env.cr.execute("""
            WITH asked AS MATERIALIZED (SELECT i.id, i.lead_id, i.owner_id, i.create_date FROM pi_inquiry i
                                         WHERE i.company_id = %(company)s AND i.origin = 'customer' AND i.state != 'cancelled' AND i.owner_id IS NOT NULL AND i.create_date >= %(start)s AND i.create_date < %(end)s),
                 orders AS MATERIALIZED (SELECT a.id, s.id AS order_id FROM asked a JOIN sale_order s ON s.opportunity_id = a.lead_id),
                 docs AS MATERIALIZED (SELECT id, 'pi.inquiry' AS model, id AS res_id FROM asked UNION ALL SELECT id, 'crm.lead', lead_id FROM asked WHERE lead_id IS NOT NULL UNION ALL SELECT id, 'sale.order', order_id FROM orders),
                 proof AS MATERIALIZED (
                   SELECT o.id, v.sent_at AS at, FALSE AS talk FROM orders o JOIN clickerp_quotation_version v ON v.order_id = o.order_id WHERE v.sent_at IS NOT NULL
                   UNION ALL SELECT d.id, w.sent_at, TRUE FROM clickerp_wa_dispatch_log w JOIN docs d ON w.res_model = d.model AND w.res_id = d.res_id WHERE w.sent_at IS NOT NULL
                   UNION ALL SELECT d.id, m.date, TRUE FROM docs d JOIN mail_message m ON m.model = d.model AND m.res_id = d.res_id JOIN res_users u ON u.partner_id = m.author_id AND NOT u.share
                               WHERE m.message_type IN ('comment', 'email_outgoing') AND EXISTS (SELECT 1 FROM mail_notification n JOIN res_partner p ON p.id = n.res_partner_id
                                     WHERE n.mail_message_id = m.id AND NOT EXISTS (SELECT 1 FROM res_users x WHERE x.partner_id = p.id AND NOT x.share))
                   UNION ALL SELECT d.id, CASE WHEN c.write_date::date = c.date_done THEN c.write_date ELSE c.date_done::timestamp + interval '10 hours' END, TRUE
                               FROM docs d JOIN mail_activity c ON c.res_model = d.model AND c.res_id = d.res_id JOIN mail_activity_type t ON t.id = c.activity_type_id WHERE c.date_done IS NOT NULL AND t.category = 'phonecall')
            SELECT a.id, a.lead_id, a.owner_id, a.create_date, p.first, p.talked FROM asked a
              LEFT JOIN (SELECT id, MIN(at) AS first, MIN(at) FILTER (WHERE talk) AS talked FROM proof GROUP BY id) p ON p.id = a.id""",
                            {'company': company.id, 'start': window.utc[0], 'end': window.utc[1]})
        asked = self.env.cr.dictfetchall()
        rows, whole, hours, calendars, limits = defaultdict(lambda: [0, 0]), defaultdict(int), self.env['clickerp.work.hours'], {}, {}
        history = self._changes('crm.lead', [row['lead_id'] for row in asked if row['lead_id']])
        for row in asked:
            uid = Facts._owner(history.get(row['lead_id'], []), row['create_date'], row['owner_id'])
            if self._during(row['create_date'], away.get(uid, [])):
                continue        # masuk saat ia cuti
            whole[uid] += 1
            if uid not in calendars:
                calendars[uid] = hours._resolve(self.env['res.users'].browse(uid), company)
            day = row['create_date'].date()
            limit = limits.setdefault(day, None) or self._response_limit(company, row['create_date'])
            limits[day] = limit
            deadline = hours._add(calendars[uid], row['create_date'], limit) or row['create_date'] + timedelta(seconds=limit)
            if row['first'] and row['first'] <= deadline:
                rows[uid][0] += 1
                rows[uid][1] += 1
            elif row['talked']:     # ada percakapan yang tercatat, tetapi terlambat
                rows[uid][1] += 1
        known = {uid: row for uid, row in rows.items() if row[1] and 100 * row[1] >= policy.min_evidence * whole[uid]}
        out = self._rate(known, ids, policy.strength)
        for uid in ids:
            if uid in known and whole[uid] > rows[uid][1]:
                out[uid]['note'] = self.env._('%s lagi tidak tercatat, jadi tidak dihitung.', whole[uid] - rows[uid][1])
            if whole[uid] and uid not in known:
                out[uid]['note'] = self.env._('Baru %(a)s dari %(b)s balasan yang tercatat di ClickERP, jadi belum dinilai.', a=rows[uid][1], b=whole[uid])
        return out

    @api.model
    def _response_limit(self, company, at):
        """Batas SLA Inquiry di Kinerja Kerja yang berlaku pada waktu itu."""
        process = self.env['clickerp.work.process'].search([('code', '=', 'inquiry')], limit=1)
        version = self.env['clickerp.sla.policy']._version_for(process, company, self.env['hr.department'], at) if process else None
        return version.response_seconds if version and version.response_seconds else 4 * 3600

    # ------------------------------------------------------------------ tindak lanjut
    @api.model
    def _followup(self, company, ids, window, policy, away):
        """Aktivitas ke pelanggan yang tenggatnya jatuh di jendela ini. Tenggat yang digeser setelah lewat tetap dihitung terlambat."""
        self.env.flush_all()
        self.env.cr.execute("""SELECT a.user_id, COALESCE(a.missed_on, a.date_deadline) AS due, a.missed_on IS NULL AND a.date_done IS NOT NULL AND a.date_done <= a.date_deadline AS good FROM mail_activity a
                                 LEFT JOIN crm_lead l ON a.res_model = 'crm.lead' AND l.id = a.res_id LEFT JOIN pi_inquiry i ON a.res_model = 'pi.inquiry' AND i.id = a.res_id
                                 LEFT JOIN sale_order s ON a.res_model = 'sale.order' AND s.id = a.res_id LEFT JOIN res_partner p ON a.res_model = 'res.partner' AND p.id = a.res_id
                                WHERE a.res_model = ANY(%s) AND a.user_id = ANY(%s) AND COALESCE(a.missed_on, a.date_deadline) >= %s AND COALESCE(a.missed_on, a.date_deadline) < %s
                                  AND COALESCE(l.company_id, i.company_id, s.company_id, p.company_id, %s) = %s""", [list(FOLLOWED), ids, window.start, window.end, company.id, company.id])
        rows, zone = defaultdict(lambda: [0, 0]), ZoneInfo(TZ_NAME)
        for uid, due, good in self.env.cr.fetchall():
            noon = datetime.combine(due, time(12), tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
            if not good and self._during(noon, away.get(uid, [])):
                continue        # tenggatnya jatuh saat ia cuti
            rows[uid][0] += bool(good)
            rows[uid][1] += 1
        return self._rate(rows, ids, policy.strength)

    # ------------------------------------------------------------------ kepuasan
    @api.model
    def _satisfaction(self, company, ids, window, policy):
        """Nilai tiket pelanggan, ditambah permintaan pelanggan untuk ganti PJ yang disetujui sebagai nilai terendah."""
        rows = defaultdict(lambda: [0.0, 0])
        if policy.csat_rule == 'off':
            return {uid: {'good': 0, 'count': 0, 'expected': 0.0, 'points': None, 'note': self.env._('Tidak dinilai menurut aturan perusahaan.')} for uid in ids}
        start, end = window.utc
        for ticket in self.env['clickerp.helpdesk.ticket'].search([('company_id', 'in', (False, company.id)), ('rating_value', '>', 0), ('create_date', '>=', start), ('create_date', '<', end)]):
            line = ticket.delivery_line_id
            order = (line.move_id.sale_line_id or line._warranty_origin().move_id.sale_line_id).order_id if line else self.env['sale.order']
            seller = order.user_id if policy.csat_rule == 'seller' else ticket.partner_id.commercial_partner_id.user_id
            if seller:
                rows[seller.id][0] += max(0, min(ticket.rating_value, 5) - 1) / 4
                rows[seller.id][1] += 1
        for transfer in self.env['clickerp.customer.transfer'].search([('company_id', '=', company.id), ('state', '=', 'approved'), ('reason_code', '=', 'customer'), ('approved_at', '>=', start), ('approved_at', '<', end)]):
            if transfer.old_owner_id:
                rows[transfer.old_owner_id.id][1] += 1
        return self._rate(rows, ids, policy.strength)

    # ------------------------------------------------------------------ kepatuhan
    @api.model
    def _compliance(self, company, ids, window, policy, facts):
        """Dua kebiasaan yang sama beratnya: peluang yang kalah punya sebab, dan tidak menawari pelanggan terlindungi milik sales lain tanpa izin."""
        self.env.flush_all()
        self.env.cr.execute("""SELECT id, user_id, date_closed, lost_reason_id IS NOT NULL AS good FROM crm_lead WHERE (company_id = %s OR company_id IS NULL) AND won_status = 'lost'
                                  AND date_closed >= %s AND date_closed < %s AND user_id IS NOT NULL""", [company.id, *window.utc])
        lost, reasons = self.env.cr.dictfetchall(), defaultdict(lambda: [0, 0])
        history = self._changes('crm.lead', [row['id'] for row in lost])
        for row in lost:
            mine = reasons[Facts._owner(history.get(row['id'], []), row['date_closed'], row['user_id'])]
            mine[0] += row['good']
            mine[1] += 1
        self.env.cr.execute("""SELECT id FROM sale_order s WHERE company_id = %s AND crossed_owner_id IS NOT NULL
                                  AND NOT EXISTS (SELECT 1 FROM clickerp_sale_exception e WHERE e.order_id = s.id AND e.owner_needed AND e.state = 'approved')""", [company.id])
        crossed, offers = {row[0] for row in self.env.cr.fetchall()}, defaultdict(lambda: [0, 0])
        for order in facts.orders:
            if order.sq_user and window.holds(order.sq_date):
                offers[order.sq_user][0] += order.id not in crossed
                offers[order.sq_user][1] += 1
        first, second, out = self._rate(reasons, ids, policy.strength), self._rate(offers, ids, policy.strength), {}
        for uid in ids:
            points = [part[uid]['points'] for part in (first, second) if part[uid]['points'] is not None]
            out[uid] = {'good': first[uid]['good'] + second[uid]['good'], 'count': first[uid]['count'] + second[uid]['count'], 'expected': 1.0, 'points': sum(points) / len(points) if points else None, 'note': ''}
        return out

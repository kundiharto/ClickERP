import json
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..lib import scoring
from .policy import PARTS

_logger = logging.getLogger(__name__)
ENGINE = '1'
KEEP_DAYS = 120
CONFIDENCE = [('low', 'Rendah'), ('medium', 'Sedang'), ('high', 'Tinggi')]
ADVICE = {
    'conversion': 'Pilih prospek yang paling siap membeli, dan tutup yang memang bukan prospek dengan alasannya.',
    'revenue': 'Kejar penawaran bernilai besar yang masih berlaku, lalu pastikan pesanan yang siap sudah ditagih.',
    'response': 'Balas Inquiry baru lebih dulu. Balasan yang dikirim dari ClickERP langsung tercatat.',
    'followup': 'Jadwalkan tindak lanjut sebagai aktivitas, dan selesaikan sebelum tenggatnya.',
    'satisfaction': 'Hubungi pelanggan yang memberi nilai rendah, dan tanyakan apa yang belum beres.',
    'compliance': 'Isi alasan saat menutup peluang yang kalah, dan kabari PJ-nya sebelum menawari pelanggan sales lain.',
}


class SalesIndex(models.Model):
    """Hasil satu hari untuk satu sales. Dihitung sistem, menyimpan rumus yang dipakainya, dan tidak diubah orang."""
    _name = 'clickerp.sales.index'
    _description = 'Indeks Performa Sales'
    _order = 'date desc, id desc'
    _rec_name = 'user_id'

    user_id = fields.Many2one('res.users', 'Sales', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True, ondelete='cascade')
    date = fields.Date('Tanggal', required=True, readonly=True, index=True)
    scored = fields.Boolean('Bisa Dinilai', readonly=True)
    score = fields.Float('Indeks', readonly=True, digits=(5, 1), aggregator='avg')
    score_30 = fields.Float('30 Hari', readonly=True, digits=(5, 1), aggregator='avg')
    score_90 = fields.Float('90 Hari', readonly=True, digits=(5, 1), aggregator='avg')
    coverage = fields.Float('Bobot yang Dinilai (%)', readonly=True, digits=(5, 0), aggregator='avg')
    confidence = fields.Selection(CONFIDENCE, 'Keyakinan', readonly=True)
    line_ids = fields.One2many('clickerp.sales.index.line', 'index_id', 'Rincian', readonly=True)
    advice = fields.Char('Yang Paling Menaikkan Nilai', compute='_compute_advice')
    flags = fields.Text('Perlu Diperiksa', readonly=True, groups='sales_team.group_sale_manager', help='Pola yang tidak biasa. Tidak mengurangi nilai; seseorang perlu memeriksanya.')
    version = fields.Integer('Versi Rumus', readonly=True)
    formula = fields.Json('Isi Rumus', readonly=True)

    _day = models.Constraint('unique(user_id, company_id, date)', 'Indeks orang ini sudah ada untuk tanggal itu.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.user_id.sudo().name} · {fields.Date.to_string(rec.date)}'

    @api.depends('line_ids.points')
    def _compute_advice(self):
        for rec in self:
            lines = rec.line_ids.filtered(lambda l: l.used and l.points < 100)
            gap = max(lines, key=lambda l: l.weight * (100 - l.points), default=None)
            rec.advice = self.env._(ADVICE[gap.part]) if gap else False

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Indeks dihitung sistem dari dokumen penjualan.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('Indeks tidak diubah tangan. Bila angkanya keliru, betulkan dokumennya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_system(self):
        if not self.env.su:
            raise AccessError(self.env._('Riwayat indeks tidak dihapus.'))

    # ------------------------------------------------------------------ menghitung
    @api.model
    def _refresh(self, company, users=None, facts=None):
        """Hitung hari ini untuk semua sales perusahaan. Aman diulang: hasil hari yang sama diganti."""
        policy = self.env['clickerp.allocation.policy']._for(company)
        profiles = self.env['clickerp.sales.capacity'].sudo()._ensure(company)
        users = users or profiles.user_id
        if not users:
            return 0
        Index = self.sudo().with_company(company)
        today = company._clickerp_local_day()
        found = self.env['clickerp.sales.measures']._collect(company, users, today, policy, facts)
        weights, share, least = {key: policy[f'w_{key}'] for key in PARTS}, policy.share_short / 100, policy.min_coverage / 100
        formula, junk = json.loads(json.dumps(policy._formula_used())), self._junk(company, today)
        old = Index.search([('company_id', '=', company.id), ('date', '=', today), ('user_id', 'in', users.ids)]).grouped('user_id')
        for user in users:
            lines, parts, by_window = [], [], {30: [], 90: []}
            for sequence, key in enumerate(PARTS):
                short, long = found[30][key][user.id], found[90][key][user.id]
                # Omzet tidak punya jumlah sampel; `count` di sana berarti hari yang punya target.
                enough = short['count'] >= (1 if key == 'revenue' else policy.min_sample)
                points = scoring.blend(short['points'], long['points'], share, enough)
                parts.append((weights[key], points))
                for days, row in ((30, short), (90, long)):
                    by_window[days].append((weights[key], row['points']))
                lines.append((0, 0, {'sequence': sequence, 'part': key, 'weight': weights[key], 'used': points is not None and weights[key] > 0, 'points': points or 0.0, 'points_30': short['points'] or 0.0, 'points_90': long['points'] or 0.0,
                                     'good_30': short['good'], 'count_30': short['count'], 'good_90': long['good'], 'count_90': long['count'], 'expected': long['expected'], 'note': long['note'] or short['note']}))
            score, coverage = scoring.total(parts, least)
            short, long = (scoring.total(by_window[days], least)[0] for days in (30, 90))
            sample = found[90]['conversion'][user.id]['count']
            vals = {'scored': score is not None, 'score': score or 0.0, 'score_30': short or 0.0, 'score_90': long or 0.0, 'coverage': 100 * coverage, 'confidence': scoring.confidence(coverage, sample, policy.min_sample),
                    'flags': '\n'.join(self._oddities(company, user, today, junk)) or False, 'version': policy.version, 'formula': {**formula, 'engine': ENGINE}, 'line_ids': [(5,), *lines]}
            row = old.get(user)
            row.write(vals) if row else Index.create({'user_id': user.id, 'company_id': company.id, 'date': today, **vals})
        return len(users)

    @api.model
    def _oddities(self, company, user, today, junk):
        """Pola yang perlu dilihat orang. Tidak pernah mengurangi nilai."""
        out, cr = [], self.env.cr
        cr.execute("""SELECT date_trunc('minute', write_date) AS at, COUNT(*) FROM mail_activity WHERE user_id = %s AND date_done >= %s AND res_model IN ('crm.lead', 'pi.inquiry', 'sale.order', 'res.partner')
                      GROUP BY 1 HAVING COUNT(*) >= 15 ORDER BY 2 DESC LIMIT 1""", [user.id, today - timedelta(days=30)])
        row = cr.fetchone()
        if row:
            out.append(self.env._('%s tindak lanjut ditandai selesai dalam satu menit.', row[1]))
        cr.execute("""SELECT COUNT(*) FILTER (WHERE date_closed <= create_date + interval '1 hour'), COUNT(*) FROM crm_lead WHERE user_id = %s AND (company_id = %s OR company_id IS NULL) AND won_status = 'won' AND date_closed >= %s""",
                   [user.id, company.id, today - timedelta(days=90)])
        quick, won = cr.fetchone()
        if won >= 10 and quick > won / 2:
            out.append(self.env._('%(a)s dari %(b)s peluang yang menang baru dicatat kurang dari satu jam sebelumnya.', a=quick, b=won))
        cr.execute("""SELECT COUNT(*) FROM crm_lead l WHERE l.user_id = %s AND (l.company_id = %s OR l.company_id IS NULL) AND l.won_status = 'won' AND l.date_closed >= %s
                         AND NOT EXISTS (SELECT 1 FROM sale_order s WHERE s.opportunity_id = l.id AND s.state = 'sale')""", [user.id, company.id, today - timedelta(days=90)])
        empty = cr.fetchone()[0]
        if empty >= 3:
            out.append(self.env._('%s peluang ditandai menang tanpa pesanan. Tidak dihitung sebagai menang.', empty))
        mine, team = junk.get(user.id, (0, 0)), junk.get(None, (0, 0))
        if mine[0] >= 5 and mine[1] and team[1] and mine[0] / mine[1] > 2 * (team[0] - mine[0]) / max(team[1] - mine[1], 1):
            out.append(self.env._('%(a)s dari %(b)s peluang ditutup sebagai “bukan prospek”, jauh di atas rekan-rekannya.', a=mine[0], b=mine[1]))
        return out

    @api.model
    def _junk(self, company, today):
        """{user_id: (ditandai bukan prospek, yang ditutup)}; kunci None untuk seluruh tim."""
        self.env.cr.execute("""SELECT l.user_id, COUNT(*) FILTER (WHERE l.won_status = 'lost' AND r.not_a_prospect), COUNT(*) FROM crm_lead l LEFT JOIN crm_lost_reason r ON r.id = l.lost_reason_id
                                WHERE (l.company_id = %s OR l.company_id IS NULL) AND l.won_status IN ('won', 'lost') AND l.date_closed >= %s AND l.user_id IS NOT NULL GROUP BY 1""", [company.id, today - timedelta(days=90)])
        rows = {uid: (dropped, closed) for uid, dropped, closed in self.env.cr.fetchall()}
        return {**rows, None: tuple(sum(row[i] for row in rows.values()) for i in (0, 1))}

    @api.model
    def _cron_refresh(self):
        for company in self.env['res.company'].sudo().search([]):
            try:
                with self.env.cr.savepoint():
                    if self.env['clickerp.sales.capacity'].sudo()._ensure(company):
                        self.env['clickerp.sales.capacity'].sudo()._learn_base(company)
                        self._refresh(company)
                        self._prune(company)
                        self.env['clickerp.allocation.decision']._remind(company)
            except Exception:       # satu perusahaan yang gagal tidak menghentikan yang lain
                _logger.exception('Indeks sales perusahaan %s gagal dihitung', company.id)
            self.env['ir.cron']._commit_progress(1)

    @api.model
    def _prune(self, company):
        """Harian disimpan 120 hari. Sesudah itu cukup hasil akhir tiap bulan."""
        self.env.cr.execute("""DELETE FROM clickerp_sales_index i WHERE i.company_id = %s AND i.date < %s
                               AND EXISTS (SELECT 1 FROM clickerp_sales_index n WHERE n.company_id = i.company_id AND n.user_id = i.user_id AND n.date > i.date AND date_trunc('month', n.date) = date_trunc('month', i.date))""",
                            [company.id, company._clickerp_local_day() - timedelta(days=KEEP_DAYS)])
        self.env.invalidate_all()


class SalesIndexLine(models.Model):
    _name = 'clickerp.sales.index.line'
    _description = 'Bagian Indeks'
    _order = 'sequence, id'

    index_id = fields.Many2one('clickerp.sales.index', required=True, readonly=True, index=True, ondelete='cascade')
    sequence = fields.Integer(readonly=True)
    part = fields.Selection([(key, name) for key, (name, _weight) in PARTS.items()], 'Bagian', required=True, readonly=True)
    weight = fields.Integer('Bobot (%)', readonly=True)
    used = fields.Boolean('Dinilai', readonly=True)
    points = fields.Float('Nilai', readonly=True, digits=(5, 1))
    points_30 = fields.Float('Nilai 30 Hari', readonly=True, digits=(5, 1))
    points_90 = fields.Float('Nilai 90 Hari', readonly=True, digits=(5, 1))
    good_30 = fields.Float('Berhasil 30 Hari', readonly=True)
    count_30 = fields.Integer('Jumlah 30 Hari', readonly=True)
    good_90 = fields.Float('Berhasil 90 Hari', readonly=True)
    count_90 = fields.Integer('Jumlah 90 Hari', readonly=True)
    expected = fields.Float('Pembanding', readonly=True)
    note = fields.Char('Keterangan', readonly=True)
    basis = fields.Char('Dihitung dari', compute='_compute_basis')

    @api.depends('part', 'good_90', 'count_90', 'expected', 'note', 'used')
    def _compute_basis(self):
        """Satu kalimat yang menjelaskan angkanya, memakai 90 hari terakhir."""
        _ = self.env._
        for line in self:
            if line.note and not line.used:
                line.basis = line.note
            elif not line.count_90:
                line.basis = _('Belum ada datanya. Bobotnya dibagikan ke bagian lain.')
            elif line.part == 'compliance':
                line.basis = _('%(good)s dari %(count)s penawaran dan peluang kalah sudah sesuai', good=f'{line.good_90:.0f}', count=line.count_90)
            elif line.part == 'revenue':
                money = line.index_id.company_id.currency_id
                line.basis = _('%(a)s dari target %(b)s', a=money.format(line.good_90), b=money.format(line.expected))
            else:
                rate, team = 100 * line.good_90 / line.count_90, 100 * line.expected
                line.basis = _('%(good)s dari %(count)s, %(rate)s%%. Pembandingnya %(team)s%%', good=f'{line.good_90:g}'.replace('.', ','), count=line.count_90, rate=f'{rate:.0f}', team=f'{team:.0f}')
            if line.used and line.note:
                line.basis = f'{line.basis}. {line.note}'

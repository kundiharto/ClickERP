"""Penghubung penilaian dan pelatihan ke penjualan dan layanan. Yang tidak ada datanya tetap disebut tidak ada."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.clickerp_sales_marketing_report.lib.periods import Period

SOURCES = [('sales_target', 'Penjualan bersih terhadap target'), ('service_sla', 'Tiket selesai sesuai SLA'), ('service_csat', 'Kepuasan pelanggan dari tiket')]
KEEP = {key: 'cascade' for key, _label in SOURCES}
LOST_DAYS, LOST_MIN = 90, 3


class HcmReviewIndicator(models.Model):
    _inherit = 'hcm.review.indicator'

    source = fields.Selection(selection_add=SOURCES, ondelete=KEEP)


class HcmReviewLine(models.Model):
    _inherit = 'hcm.review.line'

    source = fields.Selection(selection_add=SOURCES, ondelete=KEEP)

    def _read_source(self, employee, first, last):
        reader = {'sales_target': self._read_sales, 'service_sla': self._read_sla, 'service_csat': self._read_csat}.get(self.source)
        if not reader:
            return super()._read_source(employee, first, last)
        user = employee.sudo().user_id
        return reader(user, employee.company_id, first, last) if user else {'actual': None, 'evidence': self.env._('Karyawan ini belum punya akun, jadi pekerjaannya tidak tercatat atas namanya.')}

    def _read_sales(self, user, company, first, last):
        """Hanya bulan yang utuh dan punya target. Angkanya sama dengan Laporan Penjualan."""
        _ = self.env._
        Target, builder = self.env['clickerp.sales.target'].sudo(), self.env['clickerp.sales.report.builder'].sudo()
        months, day = [], first if first.day == 1 else first.replace(day=1) + relativedelta(months=1)
        while day + relativedelta(months=1, days=-1) <= min(last, fields.Date.context_today(self)):
            target = next((line['target'] for line in Target._resolve(company, Period.containing(day), 'user', user.id)['lines'] if line['key'] == 'net_sales' and line['target']), None)
            if target:
                months.append((Period.containing(day), target))
            day += relativedelta(months=1)
        if not months:
            return {'actual': None, 'evidence': _('Belum ada target penjualan untuk bulan yang utuh pada periode ini.')}
        facts = self.env['clickerp.sales.report.facts'].sudo()._load(company, months[0][0].start)
        values, scope = self.env['clickerp.sales.report.policy'].sudo()._for(company)._values(), builder._scope('user', user.id)
        engine = self.env['clickerp.sales.report.engine'].sudo()
        sold = [engine._compute(facts, period, scope, values).metrics.get('net_sales', {}).get('value') for period, _target in months]
        if all(value is None for value in sold):
            return {'actual': None, 'evidence': _('Belum ada penjualan yang bisa dihitung pada periode ini.')}
        total, goal = sum(value or 0 for value in sold), sum(target for _period, target in months)
        money = company.currency_id.format
        return {'actual': float(100 * total / goal), 'sample': max(len(months), self.min_sample), 'formula': _('Penjualan bersih dibagi target, seperti di Laporan Penjualan.'),
                'evidence': _('%(sold)s dari target %(goal)s, %(count)s bulan', sold=money(float(total)), goal=money(float(goal)), count=len(months))}

    def _tickets(self, user, company, name, first, last):
        return self.env['clickerp.helpdesk.ticket'].sudo().search([('user_id', '=', user.id), ('company_id', '=', company.id), (name, '>=', first), (name, '<', last + timedelta(days=1))])

    def _read_sla(self, user, company, first, last):
        _ = self.env._
        rows = self._tickets(user, company, 'create_date', first, last).sla_ids.filtered(lambda s: s.status in ('success', 'failed'))
        if not rows:
            return {'actual': None, 'evidence': _('Belum ada tiket ber-SLA yang selesai diukur.')}
        good = len(rows.filtered(lambda s: s.status == 'success'))
        return {'actual': 100 * good / len(rows), 'sample': len(rows), 'formula': _('SLA yang tercapai dibagi SLA yang sudah pasti hasilnya.'), 'evidence': _('%(good)s dari %(all)s SLA tercapai', good=good, all=len(rows))}

    def _read_csat(self, user, company, first, last):
        """Tiket yang tidak dinilai pelanggan tidak ikut dihitung, dan tidak dianggap nol."""
        _ = self.env._
        rated = self._tickets(user, company, 'rating_date', first, last).filtered(lambda t: t.rating_value > 0)
        if not rated:
            return {'actual': None, 'evidence': _('Belum ada penilaian dari pelanggan.')}
        return {'actual': 20 * sum(rated.mapped('rating_value')) / len(rated), 'sample': len(rated), 'formula': _('Rata-rata penilaian pelanggan, 5 berarti 100. Tiket tanpa penilaian tidak dihitung.'),
                'evidence': _('%s penilaian dari pelanggan', len(rated))}


class CrmLostReason(models.Model):
    _inherit = 'crm.lost.reason'

    hcm_skill_ids = fields.Many2many('hr.skill', 'hcm_lost_reason_skill_rel', string='Keahlian yang Berkaitan',
                                     help='Misalnya alasan “Spesifikasi Tidak Cocok” berkaitan dengan keahlian menerjemahkan kebutuhan pelanggan. Dipakai menyiapkan usulan pelatihan, tidak menilai siapa pun.')


class HcmTraining(models.Model):
    _inherit = 'hcm.training'

    @api.model
    def _suggest(self, company):
        super()._suggest(company)
        self._suggest_from_losses(company)

    @api.model
    def _suggest_from_losses(self, company):
        """Alasan kalah yang sering muncul bersama keahlian yang masih kurang. Keduanya disebut berdampingan, bukan sebab dan akibat."""
        _, today = self.env._, fields.Date.context_today(self)
        ready = self.env['hcm.policy']._for(company).skill_ready
        lost = self.env['crm.lead'].sudo().with_context(active_test=False).search([('company_id', '=', company.id), ('active', '=', False), ('date_closed', '>=', today - timedelta(days=LOST_DAYS)), ('lost_reason_id', '!=', False)])
        for reason in lost.lost_reason_id.filtered('hcm_skill_ids'):
            mine = lost.filtered(lambda l: l.lost_reason_id == reason)      # noqa: B023
            if len(mine) < LOST_MIN:
                continue
            sellers = self.env['hr.employee'].sudo().search([('user_id', 'in', mine.user_id.ids), ('company_id', '=', company.id)])
            for skill in reason.hcm_skill_ids:
                short = sellers.filtered(lambda e: max((s.level_progress for s in e.employee_skill_ids if s.skill_id == skill and (not s.valid_to or s.valid_to >= today)), default=0) < ready)      # noqa: B023
                if short:
                    self._propose(f'lost:{company.id}:{reason.id}:{skill.id}:{today.year}-{(today.month - 1) // 3}', company, short, name=_('%s untuk tim penjualan', skill.name), reason='lost', skill_id=skill.id,
                                  why=_('%(count)s dari %(all)s peluang yang kalah dalam %(days)s hari memakai alasan “%(reason)s”, dan %(people)s orang belum tercatat menguasai keahlian ini. Keduanya muncul bersamaan; belum tentu yang satu menyebabkan yang lain.',
                                        count=len(mine), all=len(lost), days=LOST_DAYS, reason=reason.name, people=len(short)))

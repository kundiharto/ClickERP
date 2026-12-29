"""Poin beban dari pekerjaan yang sedang terbuka. Satu urusan pelanggan dihitung sekali, menurut tahapnya yang paling jauh."""
from collections import defaultdict

from odoo import api, models

STEPS = ('stale', 'new', 'qualified', 'quoted', 'negotiation', 'complex')


class SalesWorkload(models.AbstractModel):
    _name = 'clickerp.sales.workload'
    _description = 'Beban Kerja Sales'

    @api.model
    def _open_cases(self, company, ids):
        """→ ({user_id: {urusan: tahap}}, {user_id: penawaran mati}). Peluang, Inquiry, dan penawarannya adalah satu urusan; semua yang masuk satu Proyek Pasar juga satu."""
        self.env.flush_all()
        policy = self.env['clickerp.allocation.policy']._for(company)
        args = {'company': company.id, 'ids': list(ids), 'big': policy.complex_amount or 0, 'keep': policy.stale_days, 'today': company._clickerp_local_day()}
        self.env.cr.execute("""
            WITH lead AS (SELECT l.id, l.user_id, l.market_project_id AS project, l.expected_revenue AS amount FROM crm_lead l
                           WHERE (l.company_id = %(company)s OR l.company_id IS NULL) AND l.active AND l.won_status = 'pending' AND l.user_id = ANY(%(ids)s)),
                 ask AS (SELECT i.id, i.owner_id AS user_id, i.lead_id, i.market_project_id AS project, i.state FROM pi_inquiry i
                           WHERE i.company_id = %(company)s AND i.origin = 'customer' AND i.state NOT IN ('won', 'lost', 'cancelled') AND i.owner_id = ANY(%(ids)s)
                             AND NOT EXISTS (SELECT 1 FROM crm_lead l WHERE l.id = i.lead_id AND l.won_status != 'pending')),
                 offer AS (SELECT s.id, s.user_id, s.opportunity_id AS lead_id, s.market_project_id AS project, s.state, s.amount_untaxed / COALESCE(NULLIF(s.currency_rate, 0), 1) AS amount,
                                  CASE WHEN s.state = 'draft' AND NOT EXISTS (SELECT 1 FROM clickerp_quotation_version v WHERE v.order_id = s.id) THEN 'draft' WHEN s.validity_date < %(today)s - %(keep)s THEN 'dead' WHEN s.validity_date < %(today)s THEN 'stale' ELSE 'live' END AS life, (SELECT COUNT(*) FROM clickerp_quotation_version v WHERE v.order_id = s.id) AS versions,
                                  EXISTS (SELECT 1 FROM clickerp_quotation_discount d WHERE d.order_id = s.id AND d.state = 'pending') OR EXISTS (SELECT 1 FROM clickerp_sale_exception e WHERE e.order_id = s.id AND e.state = 'pending') AS asking
                             FROM sale_order s WHERE s.company_id = %(company)s AND s.state IN ('draft', 'sent') AND s.user_id = ANY(%(ids)s)
                              AND NOT EXISTS (SELECT 1 FROM crm_lead l WHERE l.id = s.opportunity_id AND l.won_status != 'pending')
                              AND NOT (s.state = 'draft' AND s.opportunity_id IS NULL AND COALESCE(s.amount_untaxed, 0) = 0)),
                 item AS (SELECT user_id, 'lead', id, project, CASE WHEN %(big)s > 0 AND amount >= %(big)s THEN 'complex' ELSE 'new' END AS step FROM lead
                          UNION ALL SELECT user_id, CASE WHEN lead_id IS NULL THEN 'ask' ELSE 'lead' END, COALESCE(lead_id, id), project, CASE WHEN state = 'new' THEN 'new' ELSE 'qualified' END FROM ask
                          UNION ALL SELECT user_id, CASE WHEN lead_id IS NULL THEN 'offer' ELSE 'lead' END, COALESCE(lead_id, id), project,
                                    CASE WHEN life IN ('stale', 'dead') THEN life WHEN %(big)s > 0 AND amount >= %(big)s THEN 'complex' WHEN versions > 1 OR asking THEN 'negotiation' WHEN life = 'draft' THEN 'qualified' ELSE 'quoted' END FROM offer
                          UNION ALL SELECT p.user_id, 'project', p.id, p.id, 'complex' FROM clickerp_market_project p
                                     WHERE p.company_id = %(company)s AND p.stage IN ('qualified', 'development', 'procurement', 'awarded', 'execution') AND p.user_id = ANY(%(ids)s)
                                       AND NOT EXISTS (SELECT 1 FROM clickerp_market_project k WHERE k.parent_id = p.id AND k.user_id = p.user_id AND k.stage NOT IN ('closed', 'cancelled', 'fulfilled')))
            SELECT * FROM item""", args)
        cases, projects, dead = defaultdict(dict), defaultdict(set), defaultdict(int)
        rows = self.env.cr.fetchall()
        for uid, kind, key, _project, _step in rows:
            if kind == 'project':
                projects[uid].add(key)
        # Proyek satu urusan dengan peluangnya hanya bagi pemegang proyek itu. Bagi sales lain, peluangnya tetap urusan sendiri.
        inside = {}
        for uid, kind, key, project, _step in rows:
            if project in projects[uid] and kind != 'project':
                inside[uid, kind, key] = project
        for uid, kind, key, _project, step in rows:
            case = (kind, key)
            if step == 'dead':
                if kind == 'offer':
                    dead[uid] += 1
                continue
            if (uid, kind, key) in inside:
                continue
            before = cases[uid].get(case)
            if before is None or STEPS.index(step) > STEPS.index(before):
                cases[uid][case] = step
        return cases, dead

    @api.model
    def _measure(self, company, ids):
        """→ {user_id: {'points', 'counts': {tahap: jumlah}}}"""
        policy, (cases, dead) = self.env['clickerp.allocation.policy']._for(company), self._open_cases(company, ids)
        weight, out = {step: policy[f'p_{step}'] for step in STEPS}, {}
        for uid in ids:
            counts = dict.fromkeys(STEPS, 0)
            for step in cases.get(uid, {}).values():
                counts[step] += 1
            out[uid] = {'points': sum(weight[step] * count for step, count in counts.items()), 'counts': counts, 'dead': dead.get(uid, 0)}
        return out

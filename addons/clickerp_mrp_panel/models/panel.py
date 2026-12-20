from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models

OPEN_MO = ('confirmed', 'progress', 'to_close')


class MrpPanel(models.AbstractModel):
    _name = 'clickerp.mrp.panel'
    _description = 'Panel Kontrol Manufaktur'

    @api.model
    def get_data(self, days=30):
        days = max(1, min(int(days or 30), 365))
        now = fields.Datetime.now()
        since = now - timedelta(days=days)
        MO, WO = self.env['mrp.production'], self.env['mrp.workorder']

        def mo_count(domain):
            return MO.search_count(domain)

        late_domain = [('state', 'in', OPEN_MO), ('date_deadline', '<', now)]
        shortage_domain = [('state', '=', 'confirmed'), ('reservation_state', '=', 'confirmed')]
        wo_late_domain = [('state', 'in', ('ready', 'blocked', 'progress')), ('date_finished', '<', now)]
        kpis = [
            {'key': 'mo_late', 'label': 'Pesanan Terlambat', 'value': mo_count(late_domain), 'tone': 'danger',
             'model': 'mrp.production', 'domain': late_domain},
            {'key': 'mo_shortage', 'label': 'Bahan Belum Tersedia', 'value': mo_count(shortage_domain), 'tone': 'warning',
             'model': 'mrp.production', 'domain': shortage_domain},
            {'key': 'mo_progress', 'label': 'Sedang Diproduksi', 'value': mo_count([('state', '=', 'progress')]), 'tone': 'info',
             'model': 'mrp.production', 'domain': [('state', '=', 'progress')]},
            {'key': 'mo_ready', 'label': 'Menunggu Dimulai', 'value': mo_count([('state', '=', 'confirmed')]), 'tone': 'secondary',
             'model': 'mrp.production', 'domain': [('state', '=', 'confirmed')]},
            {'key': 'wo_blocked', 'label': 'Work Order Terblokir', 'value': WO.search_count([('state', '=', 'blocked')]), 'tone': 'warning',
             'model': 'mrp.workorder', 'domain': [('state', '=', 'blocked')]},
            {'key': 'wo_late', 'label': 'Work Order Lewat Jadwal', 'value': WO.search_count(wo_late_domain), 'tone': 'danger',
             'model': 'mrp.workorder', 'domain': wo_late_domain},
        ]

        # throughput: MO selesai per hari
        done_domain = [('state', '=', 'done'), ('date_finished', '>=', since)]
        groups = MO._read_group(done_domain, ['date_finished:day'], ['__count', 'product_qty:sum'])
        by_day = {g[0].date() if hasattr(g[0], 'date') else g[0]: (g[1], g[2]) for g in groups}
        throughput = []
        for i in range(min(days, 30) - 1, -1, -1):
            d = (now - timedelta(days=i)).date()
            cnt, qty = by_day.get(d, (0, 0.0))
            throughput.append({'date': d.isoformat(), 'label': d.strftime('%d/%m'), 'count': cnt, 'qty': qty})
        done_total = sum(t['count'] for t in throughput)

        # waktu henti per alasan
        productivity = self.env['mrp.workcenter.productivity']
        loss_groups = productivity._read_group(
            [('date_start', '>=', since), ('loss_id.loss_type', '!=', 'productive'), ('date_end', '!=', False)],
            ['loss_id'], ['duration:sum'])
        downtime = sorted(({'name': loss.name, 'minutes': round(mins)} for loss, mins in loss_groups), key=lambda x: -x['minutes'])
        downtime_total = sum(d['minutes'] for d in downtime)

        # work center
        workcenters = []
        horizon_end = now + timedelta(days=7)
        for wc in self.env['mrp.workcenter'].search([]):
            planned = WO.search([('workcenter_id', '=', wc.id), ('state', 'in', ('ready', 'blocked', 'progress')),
                                 ('date_start', '<', horizon_end), ('date_finished', '>', now)])
            minutes = sum((min(w.date_finished, horizon_end) - max(w.date_start, now)).total_seconds() / 60 for w in planned)
            hours = wc.resource_calendar_id.get_work_hours_count(now, horizon_end, compute_leaves=False) if wc.resource_calendar_id else 0
            avail = hours * 60 * (wc.time_efficiency or 100) / 100
            workcenters.append({
                'id': wc.id, 'name': wc.name, 'state': wc.working_state, 'oee': wc.oee,
                'load': round(100 * minutes / avail) if avail else 0,
                'running': wc.workorder_progress_count, 'ready': wc.workorder_ready_count,
                'blocked': wc.workorder_blocked_count,
            })
        oees = [w['oee'] for w in workcenters if w['oee']]

        late_orders = [{
            'id': m.id, 'name': m.name, 'product': m.product_id.display_name, 'qty': m.product_qty,
            'deadline': fields.Datetime.to_string(m.date_deadline),
            'days_late': (now - m.date_deadline).days, 'state': m.state,
        } for m in MO.search(late_domain, order='date_deadline', limit=8)]

        quality = None
        if 'clickerp.quality.check' in self.env and self.env['clickerp.quality.check'].has_access('read'):
            checks = self.env['clickerp.quality.check']
            q_groups = dict(checks._read_group([('control_date', '>=', since), ('quality_state', '!=', 'none')],
                                               ['quality_state'], ['__count']))
            passed, failed = q_groups.get('pass', 0), q_groups.get('fail', 0)
            alerts = self.env['clickerp.quality.alert'].search_count([('stage_id.done', '=', False)])
            quality = {
                'passed': passed, 'failed': failed, 'alerts_open': alerts,
                'pass_rate': round(100 * passed / (passed + failed), 1) if passed + failed else None,
                'pending': checks.search_count([('quality_state', '=', 'none'), ('required', '=', True)]),
            }

        insights = []
        from .rules import MRP_RULES
        for code, fn in MRP_RULES:
            try:
                res = fn(self.env)
            except Exception:
                res = None
            if res:
                insights.append({'code': code, **{k: res[k] for k in ('title', 'body', 'severity', 'count', 'prompt')}})

        return {
            'days': days,
            'kpis': kpis,
            'throughput': throughput,
            'done_total': done_total,
            'oee_avg': round(sum(oees) / len(oees), 1) if oees else 0.0,
            'downtime': downtime[:8],
            'downtime_total': downtime_total,
            'workcenters': workcenters,
            'late_orders': late_orders,
            'quality': quality,
            'insights': insights,
        }

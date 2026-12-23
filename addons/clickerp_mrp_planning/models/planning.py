from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    # ---------- data Gantt ----------
    @api.model
    def plan_data(self, date_from, date_to, workcenter_ids=None):
        """Data jadwal untuk tampilan Gantt pada rentang [date_from, date_to] (string UTC)."""
        start = fields.Datetime.to_datetime(date_from)
        stop = fields.Datetime.to_datetime(date_to)
        wc_domain = [('id', 'in', workcenter_ids)] if workcenter_ids else []
        workcenters = self.env['mrp.workcenter'].search(wc_domain)
        active_states = ('blocked', 'ready', 'progress', 'done')
        scheduled = self.search([
            ('workcenter_id', 'in', workcenters.ids),
            ('state', 'in', active_states),
            ('date_start', '<', stop), ('date_finished', '>', start),
        ], order='date_start, id')
        conflicts = scheduled._plan_conflicts()
        unscheduled = self.search([
            ('state', 'in', ('ready', 'blocked')), ('date_start', '=', False),
            ('workcenter_id', 'in', workcenters.ids),
            ('production_id.state', 'in', ('confirmed', 'progress', 'to_close')),
        ], order='priority desc, id', limit=200)
        return {
            'workcenters': [wc._plan_info(start, stop, scheduled) for wc in workcenters],
            'orders': [wo._plan_card(conflicts.get(wo.id, [])) for wo in scheduled],
            'unscheduled': [wo._plan_card([]) for wo in unscheduled],
            'now': fields.Datetime.to_string(fields.Datetime.now()),
        }

    def _plan_card(self, conflict_types):
        self.ensure_one()
        return {
            'id': self.id,
            'name': self.name,
            'mo': self.production_id.name,
            'mo_id': self.production_id.id,
            'product': self.product_id.display_name,
            'qty': self.qty_production,
            'uom': self.uom_id.name,
            'state': self.state,
            'workcenter_id': self.workcenter_id.id,
            'date_start': fields.Datetime.to_string(self.date_start) if self.date_start else False,
            'date_finished': fields.Datetime.to_string(self.date_finished) if self.date_finished else False,
            'duration_expected': self.duration_expected,
            'blocked_by': self.blocked_by_workorder_ids.mapped('name'),
            'deadline': fields.Datetime.to_string(self.production_id.date_deadline) if self.production_id.date_deadline else False,
            'priority': self.priority,
            'conflicts': conflict_types,
            'movable': self.state in ('ready', 'blocked'),
        }

    def _plan_conflicts(self):
        """{wo_id: [jenis]} — overlap (bentrok mesin), dependency (mulai sebelum pendahulu selesai), late (lewat tenggat)."""
        res = {}
        movable = self.filtered(lambda w: w.state in ('ready', 'blocked'))
        overlap = movable._get_conflicted_workorder_ids() if movable else {}     # inti menulis "IN ()" untuk himpunan kosong
        for wo in self:
            kinds = []
            if wo.id in overlap:
                kinds.append('overlap')
            if wo.date_start and any(b.date_finished and b.date_finished > wo.date_start
                                     for b in wo.blocked_by_workorder_ids):
                kinds.append('dependency')
            deadline = wo.production_id.date_deadline
            if deadline and wo.date_finished and wo.date_finished > deadline and wo.state != 'done':
                kinds.append('late')
            if kinds:
                res[wo.id] = kinds
        return res

    # ---------- aksi ----------
    def plan_move(self, date_start, workcenter_id=False):
        """Geser work order ke waktu (dan work center) baru; durasi dipertahankan."""
        self.ensure_one()
        if self.state not in ('ready', 'blocked'):
            raise UserError(self.env._('Hanya work order berstatus Siap/Terblokir yang bisa dijadwalkan ulang.'))
        new_start = fields.Datetime.to_datetime(date_start)
        workcenter = self.env['mrp.workcenter'].browse(workcenter_id) if workcenter_id else self.workcenter_id
        vals = {}
        if workcenter != self.workcenter_id:
            allowed = self.workcenter_id | self.workcenter_id.alternative_workcenter_ids
            if workcenter not in allowed:
                raise UserError(self.env._('%(wc)s bukan work center asli atau alternatif untuk %(wo)s.',
                                           wc=workcenter.name, wo=self.name))
            vals['workcenter_id'] = workcenter.id
            vals['duration_expected'] = self._get_duration_expected(alternative_workcenter=workcenter)
        elif not self.leave_id and not self.date_start:
            pass
        # selesai dihitung dari kalender work center tujuan
        end = self._calculate_date_finished(new_start, new_workcenter=workcenter)
        if self.leave_id:
            self.leave_id.write({
                'date_from': new_start, 'date_to': end,
                'calendar_id': workcenter.resource_calendar_id.id, 'resource_id': workcenter.resource_id.id})
            vals.update(date_start=new_start, date_finished=end)
            self.with_context(bypass_duration_calculation=True).write(vals)
        else:
            vals.update(date_start=new_start, date_finished=end)
            self.write(vals)
        return self._plan_card(self._plan_conflicts().get(self.id, []))

    def plan_auto(self, mode='forward'):
        """Jadwalkan otomatis pesanan produksi dari work order terpilih.

        forward: mulai sedini mungkin dari sekarang (kapasitas terbatas).
        backward: selesai selambat mungkin menjelang tenggat (date_deadline), mundur dari tenggat.
        """
        productions = self.production_id
        done = self.env['mrp.production']
        for mo in productions:
            pending = mo.workorder_ids.filtered(lambda w: w.state in ('ready', 'blocked'))
            if not pending:
                continue
            if mode == 'backward':
                mo._plan_backward()
            else:
                pending.filtered(lambda w: w.is_planned).action_unplan()
                mo.button_plan()
            done |= mo
        return len(done)

    @api.model
    def plan_auto_all(self, mode='forward'):
        orders = self.search([('state', 'in', ('ready', 'blocked')), ('date_start', '=', False),
                              ('production_id.state', 'in', ('confirmed', 'progress'))])
        return orders.plan_auto(mode)

    @api.model
    def plan_resolve_conflicts(self):
        """Jadwalkan ulang work order yang bentrok, dimulai dari yang berprioritas rendah/terakhir."""
        planned = self.search([('state', 'in', ('ready', 'blocked')), ('date_start', '!=', False),
                               ('date_finished', '>', fields.Datetime.now())])
        conflicts = planned._plan_conflicts()
        bad = planned.filtered(lambda w: 'overlap' in conflicts.get(w.id, []) or 'dependency' in conflicts.get(w.id, []))
        count = 0
        # yang bentrok dijadwalkan ulang berurutan; jadwal lain tetap
        for wo in bad.sorted(lambda w: (w.priority or '0', -w.id), reverse=False)[::-1]:
            if not wo.is_planned and not wo.date_start:
                continue
            mo = wo.production_id
            wo.production_id.workorder_ids.filtered(lambda w: w.state in ('ready', 'blocked') and w.is_planned).action_unplan()
            mo.button_plan()
            count += 1
        return count

    def plan_unschedule(self):
        mos = self.production_id
        mos.button_unplan()
        return True


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def _plan_backward(self):
        """Penjadwalan mundur dari tenggat: work order terakhir selesai di tenggat, lainnya menyusul sebelum itu."""
        self.ensure_one()
        end = self.date_deadline or self.date_finished or fields.Datetime.now() + timedelta(days=7)
        end = max(end, fields.Datetime.now() + timedelta(hours=1))
        orders = self.workorder_ids.filtered(lambda w: w.state in ('ready', 'blocked'))
        orders.action_unplan()
        # urutan terbalik: work order tanpa penerus dahulu
        remaining = orders
        planned_end = {}
        guard = 0
        while remaining and guard < 100:
            guard += 1
            ready = remaining.filtered(lambda w: all(n.id in planned_end or n not in orders for n in w.needed_by_workorder_ids))
            if not ready:
                ready = remaining[:1]
            for wo in ready:
                successors = [planned_end[n.id][0] for n in wo.needed_by_workorder_ids if n.id in planned_end]
                limit = min(successors) if successors else end
                slot_start, slot_stop = wo.workcenter_id._get_first_available_slot(
                    limit, wo.duration_expected, forward=False)
                if not slot_start:
                    raise UserError(self.env._('Tidak ada slot kosong untuk %s sebelum tenggat.', wo.name))
                wo.write({
                    'date_start': slot_start, 'date_finished': slot_stop,
                })
                planned_end[wo.id] = (slot_start, slot_stop)
            remaining -= ready
        self.is_planned = True
        return True


class MrpWorkcenter(models.Model):
    _inherit = 'mrp.workcenter'

    def _plan_info(self, start, stop, orders):
        self.ensure_one()
        mine = orders.filtered(lambda w: w.workcenter_id == self and w.state in ('ready', 'blocked', 'progress'))
        planned = 0.0
        for wo in mine:
            s, e = max(wo.date_start, start), min(wo.date_finished, stop)
            if e > s:
                planned += (e - s).total_seconds() / 60
        hours = self.resource_calendar_id.get_work_hours_count(start, stop, compute_leaves=False) if self.resource_calendar_id else 0
        available = hours * 60 * (self.time_efficiency or 100) / 100
        return {
            'id': self.id, 'name': self.name, 'state': self.working_state,
            'planned_minutes': round(planned), 'available_minutes': round(available),
            'load': round(100 * planned / available) if available else 0,
        }

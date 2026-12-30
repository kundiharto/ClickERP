"""Penghubung ClickERP Insights dengan peristiwa, struktur organisasi, persetujuan, SLA, dan WhatsApp Hub.

Perubahan dokumen tidak pernah menunggu mesin rekomendasi: peristiwanya hanya mencatat satu antrean, lalu cron yang menilai."""
import json
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_insights.lib.registry import context_provider
from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.exceptions import UserError
from odoo.tools import format_date

from .insight_catalog import discovery_inquiries

_logger = logging.getLogger(__name__)
QUEUE = 'insight.evaluate'
RUN = 'clickerp.insight.action.run'

# Aturan, versi, dan catatan tindakan hanya diubah orang lewat layarnya, tidak oleh asisten AI.
WRITE_DENIED_MODELS.update({
    'clickerp.insight', 'clickerp.insight.log', 'clickerp.insight.rule', 'clickerp.insight.rule.version', 'clickerp.insight.rule.test', 'clickerp.insight.audience', 'clickerp.insight.domain',
    'clickerp.insight.action', RUN, 'clickerp.insight.transition'})


def validity_target(record):
    return record.env[record.target_model].sudo().browse(record.target_id) if record.target_model in registry.SUBJECTS else None


# Dokumen lain yang ikut dinilai ulang saat dokumen ini berubah.
FOLLOWERS = {
    'pi.inquiry.line': lambda r: [r.inquiry_id],
    'pi.discovery.request': lambda r: [discovery_inquiries(r)],
    'pi.validity': lambda r: [validity_target(r)],
    'pi.supplier.quotation': lambda r: [r.env['pi.supplier.profile'].sudo().search([('partner_id', '=', r.partner_id.id)])],
    'clickerp.approval.approver': lambda r: [r.request_id, r.request_id._linked_record()],
    'pi.price.override': lambda r: [r.inquiry_id],
}


class DomainEvent(models.Model):
    _inherit = 'clickerp.domain.event'

    @api.model
    def _handlers_for(self, code):
        out = super()._handlers_for(code)
        return [*out, ('clickerp.insight.bridge', '_note_event')] if code in registry.EVENTS else out


class InsightBridge(models.AbstractModel):
    _name = 'clickerp.insight.bridge'
    _description = 'Penghubung Peristiwa ke Rekomendasi'

    def _note_event(self, event, payload):
        """Catat perpindahan tahap, lalu antrekan penilaian. Dijalankan di transaksi dokumennya, jadi dibuat sesingkat mungkin."""
        record = self.env[event.res_model].sudo().browse(event.res_id).exists() if event.res_model in self.env else None
        if not record:
            return
        process, service = registry.process_of(record._name), self.env['clickerp.insight.process']
        if process and event.code == 'work.source.changed':
            before = (payload.get('before') or {}).get('stage')
            service._note_move(record, before if before in process.stages else None, service._stage_of(process, record), event.occurred_at, payload.get('actor') or False)
        elif process and event.code == 'pi.product.state.changed':
            service._note_move(record, payload.get('from'), payload.get('to'), event.occurred_at)
        targets = [record, *(FOLLOWERS[record._name](record) if record._name in FOLLOWERS else ())]
        queued = False
        for group in targets:
            for target in (group or ()):
                queued |= self._queue(event, target)
        if queued:
            self.env.ref('clickerp_pi_core.ir_cron_pi_events').sudo()._trigger()

    def _queue(self, event, record):
        """Satu dokumen cukup menunggu sekali per jenis peristiwa, walau berubah berkali-kali."""
        if record._name not in registry.SUBJECTS or not self.env['clickerp.insight.engine']._rules_for(record._name, event.code):
            return False
        Event, payload = self.env['clickerp.domain.event'].sudo(), {'event': event.code}
        if Event.search_count([('code', '=', QUEUE), ('state', '=', 'pending'), ('res_model', '=', record._name), ('res_id', '=', record.id), ('payload_json', '=', json.dumps(payload))], limit=1):
            return False
        Event._emit(QUEUE, record, payload, key=f'{QUEUE}:{event.id}:{record._name}:{record.id}')
        return True

    @on_event(QUEUE)
    def _evaluate(self, event, payload):
        """Penangan antrean. Galatnya dibiarkan naik supaya antrean mencoba lagi dengan jeda."""
        self.env['clickerp.insight.engine'].sudo()._evaluate_document(event.res_model, event.res_id, payload.get('event') or '')


class InsightEngine(models.AbstractModel):
    _inherit = 'clickerp.insight.engine'

    @api.model
    def _employees(self, user):
        return self.env['hr.employee'].sudo().with_context(allowed_company_ids=user.sudo().company_ids.ids).search([('user_id', '=', user.id)])

    @api.model
    def _managers(self, user):
        """Atasan langsung, atau kepala departemen bila atasannya tidak diisi."""
        out = self.env['res.users'].sudo()
        for employee in self._employees(user):
            out |= employee.parent_id.user_id or employee.department_id.manager_id.user_id
        return (super()._managers(user) | out).filtered(lambda u: u.active and not u.share) - user

    @api.model
    def _people(self, record, kind):
        """Pesanan yang barangnya mundur: bila atasan sales-nya belum diisi di data karyawan, pemimpin tim penjualannya yang dikabari."""
        out = super()._people(record, kind)
        if not out and record._name == 'sale.order' and kind == 'owner_manager' and record.sudo()._is_delayed():
            out = record.sudo().team_id.user_id.filtered(lambda u: u.active and not u.share)
        return out

    @api.model
    def _away(self, user):
        """Sedang cuti yang sudah disetujui. Jenis dan alasannya tidak dibaca."""
        employees, now = self._employees(user), fields.Datetime.now()
        return bool(employees and self.env['hr.leave'].sudo().search_count([('employee_id', 'in', employees.ids), ('state', '=', 'validate'), ('date_from', '<=', now), ('date_to', '>=', now)], limit=1))

    @api.model
    def _stand_ins(self, user):
        """Pengganti persetujuan yang sedang berlaku didahulukan; bila tidak ada dan orangnya cuti, atasannya."""
        chosen = self.env['clickerp.approval.delegation'].sudo()._resolve(user)[0] - user
        return super()._stand_ins(user) | (chosen or (self._managers(user) if self._away(user) else self.env['res.users']))

    @api.model
    def _scopes(self, user):
        """Tim mengikuti struktur organisasi. Departemen hanya untuk kepala departemennya. Isi tiap baris tetap diperiksa menurut hak bacanya."""
        out = super()._scopes(user)
        team = user.sudo().work_team_user_ids
        if team:
            out['team'] = team
        departments = self.env['hr.department'].sudo().search([('manager_id', 'in', self._employees(user).ids)]) if self._employees(user) else None
        if departments:
            members = self.env['hr.employee'].sudo().with_context(allowed_company_ids=user.sudo().company_ids.ids).search([('department_id', 'child_of', departments.ids)])
            out['department'] = members.user_id | user
        return {key: out[key] for key in ('mine', 'team', 'department', 'organization') if key in out}

    @api.model
    def _cron_run(self):
        super()._cron_run()
        old = self.env['clickerp.domain.event'].sudo().search([('code', '=', QUEUE), ('state', '=', 'done'), ('occurred_at', '<', fields.Datetime.now() - timedelta(days=14))], limit=2000)
        old.unlink()


# ---------------------------------------------------------------------- isi laci konteks, dibaca dengan hak pengguna
@context_provider('approval')
def approval_rows(env, record):
    labels = dict(env['clickerp.approval.request']._fields['state']._description_selection(env))
    domain = [('id', '=', record.id)] if record._name == 'clickerp.approval.request' else [('res_model', '=', record._name), ('res_id', '=', record.id)]
    return [{'text': f'{r.name}: {labels[r.state]}', 'who': ', '.join(r.approver_ids.filtered(lambda a: a.status == 'pending').user_id.mapped('name')), 'at': fields.Datetime.to_string(r.create_date), 'kind': 'fact'}
            for r in env['clickerp.approval.request'].search(domain, limit=5)]


def sla_of(env, record):
    domain = [('id', '=', record.id)] if record._name == 'clickerp.sla.instance' else [('res_model', '=', record._name), ('res_id', '=', record.id)]
    return env['clickerp.sla.instance'].search(domain, limit=5, order='id desc')


@context_provider('sla')
def sla_rows(env, record):
    out = []
    for item in sla_of(env, record):
        text = env._('%(p)s: %(n)s%% waktu terpakai', p=item.process_id.name, n=item.progress_percent) if item.is_open else env._('%s: selesai', item.process_id.name)
        out.append({'text': text + (env._(', melewati target') if item.breached else ''), 'late': item.breached, 'who': item.owner_id.name or '', 'at': fields.Datetime.to_string(item.due_at) if item.due_at else '', 'kind': 'fact'})
    return out


@context_provider('consequence')
def sla_risk(env, record):
    out = []
    for item in sla_of(env, record).filtered(lambda i: i.is_open and not i.breached and i.due_at):
        out.append({'text': env._('Melewati target SLA pada %s bila tidak selesai', format_date(env, item.due_at, lang_code='id_ID', date_format='d MMM y')), 'kind': 'prediction'})
    return out


@context_provider('communication')
def wa_rows(env, record):
    """OmniCRM tetap pemilik percakapannya. Di sini hanya jejak kirim dan ringkasan balasan yang boleh dibaca pengguna ini."""
    labels = dict(env['clickerp.wa.dispatch.log']._fields['state']._description_selection(env))
    out = []
    for log in env['clickerp.wa.dispatch.log'].search([('res_model', '=', record._name), ('res_id', '=', record.id)], limit=8, order='id desc'):
        out.append({'text': env._('WhatsApp ke %(p)s: %(s)s', p=log.partner_id.name or log.recipient_phone_e164, s=labels.get(log.state, log.state)), 'who': log.sent_by_user_id.name, 'at': fields.Datetime.to_string(log.sent_at or log.create_date), 'kind': 'fact'})
        if log.replied_at:
            out.append({'text': env._('Dibalas: %s', log.reply_summary or env._('isi balasan ada di OmniCRM')), 'who': log.partner_id.name or '', 'at': fields.Datetime.to_string(log.replied_at), 'kind': 'fact'})
    return out


# ---------------------------------------------------------------------- tindakan
class InsightActionRun(models.Model):
    _inherit = 'clickerp.insight.action.run'

    def _submit_for_approval(self):
        """Gerbang Persetujuan yang sama dengan modul lain. Pemohon tidak pernah menjadi penyetuju tindakannya sendiri."""
        self.ensure_one()
        run, _ = self.sudo(), self.env._
        category = self.env.ref('clickerp_roles.category_insight_action').sudo()
        lines = run.action_id.description or run.name
        request = self.env['clickerp.approval.request'].sudo().with_user(run.user_id).sudo().create({
            'name': _('%(a)s: %(d)s', a=run.name, d=run.res_name), 'category_id': category.id, 'request_owner_id': run.user_id.id, 'company_id': (run.company_id or self.env.company).id, 'reference': run.res_name,
            'res_model': RUN, 'res_id': run.id, 'reason': _('%(t)s. %(l)s', t=run.insight_id.title, l=lines)})
        request.approver_ids.filtered(lambda a: a.user_id == run.user_id).unlink()
        if not request.approver_ids:
            raise guide_error(self.env, _('Belum ada penyetuju selain Anda. Isi atasan Anda di data karyawan, atau penyetuju pada kategori “%s” di Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan.', category.name),
                              'clickerp_approvals.action_category', _('Buka Kategori Persetujuan'), res_id=category.id)
        request.action_confirm()
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.approval.request', 'res_id': request.id, 'views': [[False, 'form']], 'target': 'current'}

    def _clickerp_on_approval(self, request, state):
        for run in self:
            if state == 'approved':
                request._check_insight_approver()
            run._decided(state == 'approved', self.env.user)


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _insight_requests(self):
        return self.sudo().filtered(lambda r: r.res_model == RUN)

    def _check_insight_approver(self):
        for request in self._insight_requests():
            if self.env.user in request.request_owner_id | request.create_uid:
                raise UserError(self.env._('Tindakan dari Insights tidak bisa disetujui oleh pengajunya sendiri.'))

    def action_approve(self):
        self._check_insight_approver()
        return super().action_approve()

    def action_force_approve(self):
        self._check_insight_approver()
        return super().action_force_approve()

    def _check_insight_reuse(self):
        if self._insight_requests():
            raise UserError(self.env._('Permintaan ini milik satu tindakan yang sudah diputuskan. Ajukan lagi dari rekomendasinya supaya kondisinya diperiksa ulang.'))

    def action_draft(self):
        self._check_insight_reuse()
        return super().action_draft()

    def action_withdraw(self):
        self.filtered(lambda r: r.state != 'pending')._check_insight_reuse()
        return super().action_withdraw()

    def action_cancel(self):
        res = super().action_cancel()
        for request in self._insight_requests():
            run = request._linked_record()
            if run is not None:
                run._cancelled(self.env.user)
        return res


# ---------------------------------------------------------------------- tombol dokumen yang dipanggil dari rekomendasi
class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_insight_invoice(self):
        """Layar pilihan faktur yang sama dengan tombol di pesanan."""
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('sale.action_view_sale_advance_payment_inv'), 'context': {'active_model': self._name, 'active_id': self.id, 'active_ids': self.ids}}


class Orderpoint(models.Model):
    _inherit = 'stock.warehouse.orderpoint'

    def action_insight_replenish(self):
        self.ensure_one()
        return self.action_buyer_reorder()

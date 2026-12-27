"""Dokumen lintas modul yang diukur oleh Kinerja Kerja.

Setiap dokumen hanya menerjemahkan statusnya menjadi keadaan kerja. Waktu, jeda, dan nilainya dihitung `clickerp_performance`."""
from odoo import fields, models

from odoo.addons.clickerp_approvals.models.request import TODO

MIXIN = 'clickerp.work.source.mixin'


def person(*users):
    """Orang pertama yang benar-benar pengguna internal, bukan sistem."""
    for user in users:
        if user and not user.share and not user._is_superuser():
            return user.id
    return False


def root_of(record):
    """Satu nomor alur untuk inquiry, pencarian, penawaran, dan persetujuan yang berasal dari peluang yang sama."""
    return record._work_correlation() if record and hasattr(record, '_work_correlation') else False


class PiInquiry(models.Model):
    _name = 'pi.inquiry'
    _inherit = ['pi.inquiry', MIXIN]

    _work_fields = ('state', 'owner_id', 'lead_id')
    _WORK_PHASES = {'new': 'active', 'analyzing': 'active', 'matched': 'active', 'sourcing': 'handoff', 'quoted': 'external', 'won': 'done', 'lost': 'done', 'unfulfillable': 'done', 'cancelled': 'cancelled'}

    def _work_codes(self):
        return ('inquiry',)

    def _work_state(self):
        return {'process': 'inquiry', 'stage': self.state, 'phase': self._WORK_PHASES[self.state], 'owner': person(self.owner_id), 'responded': self.state != 'new'}

    def _work_correlation(self):
        return f'crm.lead:{self.lead_id.id}' if self.lead_id else super()._work_correlation()


class PiDiscovery(models.Model):
    _name = 'pi.discovery.request'
    _inherit = ['pi.discovery.request', MIXIN]

    _work_fields = ('state', 'owner_id', 'due_date')
    _WORK_PHASES = {'resolved': 'done', 'cannot_fulfill': 'done', 'cancelled': 'cancelled'}

    def _work_codes(self):
        return ('discovery',)

    def _work_state(self):
        return {'process': 'discovery', 'stage': self.state, 'phase': self._WORK_PHASES.get(self.state, 'active'), 'owner': person(self.owner_id), 'responded': self.state != 'new', 'deadline': self.due_date}

    def _work_correlation(self):
        origin = self.env['pi.discovery.origin'].sudo().search([('discovery_id', '=', self.id), ('res_model', 'in', ('pi.inquiry', 'pi.inquiry.line'))], limit=1)
        source = self.env[origin.res_model].sudo().browse(origin.res_id).exists() if origin else None
        return root_of(source.inquiry_id if source and source._name == 'pi.inquiry.line' else source) or super()._work_correlation()


class PiSupplierQuotation(models.Model):
    _name = 'pi.supplier.quotation'
    _inherit = ['pi.supplier.quotation', MIXIN]

    _work_fields = ('state', 'owner_id')

    def _work_codes(self):
        return ('supplier_quotation',)

    def _work_state(self):
        return {'process': 'supplier_quotation', 'stage': self.state, 'phase': {'received': 'active', 'withdrawn': 'cancelled'}.get(self.state, 'done'), 'owner': person(self.owner_id)}


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', MIXIN]

    _work_fields = ('state', 'user_id')

    def _work_codes(self):
        return ('quotation',)

    def _work_state(self):
        if 'website_id' in self._fields and self.website_id:   # keranjang belanja di situs web bukan pekerjaan staf
            return None
        return {'process': 'quotation', 'stage': self.state, 'phase': {'draft': 'active', 'cancel': 'cancelled'}.get(self.state, 'done'), 'owner': person(self.user_id)}

    def _work_correlation(self):
        lead = self.opportunity_id if 'opportunity_id' in self._fields else False
        return f'crm.lead:{lead.id}' if lead else super()._work_correlation()


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', MIXIN]

    _work_fields = ('state', 'user_id')

    def _work_codes(self):
        return ('purchase',)

    def _work_state(self):
        phase = {'draft': 'active', 'sent': 'external', 'to approve': 'approval', 'cancel': 'cancelled'}.get(self.state, 'done')
        return {'process': 'purchase', 'stage': self.state, 'phase': phase, 'owner': person(self.user_id)}


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', MIXIN]

    _work_fields = ('state', 'auto_post')

    def _work_codes(self):
        return ('invoice', 'vendor_bill')

    def _work_state(self):
        if self.move_type in ('entry', False) or self.auto_post not in (False, 'no'):   # terbit sendiri pada tanggalnya
            return None
        # Tenaga penjual pada faktur bukan pembuatnya, jadi yang dinilai adalah yang menyusunnya.
        return {'process': 'invoice' if self.is_sale_document(include_receipts=True) else 'vendor_bill', 'stage': self.state,
                'phase': {'draft': 'active', 'cancel': 'cancelled'}.get(self.state, 'done'), 'owner': person(self.create_uid)}


class HelpdeskTicket(models.Model):
    _name = 'clickerp.helpdesk.ticket'
    _inherit = ['clickerp.helpdesk.ticket', MIXIN]

    _work_fields = ('stage_id', 'user_id', 'team_id', 'first_response_date', 'active')

    def _work_codes(self):
        return ('helpdesk',)

    def _work_state(self):
        if not self.active or self.stage_id.is_cancel:
            phase = 'cancelled'
        elif self.closed:
            phase = 'done'
        else:
            phase = 'external' if self.stage_id in self.sla_ids.sla_id.exclude_stage_ids else 'active'
        return {'process': 'helpdesk', 'stage': self.stage_id.name or '-', 'phase': phase, 'owner': person(self.user_id), 'responded': bool(self.first_response_date)}


class CreativeRequest(models.Model):
    _name = 'pi.creative.request'
    _inherit = ['pi.creative.request', MIXIN]

    _work_fields = ('state', 'assignee_id', 'due_date', 'revision_count')
    _work_reject = frozenset({('review', 'revision')})

    def _work_codes(self):
        return ('creative',)

    def _work_state(self):
        phase = {'review': 'approval', 'approved': 'done', 'delivered': 'done', 'cancelled': 'cancelled'}.get(self.state, 'active')
        return {'process': 'creative', 'stage': self.state, 'phase': phase, 'owner': person(self.assignee_id), 'responded': self.state not in ('new', 'brief_ready'),
                'deadline': self.due_date, 'counter': self.revision_count}


class PiContent(models.Model):
    _name = 'pi.content'
    _inherit = ['pi.content', MIXIN]

    _work_fields = ('state', 'owner_id', 'due_date')
    _work_rework = frozenset({('review', 'drafting')})
    _work_reject = frozenset({('review', 'drafting')})
    _WORK_PHASES = {'idea': None, 'planned': None, 'drafting': 'active', 'update_needed': 'active', 'review': 'approval', 'unpublished': 'cancelled', 'archived': 'cancelled'}

    def _work_codes(self):
        return ('content',)

    def _work_state(self):
        return {'process': 'content', 'stage': self.state, 'phase': self._WORK_PHASES.get(self.state, 'done'), 'owner': person(self.owner_id), 'deadline': self.due_date}


class PiPublication(models.Model):
    _name = 'pi.publication'
    _inherit = ['pi.publication', MIXIN]

    _work_fields = ('state', 'planned_date')
    _WORK_PHASES = {'scheduled': 'active', 'published': 'done', 'unpublished': 'cancelled'}

    def _work_codes(self):
        return ('publication',)

    def _work_state(self):
        return {'process': 'publication', 'stage': self.state, 'phase': self._WORK_PHASES.get(self.state), 'owner': person(self.website_id.owner_id), 'deadline': self.planned_date}

    def _work_correlation(self):
        return root_of(self.content_id) or super()._work_correlation()


class HrLeave(models.Model):
    _name = 'hr.leave'
    _inherit = ['hr.leave', MIXIN]

    _work_fields = ('state', 'employee_id')

    def _work_codes(self):
        return ('leave',)

    def _work_state(self):
        phase = {'confirm': 'active', 'validate1': 'active', 'cancel': 'cancelled'}.get(self.state, 'done')
        # Jenis cuti bisa memuat keterangan kesehatan, jadi tidak ikut tercatat.
        return {'process': 'leave', 'stage': self.state, 'phase': phase, 'owner': person(self._get_responsible_for_approval()) if phase == 'active' else False, 'name': self.env._('Cuti %s', self.employee_id.name or '')}


class MailActivity(models.Model):
    _name = 'mail.activity'
    _inherit = ['mail.activity', MIXIN]

    _work_fields = ('user_id', 'date_deadline', 'active')

    def _work_codes(self):
        return ('activity',)

    def _work_state(self):
        """Aktivitas pada dokumen yang sudah diukur tidak dihitung lagi, supaya satu pekerjaan tidak menjadi dua beban."""
        skip = [self.env.ref(x, raise_if_not_found=False) for x in (TODO, 'clickerp_performance.activity_sla')]
        if not self.res_model or self.activity_type_id in [t for t in skip if t] or self.res_model == 'clickerp.approval.request' or hasattr(self.env.get(self.res_model), '_work_state'):
            return None
        return {'process': 'activity', 'stage': 'open' if self.active else 'done', 'phase': 'active' if self.active else 'done', 'owner': person(self.user_id), 'deadline': self.date_deadline,
                'validation': 'na', 'name': self.summary or self.activity_type_id.name}


class ApprovalApprover(models.Model):
    """Jam setiap penyetuju berjalan sendiri sejak gilirannya."""
    _name = 'clickerp.approval.approver'
    _inherit = ['clickerp.approval.approver', MIXIN]

    _work_fields = ('status', 'user_id', 'delegated_by_id')

    def _work_codes(self):
        return ('approval',)

    def _work_state(self):
        source = self.request_id._work_document()
        return {'process': 'approval', 'stage': self.status, 'phase': {'new': None, 'pending': 'active', 'cancel': 'cancelled'}.get(self.status, 'done'), 'name': self.request_id.name,
                'owner': person(self.delegated_by_id, self.user_id), 'performer': person(self.user_id), 'parent': [source._name, source.id] if source else None}

    def _work_correlation(self):
        return root_of(self.request_id._work_document()) or f'clickerp.approval.request:{self.request_id.id}'


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _work_document(self):
        """Dokumen terukur yang ikut menunggu permintaan ini, atau None."""
        record = self.sudo()._linked_record()
        if record and record._name in ('clickerp.quotation.discount', 'clickerp.sale.exception', 'pi.price.override'):
            record = record.order_id if 'order_id' in record._fields and record.order_id else record.inquiry_id if 'inquiry_id' in record._fields else None
        return record if record and hasattr(record, '_work_state') else None

    def write(self, vals):
        if 'state' not in vals:
            return super().write(vals)
        before = {rec.id: rec.state == 'pending' for rec in self}
        res = super().write(vals)
        for rec in self:
            waiting = rec.state == 'pending'
            source = rec._work_document() if waiting != before[rec.id] else None
            if source and source._work_enabled():
                source._work_dispatch('work.source.wait', {'open': waiting, 'kind': 'approval', 'source': f'approval:{rec.id}', 'actor': person(self.env.user)})
        return res


class WaDispatchLog(models.Model):
    """Pesan yang benar-benar terkirim adalah bukti respons; balasan pelanggan mengakhiri masa menunggunya. Tidak ada isi percakapan yang disalin."""
    _inherit = 'clickerp.wa.dispatch.log'

    def _work_evidence(self, moment, **payload):
        record = self.sudo()._target()
        if record and hasattr(record, '_work_state') and record._work_enabled():
            record._work_dispatch('work.evidence', {'at': min(moment or fields.Datetime.now(), self.env['clickerp.work.hours']._now()).isoformat(), **payload})

    def _apply_status(self, status, moment=None, error='', message=''):
        before = self.sudo().sent_at
        res = super()._apply_status(status, moment, error, message)
        if not before and self.sudo().sent_at and not self.sudo().parent_id:
            self._work_evidence(self.sudo().sent_at, responded=True, actor=person(self.sudo().sent_by_user_id), detail=self.env._('WhatsApp terkirim'))
        return res

    def _note_reply(self, moment, summary=''):
        res = super()._note_reply(moment, summary)
        self._work_evidence(moment, resume_external=True, detail=self.env._('Pelanggan membalas WhatsApp'))
        return res


class KpiProfile(models.Model):
    _inherit = 'clickerp.kpi.profile'

    _ROLE_CODES = (('clickerp_roles.role_admin', 'umum'), ('clickerp_roles.role_director', 'manager'), ('clickerp_roles.role_sales_manager', 'manager'), ('clickerp_roles.role_service_manager', 'manager'),
                   ('clickerp_roles.role_production_manager', 'manager'), ('clickerp_roles.role_hr_manager', 'manager'), ('clickerp_roles.role_supply_manager', 'manager'), ('clickerp_roles.role_finance_manager', 'manager'), ('clickerp_roles.role_service', 'cs'), ('clickerp_roles.role_accountant', 'finance'),
                   ('clickerp_roles.role_supply', 'purchasing'), ('clickerp_roles.role_sales', 'sales'), ('clickerp_pi_core.group_pi_creative', 'markom'), ('clickerp_pi_core.group_pi_content', 'publish'))

    def _fallback_code(self, employee):
        user = employee.sudo().user_id
        return next((code for group, code in self._ROLE_CODES if user and user.has_group(group)), None) or super()._fallback_code(employee)

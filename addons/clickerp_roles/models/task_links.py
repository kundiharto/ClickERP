"""Dokumen bisnis yang dapat punya tugas. Tombol, hitungan, dan formulirnya berasal dari `clickerp.task.mixin` (clickerp_project).

`_task_end()` sengaja memakai akhir yang sesungguhnya, misalnya pesanan yang sudah dikirim dan ditagih, bukan sekadar dikonfirmasi."""
from odoo import models

MIXIN = 'clickerp.task.mixin'
NEVER = [('id', '=', False)]


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', MIXIN]

    def _task_end(self):
        return [('state', '=', 'sale'), ('invoice_status', '=', 'invoiced'), ('delivery_status', 'not in', ('pending', 'started', 'partial'))], [('state', '=', 'cancel')]


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', MIXIN]

    def _task_end(self):
        return [('state', '=', 'purchase'), ('invoice_status', '=', 'invoiced'), ('receipt_status', 'not in', ('pending', 'partial'))], [('state', '=', 'cancel')]


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', MIXIN]

    def _task_end(self):
        return [('state', '=', 'posted'), ('payment_state', 'in', ('in_payment', 'paid', 'reversed'))], [('state', '=', 'cancel')]


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', MIXIN]

    def _task_end(self):
        return [('won_status', '=', 'won')], [('won_status', '=', 'lost')]


class StockPicking(models.Model):
    _name = 'stock.picking'
    _inherit = ['stock.picking', MIXIN]

    def _task_end(self):
        return [('state', '=', 'done')], [('state', '=', 'cancel')]


class ManufacturingOrder(models.Model):
    _name = 'mrp.production'
    _inherit = ['mrp.production', MIXIN]

    def _task_end(self):
        return [('state', '=', 'done')], [('state', '=', 'cancel')]


class HrApplicant(models.Model):
    _name = 'hr.applicant'
    _inherit = ['hr.applicant', MIXIN]

    def _task_end(self):
        return [('application_status', 'in', ('hired',))], [('application_status', 'in', ('refused', 'archived'))]


class QualityAlert(models.Model):
    _name = 'clickerp.quality.alert'
    _inherit = ['clickerp.quality.alert', MIXIN]

    def _task_end(self):
        return [('date_close', '!=', False)], NEVER


class EngineeringChange(models.Model):
    _name = 'clickerp.eco'
    _inherit = ['clickerp.eco', MIXIN]

    def _task_end(self):
        return [('state', '=', 'done')], [('state', '=', 'cancel')]


class HelpdeskTicket(models.Model):
    _name = 'clickerp.helpdesk.ticket'
    _inherit = ['clickerp.helpdesk.ticket', MIXIN]

    def _task_end(self):
        return [('closed', '=', True)], [('closed', '=', False), ('active', '=', False)]

    def action_create_fsm_task(self, technician=None, start=False, end=False):
        """Tugas lapangan ikut tertaut, sehingga petugasnya dapat kembali ke tiket."""
        action = super().action_create_fsm_task(technician, start, end)
        self.fsm_task_id.sudo().write({'pi_origin_model': self._name, 'pi_origin_id': self.id})
        return action


class PiInquiry(models.Model):
    _name = 'pi.inquiry'
    _inherit = ['pi.inquiry', MIXIN]

    def _task_end(self):
        return [('state', '=', 'won')], [('state', 'in', ('lost', 'unfulfillable', 'cancelled'))]

    def _task_origins(self):
        """Tugas pencarian produk dibuat dari baris kebutuhan."""
        return [*super()._task_origins(), ('pi.inquiry.line', self.sudo().line_ids.ids)]


class CreativeRequest(models.Model):
    _name = 'pi.creative.request'
    _inherit = ['pi.creative.request', MIXIN]

    def _task_end(self):
        return [('state', '=', 'delivered')], [('state', '=', 'cancelled')]


class PiContent(models.Model):
    _name = 'pi.content'
    _inherit = ['pi.content', MIXIN]

    def _task_end(self):
        return [('state', '=', 'published')], [('state', 'in', ('unpublished', 'archived'))]

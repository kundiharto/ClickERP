"""Tombol "Tanya AI" pada form semua modul bisnis: server action terikat yang membuka asisten dengan perintah awal
tentang rekaman yang sedang dibuka."""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

ASK_MODELS = [
    'sale.order', 'purchase.order', 'account.move', 'account.payment', 'stock.picking', 'stock.quant', 'product.template', 'res.partner',
    'crm.lead', 'hr.employee', 'hr.leave', 'hr.payslip', 'project.task', 'mrp.production', 'mrp.bom', 'maintenance.request',
    'clickerp.helpdesk.ticket', 'clickerp.appointment.booking', 'clickerp.planning.slot', 'clickerp.sign.request',
    'clickerp.approval.request', 'clickerp.documents.document', 'clickerp.knowledge.article', 'clickerp.eco', 'clickerp.quality.alert',
    'clickerp.appraisal', 'clickerp.anomaly', 'account.batch.payment', 'clickerp.account.asset',
]
CODE = ("if records:\n"
        "    action = {'type': 'ir.actions.client', 'tag': 'clickerp_ai.ask', 'target': 'new',\n"
        "              'params': {'prompt': env['clickerp.ai.ask'].prompt_for(records[0])}}\n")


class AiAsk(models.AbstractModel):
    _name = 'clickerp.ai.ask'
    _description = 'Pembantu tombol Tanya AI'

    @api.model
    def prompt_for(self, record):
        return (f'Analisis rekaman {record._description or record._name} “{record.display_name}” '
                f'(model {record._name}, id {record.id}): ringkas kondisinya, tandai risiko atau kejanggalan, '
                f'dan rekomendasikan langkah berikutnya. Gunakan alat untuk membaca datanya.')

    @api.model
    def _register_ask_actions(self):
        """Idempoten: buat server action 'Tanya AI' untuk tiap model yang terpasang."""
        Server = self.env['ir.actions.server'].sudo()
        for model in ASK_MODELS:
            if model not in self.env:
                continue
            ir_model = self.env['ir.model']._get(model)
            if Server.search_count([('binding_model_id', '=', ir_model.id), ('name', '=', 'Tanya AI')]):
                continue
            try:
                Server.create({'name': 'Tanya AI', 'model_id': ir_model.id, 'state': 'code', 'code': CODE,
                               'binding_model_id': ir_model.id, 'binding_type': 'action', 'binding_view_types': 'form'})
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Gagal membuat aksi Tanya AI untuk %s', model)

    def _register_hook(self):
        res = super()._register_hook()
        self._register_ask_actions()
        return res


"""Daftar tolak AI/agen untuk model Sourcing: asisten tidak boleh mengubah kutipan, biaya, kelayakan pemasok, atau hasil verifikasi."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'pi.supplier.profile', 'pi.supplier.role', 'pi.supplier.quotation', 'pi.supplier.quotation.line', 'pi.cost.analysis', 'pi.cost.component',
    'pi.discovery.request', 'pi.discovery.origin', 'pi.discovery.option', 'pi.verification.item', 'pi.verification.template',
    'pi.verification.template.item', 'pi.sourcing.settings', 'pi.supplier.exception', 'pi.supplier.exception.request', 'pi.supplier.suspend',
})
for _model, _fields in {
    'pi.offer.version': {'quotation_line_id', 'cost_analysis_id'},
}.items():
    WRITE_DENIED_FIELDS.setdefault(_model, set()).update(_fields)

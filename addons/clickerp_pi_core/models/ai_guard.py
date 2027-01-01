"""Daftar tolak AI/agen: asisten tidak boleh mengubah versi penawaran, masa berlaku, persetujuan, kebijakan, maupun blokir."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'pi.offer', 'pi.offer.version', 'pi.offer.version.tier', 'pi.validity', 'pi.eligibility.policy', 'pi.eligibility.log',
    'pi.decision', 'pi.verification', 'pi.product.document.type', 'clickerp.domain.event', 'clickerp.domain.event.handled',
    'clickerp.approval.approver', 'clickerp.approval.category', 'clickerp.approval.category.approver', 'clickerp.approval.gate',
    'clickerp.approval.item', 'clickerp.approval.change',
})
for _model, _fields in {
    'product.template': {'pi_state', 'pi_blocked', 'pi_block_reason', 'pi_eligibility_status', 'pi_eligibility_checked_at'},
    'product.product': {'pi_state', 'pi_blocked', 'pi_block_reason', 'pi_eligibility_status', 'pi_eligibility_checked_at'},
    'clickerp.approval.request': {'state', 'forced', 'approver_ids'},
}.items():
    WRITE_DENIED_FIELDS.setdefault(_model, set()).update(_fields)

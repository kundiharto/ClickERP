"""Daftar tolak AI/agen: harga, biaya, dan persetujuan di bawah lantai hanya diputuskan manusia."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'pi.pricing.profile', 'pi.pricing.rule', 'pi.landed.cost.sheet', 'pi.price.recommendation', 'pi.price.override',
})
for _model, _fields in {
    'pi.inquiry.line': {'selected_unit_price', 'price_source', 'pricing_status', 'latest_recommendation_id', 'requires_reconfirm_cost',
                        'price_override_id'},
    'sale.order.line': {'pi_price_override_id'},
}.items():
    WRITE_DENIED_FIELDS.setdefault(_model, set()).update(_fields)

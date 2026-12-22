"""Daftar tolak AI/agen untuk model Dossier: asisten tidak boleh menetapkan verifikasi spesifikasi atau menyunting spesifikasi/relasi."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'pi.spec.attribute', 'pi.product.spec', 'pi.product.relation', 'pi.product.application', 'pi.product.faq', 'pi.spec.impact',
})
for _model, _fields in {
    'product.template': {'pi_spec_revision', 'pi_dossier_score', 'pi_dossier_checked_at'},
    'product.product': {'pi_spec_revision', 'pi_dossier_score', 'pi_dossier_checked_at'},
}.items():
    WRITE_DENIED_FIELDS.setdefault(_model, set()).update(_fields)

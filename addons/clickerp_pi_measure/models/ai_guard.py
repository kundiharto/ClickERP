"""AI tidak boleh mengubah master pengukuran, status verifikasi, atau memutuskan usulan kategori."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'pi.measurement.scale', 'pi.measurement.scale.link', 'pi.measurement.unit', 'pi.measurement.lookup', 'pi.measurement.lookup.point',
    'pi.measurement.parameter', 'pi.measurement.method', 'pi.material', 'pi.application', 'pi.standard', 'pi.category.proposal', 'pi.brand',
    'res.partner.industry',
})

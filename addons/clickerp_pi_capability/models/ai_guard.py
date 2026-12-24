"""AI tidak boleh menulis angka teknis atau preset; usulannya harus lewat manusia."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'pi.product.capability', 'pi.capability.preset'})

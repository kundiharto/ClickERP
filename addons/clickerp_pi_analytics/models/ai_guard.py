"""Katalog metrik adalah definisi resmi perusahaan: asisten boleh membaca, tidak boleh mengubah."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'pi.metric'})

"""Asisten AI tidak boleh mengirim WhatsApp, mengubah izin nomor, atau menyentuh catatannya."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({
    'clickerp.wa.user.mapping', 'clickerp.wa.inbox', 'clickerp.wa.inbox.permission', 'clickerp.wa.model.binding', 'clickerp.wa.template',
    'clickerp.wa.dispatch.log', 'clickerp.wa.outbox.event', 'clickerp.wa.webhook.event', 'clickerp.wa.contact.preference',
    'clickerp.wa.trackable.link', 'clickerp.wa.link.event', 'clickerp.wa.composer', 'clickerp.wa.history', 'clickerp.wa.forget.log',
})

"""Daftar tolak AI/agen: asisten tidak boleh mendaftarkan website (jalur permintaan keluar), mengubah status, atau menerbitkan."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'pi.website', 'pi.product.website', 'pi.content', 'pi.content.version', 'pi.publication', 'pi.publication.confirm', 'pi.link.check',
                            'pi.url.history', 'pi.url.change.wizard'})

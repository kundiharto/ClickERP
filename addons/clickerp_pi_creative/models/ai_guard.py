"""Daftar tolak AI/agen: asisten tidak boleh menyetujui, memensiunkan, atau mengubah status aset, permintaan, dan katalog kreatif."""
from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'pi.creative.request', 'pi.creative.brief', 'pi.creative.claim', 'pi.catalog', 'pi.catalog.line', 'pi.asset.type'})
WRITE_DENIED_FIELDS.setdefault('clickerp.documents.document', set()).update({
    'pi_creative_state', 'pi_approval_request_id', 'pi_submitter_id', 'pi_approved_version_id', 'pi_approved_by', 'pi_approved_at',
    'pi_retired_reason', 'pi_retired_at', 'pi_spec_stale', 'pi_spec_stale_revision', 'pi_offer_version_ids', 'pi_claims_checked'})
WRITE_DENIED_MODELS.add('clickerp.documents.version')
WRITE_DENIED_MODELS.update({'pi.asset.comment', 'pi.creative.task.template', 'pi.creative.ai.wizard', 'pi.asset.review'})
WRITE_DENIED_FIELDS.setdefault('marketing.campaign', set()).update({'pi_asset_ids'})

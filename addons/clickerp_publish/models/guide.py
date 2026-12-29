from odoo import models

from ..lib import registry
from .request import PI_USER

STUDIO = 'guide_creative_req_'
SHARED = ('guide_creative_req_cancelled',)       # tetap benar untuk semua jenis hasil


class GuideService(models.AbstractModel):
    _inherit = 'clickerp.guide.service'

    def for_record(self, model, res_id, view_id=None):
        """Panduan Studio Kreatif hanya untuk timnya, dan hanya untuk permintaan yang hasilnya materi. Aturannya sendiri tidak diubah."""
        skip = ()
        if model == 'pi.creative.request' and res_id:
            team = self.env.user._is_superuser() or self.env.user.has_group(PI_USER)
            if not team or self.env[model].sudo().browse(res_id).exists().result_kind != registry.ASSET:
                skip = SHARED if team else ('*',)
        return super(GuideService, self.with_context(studio_guides_kept=skip)).for_record(model, res_id, view_id)

    def _rules(self, model, scope):
        rules, kept = super()._rules(model, scope), self.env.context.get('studio_guides_kept')
        return rules.filtered(lambda r: not r.code.startswith(STUDIO) or r.code in kept) if kept else rules

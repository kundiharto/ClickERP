from odoo import fields, models
from odoo.tools import format_date

from odoo.addons.clickerp_smartfill.lib.identifiers import plain_text

from .duplicate_mixin import Match


class AccountAsset(models.Model):
    _name = 'account.asset'
    _inherit = ['clickerp.duplicate.mixin', 'account.asset']

    _duplicate_depends = ('code', 'name', 'original_value', 'acquisition_date', 'original_move_line_ids', 'company_id', 'state')
    _duplicate_hold_fields = ('code',)
    _duplicate_owner = None

    code = fields.Char(copy=False)

    def _duplicate_matches(self):
        if self.state in ('model', 'cancelled'):
            return []
        others = [('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id), ('state', 'not in', ('model', 'cancelled'))]
        matches = []
        for asset in self._duplicate_same_number('code', self.code, others):
            exact = self._duplicate_same_text(self.code, asset.code)
            matches.append(Match(asset, self.env._('kode sama') if exact else self.env._('kode mirip'), exact))
        if self.name and self.original_value and self.acquisition_date:
            bought = self.original_move_line_ids._origin
            matches += [Match(asset, self.env._('nama, nilai, dan tanggal sama'), False) for asset in self.env['account.asset'].sudo().search(
                others + [('original_value', '=', self.original_value), ('acquisition_date', '=', self.acquisition_date)])
                if plain_text(asset.name) == plain_text(self.name) and not (bought & asset.original_move_line_ids)]   # beberapa unit dari satu baris tagihan
        return matches

    def _duplicate_detail(self):
        return ' · '.join(filter(None, (self.code, format_date(self.env, self.acquisition_date))))

    def _duplicate_keys(self):
        code = (self.code or '').strip().lower()
        return [f'{self.company_id.id}|{code}'] if code and self.state not in ('model', 'cancelled') else []

"""Penggabungan kategori produk: produk, subkategori, dan aturannya pindah; kategori lama diarsipkan."""
from collections import defaultdict

from odoo import api, models

MOVE = [
    ('product.template', 'categ_id'), ('product.category', 'parent_id'), ('product.pricelist.item', 'categ_id'), ('stock.putaway.rule', 'category_id'),
    ('loyalty.rule', 'product_category_id'), ('loyalty.reward', 'discount_product_category_id'), ('account.analytic.distribution.model', 'product_categ_id'),
    ('account.analytic.applicability', 'product_categ_id'), ('pi.eligibility.policy', 'category_id'), ('pi.pricing.profile', 'category_id'),
    ('pi.capability.preset', 'category_id'), ('pi.category.proposal', 'parent_id'), ('pi.category.proposal', 'use_category_id'),
]
MOVE_LISTS = [
    ('pi.product.document.type', 'category_ids'), ('pi.spec.attribute', 'category_ids'), ('clickerp.quality.point', 'category_ids'),
    ('pi.pricing.rule', 'cond_product_category_ids'), ('stock.picking.type', 'wave_category_ids'), ('product.template', 'pi_secondary_categ_ids'),
]


class CategoryMerge(models.AbstractModel):
    _name = 'clickerp.category.merge'
    _inherit = 'clickerp.merge.base'
    _description = 'Penggabungan Kategori Produk'
    _kind = 'category'

    def _product_count(self, category):
        return self.env['product.template'].sudo().with_context(active_test=False).search_count([('categ_id', '=', category.id)])

    @api.model
    def _suggest(self, a, b):
        winner = max((a | b).sudo(), key=lambda c: (c.active, self._is_builtin(c), self._product_count(c), -c.id))
        return winner, (a | b).sudo() - winner

    def _accounting_fields(self):
        """Metode biaya, cara penilaian, dan akun. Memindahkan produk antar kategori yang isinya berbeda akan mengubah pembukuan."""
        Category = self.env['product.category']
        return [name for name, field in Category._fields.items() if field.company_dependent or name == 'removal_strategy_id']

    @api.model
    def _blockers(self, winner, loser):
        env = self.env
        if not winner or not loser or winner == loser:
            return [env._('Pilih dua kategori yang berbeda.')]
        if winner.merged_into_id or loser.merged_into_id:
            return [env._('Salah satu kategori ini sudah pernah digabung.')]
        out = []
        if f'/{loser.id}/' in f'/{winner.parent_path}' or f'/{winner.id}/' in f'/{loser.parent_path}':
            out.append(env._('Yang satu berada di dalam yang lain. Pindahkan dulu salah satunya, atau tandai bukan duplikat.'))
        if self._is_builtin(loser):
            out.append(env._('"%s" adalah kategori bawaan sistem. Pertahankan kategori itu.', loser.name))
        if winner.company_id and winner.company_id != loser.company_id:
            out.append(env._('Kategori yang dipertahankan hanya untuk %s, sedangkan yang lain tidak. Samakan perusahaannya dulu.', winner.company_id.name))
        differs = []
        for company in env['res.company'].sudo().search([]):
            left, right = winner.with_company(company), loser.with_company(company)
            differs += [left._fields[f]._description_string(env) for f in self._accounting_fields() if left[f] != right[f]]
        if differs:
            out.append(env._('Pengaturan pembukuannya berbeda: %s. Samakan dulu supaya nilai persediaan tidak berubah.', ', '.join(dict.fromkeys(differs))))
        return out

    def _merge(self, winner, loser):
        moved, kept = defaultdict(list), defaultdict(list)
        for model, fname in MOVE:
            self._move_field(model, fname, [('id', '!=', winner.id)] if model == winner._name else [], loser, winner, moved, kept)
        for model, fname in MOVE_LISTS:
            self._move_list(model, fname, loser, winner, moved, kept)
        if 'route_ids' in winner._fields and (extra := loser.route_ids - winner.route_ids):
            winner.write({'route_ids': [(4, r.id) for r in extra]})
        if 'synonyms' in winner._fields:   # nama lama tetap menemukan kategori yang dipertahankan
            known = {term.casefold() for term in winner._pi_terms() if term}
            extra_terms = [term for term in loser._pi_terms() if term and term.casefold() not in known]
            if extra_terms:
                winner.synonyms = '\n'.join(filter(None, [winner.synonyms, *dict.fromkeys(extra_terms)]))
        loser.write({'active': False, 'merged_into_id': winner.id})
        self.env.flush_all()
        log = self.env['clickerp.merge.log'].create({
            'kind': 'category', 'winner_name': winner.complete_name, 'winner_ref': winner.id, 'loser_name': loser.complete_name, 'loser_ref': loser.id,
            'user_id': self.env.user.id, 'moved': self._summary(moved), 'kept': self._summary(kept)})
        self._post(winner, loser, log)
        return log

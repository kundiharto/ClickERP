"""Usulkan Kategori: siapa pun boleh mengusulkan, Admin Produk yang memutuskan."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.product import PRODUCT_ADMIN
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from ..lib.terms import best_similarity, normalized, plain_text, split_terms

PROTECTED = {'state', 'category_id', 'decided_by', 'decided_at', 'proposed_by'}
SIMILAR = 0.35


class CategoryProposal(models.Model):
    _name = 'pi.category.proposal'
    _description = 'Usulan Kategori'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nama Kategori', required=True, tracking=True)
    name_en = fields.Char('Nama Inggris')
    synonyms = fields.Text('Sinonim', help='Nama lain untuk alat ini, satu per baris.')
    parent_id = fields.Many2one('product.category', 'Letakkan di Bawah', ondelete='set null')
    reason = fields.Text('Alasan', help='Produk apa yang tidak menemukan kategorinya?')
    state = fields.Selection([('candidate', 'Menunggu Admin Produk'), ('approved', 'Dibuat'), ('merged', 'Digabung ke yang Ada'), ('rejected', 'Ditolak')],
                             'Status', default='candidate', required=True, readonly=True, tracking=True, index=True)
    similar_ids = fields.Many2many('product.category', string='Kategori Mirip', compute='_compute_similar_ids')
    use_category_id = fields.Many2one('product.category', 'Pakai Kategori Ini', ondelete='set null',
                                      help='Isi bila kategorinya sebenarnya sudah ada, lalu klik "Gabungkan". Nama usulan menjadi sinonimnya.')
    decision_note = fields.Text('Catatan Keputusan')
    category_id = fields.Many2one('product.category', 'Hasil', readonly=True, ondelete='set null')
    proposed_by = fields.Many2one('res.users', 'Pengusul', default=lambda s: s.env.user, readonly=True, required=True)
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    decided_at = fields.Datetime('Waktu Keputusan', readonly=True)

    def _terms(self):
        return [self.name, self.name_en, *split_terms(self.synonyms)]

    @api.depends('name', 'name_en', 'synonyms')
    def _compute_similar_ids(self):
        categories = self.env['product.category'].sudo().search([('search_key', '!=', False)])
        keys = {c.id: c.search_key.strip('|').split('|') for c in categories}
        for rec in self:
            terms = normalized(rec._terms())
            scored = sorted(((best_similarity(terms, words), cid) for cid, words in keys.items()), reverse=True) if terms else []
            rec.similar_ids = [cid for score, cid in scored[:5] if score >= SIMILAR]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for name in PROTECTED:
                    vals.pop(name, None)
            words = [vals.get('name'), vals.get('name_en'), *split_terms(vals.get('synonyms'))]
            same = self.env['product.category']._pi_same_terms(words)
            if same:
                raise UserError(self.env._('Kategorinya sudah ada: %s. Langsung pilih kategori itu di produk.', ', '.join(same[:3].mapped('complete_name'))))
            term = plain_text(vals.get('name'))
            waiting = self.sudo().search([('state', '=', 'candidate')]).filtered(lambda p, t=term: plain_text(p.name) == t)
            if term and waiting:
                raise UserError(self.env._('"%s" sudah diusulkan dan sedang menunggu Admin Produk.', waiting[0].name))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if PROTECTED & set(vals):
                raise AccessError(self.env._('Keputusan usulan ditetapkan lewat tombolnya.'))
            if any(p.state != 'candidate' for p in self) and set(vals) - {'message_follower_ids', 'message_ids'}:
                raise UserError(self.env._('Usulan yang sudah diputuskan tidak bisa diubah. Buat usulan baru.'))
        return super().write(vals)

    def _decide(self, state, category=None):
        for rec in self:
            if not self.env.user.has_group(PRODUCT_ADMIN):
                raise AccessError(self.env._('Hanya Admin Produk yang memutuskan usulan kategori.'))
            if rec.state != 'candidate':
                raise UserError(self.env._('Usulan ini sudah diputuskan.'))
            internal(rec).write({'state': state, 'category_id': category.id if category else False,
                                 'decided_by': self.env.uid, 'decided_at': self.env.cr.now()})
        return True

    def action_approve(self):
        for rec in self:
            if not self.env.user.has_group(PRODUCT_ADMIN):
                raise AccessError(self.env._('Hanya Admin Produk yang memutuskan usulan kategori.'))
            category = self.env['product.category'].create({
                'name': rec.name, 'name_en': rec.name_en, 'synonyms': rec.synonyms, 'parent_id': rec.parent_id.id,
                'code': rec._new_code()})
            rec._decide('approved', category)
        return True

    def _new_code(self):
        code = base = plain_text(self.name_en or self.name).replace(' ', '_')[:48] or 'kategori'
        number = 1
        while self.env['product.category'].sudo().search_count([('code', '=', code)], limit=1):
            number += 1
            code = f'{base}_{number}'
        return code

    def action_merge(self):
        for rec in self:
            target = rec.use_category_id
            if not target:
                raise UserError(self.env._('Isi "Pakai Kategori Ini" dulu, lalu klik "Gabungkan".'))
            rec._decide('merged', target)
            words = split_terms(target.synonyms)
            words += [w for w in rec._terms() if w and plain_text(w) not in normalized(target._pi_terms())]
            target.write({'synonyms': '\n'.join(dict.fromkeys(words))})
        return True

    def action_reject(self):
        for rec in self:
            if not (rec.decision_note or '').strip():
                raise UserError(self.env._('Isi "Catatan Keputusan" supaya pengusul tahu alasannya, lalu klik "Tolak".'))
            rec._decide('rejected')
        return True

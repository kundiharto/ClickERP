"""Review aset: komentar (opsional bertanda posisi pada gambar) per versi file, dan perbandingan dua versi berdampingan (A/B)."""
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

CREATIVE = 'clickerp_pi_core.group_pi_creative'


class AssetComment(models.Model):
    _name = 'pi.asset.comment'
    _description = 'Komentar Review Aset'
    _order = 'document_id, id'

    document_id = fields.Many2one('clickerp.documents.document', 'Aset', required=True, ondelete='cascade', index=True)
    version_id = fields.Many2one('clickerp.documents.version', 'Versi File', ondelete='set null', index=True)
    version_no = fields.Integer('Versi', compute='_compute_version_no', store=True)
    body = fields.Text('Komentar', required=True)
    pos_x = fields.Float('Posisi X (%)', help='Letak pada gambar, 0–100 dari kiri. Kosong bersama Y = komentar umum.')
    pos_y = fields.Float('Posisi Y (%)')
    pinned = fields.Boolean('Bertanda Posisi', compute='_compute_pinned', store=True)
    author_id = fields.Many2one('res.users', 'Penulis', default=lambda s: s.env.user, readonly=True)
    state = fields.Selection([('open', 'Terbuka'), ('resolved', 'Selesai')], 'Status', default='open', required=True, readonly=True, index=True)
    resolved_by = fields.Many2one('res.users', 'Diselesaikan Oleh', readonly=True)
    company_id = fields.Many2one(related='document_id.company_id', store=True)

    @api.depends('version_id.document_id.version_ids')
    def _compute_version_no(self):
        for rec in self:
            ordered = rec.document_id.sudo().version_ids.sorted('id').ids
            rec.version_no = ordered.index(rec.version_id.id) + 1 if rec.version_id.id in ordered else 0

    @api.depends('pos_x', 'pos_y')
    def _compute_pinned(self):
        for rec in self:
            rec.pinned = bool(rec.pos_x or rec.pos_y)

    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, {'state', 'resolved_by', 'author_id'})
        for vals in vals_list:
            doc = self.env['clickerp.documents.document'].browse(vals.get('document_id'))
            if doc and not vals.get('version_id'):
                vals['version_id'] = doc.sudo().version_ids.sorted('id')[-1:].id or False
            for key in ('pos_x', 'pos_y'):
                if vals.get(key) is not None:
                    vals[key] = min(max(vals[key], 0.0), 100.0)
        recs = super(AssetComment, model).create(vals_list).with_env(self.env)
        for rec in recs:
            rec.document_id.message_post(body=self.env._('Komentar review pada versi %(v)s: %(b)s', v=rec.version_no, b=rec.body[:200]))
        return recs

    def write(self, vals):
        if not is_internal(self.env) and {'state', 'resolved_by', 'author_id', 'document_id', 'version_id'} & set(vals):
            raise AccessError(self.env._('Gunakan tombol "Selesai" untuk menutup komentar.'))
        return super().write(vals)

    def action_resolve(self):
        self.check_access('read')
        for rec in self.sudo().filtered(lambda r: r.state == 'open'):
            internal(rec).write({'state': 'resolved', 'resolved_by': self.env.uid})
        return True


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    pi_comment_ids = fields.One2many('pi.asset.comment', 'document_id', 'Komentar Review')
    pi_open_comment_count = fields.Integer('Komentar Terbuka', compute='_compute_pi_open_comments')

    @api.depends('pi_comment_ids.state')
    def _compute_pi_open_comments(self):
        data = dict(self.env['pi.asset.comment']._read_group([('document_id', 'in', self.ids), ('state', '=', 'open')], ['document_id'], ['__count']))
        for rec in self:
            rec.pi_open_comment_count = data.get(rec, 0)

    def action_pi_compare(self):
        """Buka tinjauan: bandingkan dua versi berdampingan dan beri komentar (boleh bertanda posisi pada gambar)."""
        self.ensure_one()
        versions = self.sudo().version_ids.sorted('id')
        wiz = self.env['pi.asset.review'].create({
            'document_id': self.id, 'version_b_id': versions[-1:].id, 'version_a_id': (versions[-2:-1] or versions[-1:]).id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tinjau & Bandingkan Versi'), 'res_model': 'pi.asset.review', 'res_id': wiz.id,
                'view_mode': 'form', 'target': 'new'}


class AssetReview(models.TransientModel):
    _name = 'pi.asset.review'
    _description = 'Tinjau & Bandingkan Versi Aset'

    document_id = fields.Many2one('clickerp.documents.document', 'Aset', required=True, readonly=True)
    version_a_id = fields.Many2one('clickerp.documents.version', 'Versi A', domain="[('document_id', '=', document_id)]", required=True)
    version_b_id = fields.Many2one('clickerp.documents.version', 'Versi B', domain="[('document_id', '=', document_id)]", required=True)
    pins_a = fields.Text('Pin A', compute='_compute_pins')
    pins_b = fields.Text('Pin B', compute='_compute_pins')
    target = fields.Selection([('a', 'Versi A'), ('b', 'Versi B')], 'Komentari', default='b', required=True)
    pos_x = fields.Float('Posisi X (%)')
    pos_y = fields.Float('Posisi Y (%)')
    body = fields.Text('Komentar Baru')
    comment_ids = fields.One2many(related='document_id.pi_comment_ids', string='Komentar')

    @api.depends('document_id.pi_comment_ids.state', 'document_id.pi_comment_ids.pos_x', 'version_a_id', 'version_b_id')
    def _compute_pins(self):
        for rec in self:
            for side, version in (('a', rec.version_a_id), ('b', rec.version_b_id)):
                pins = [{'x': c.pos_x, 'y': c.pos_y, 'n': i + 1, 'text': c.body[:60], 'open': c.state == 'open'}
                        for i, c in enumerate(rec.document_id.pi_comment_ids.filtered(lambda c: c.version_id == version and c.pinned))]
                rec['pins_' + side] = json.dumps(pins)

    def action_add_comment(self):
        self.ensure_one()
        if not (self.body or '').strip():
            raise UserError(self.env._('Tulis komentarnya dulu. Klik pada gambar untuk menandai letaknya (opsional).'))
        version = self.version_a_id if self.target == 'a' else self.version_b_id
        self.env['pi.asset.comment'].create({'document_id': self.document_id.id, 'version_id': version.id, 'body': self.body,
                                             'pos_x': self.pos_x, 'pos_y': self.pos_y})
        self.write({'body': False, 'pos_x': 0.0, 'pos_y': 0.0})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bandingkan & Komentari'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

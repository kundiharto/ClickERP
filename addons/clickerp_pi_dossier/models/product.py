"""Produk: spesifikasi, relasi, aplikasi/FAQ, skor dossier dan revisi spesifikasi yang menandai penawaran terbuka."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .spec import category_chain

SCORE_FIELDS = {'pi_brand', 'pi_brand_id', 'pi_model', 'pi_part_number', 'pi_manufacturer_id', 'description_sale', 'categ_id'}


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_spec_ids = fields.One2many('pi.product.spec', 'product_tmpl_id', 'Spesifikasi')
    pi_application_ids = fields.One2many('pi.product.application', 'product_tmpl_id', 'Aplikasi')
    pi_faq_ids = fields.One2many('pi.product.faq', 'product_tmpl_id', 'FAQ')
    pi_relation_ids = fields.One2many('pi.product.relation', 'from_tmpl_id', 'Relasi Produk')
    pi_inverse_relation_ids = fields.One2many('pi.product.relation', 'to_tmpl_id', 'Disebut oleh Produk Lain')
    pi_dossier_score = fields.Float('Kelengkapan Dossier (%)', digits=(5, 1), readonly=True, copy=False, index=True,
                                    help='0–100. Cache hasil hitung dari identitas, spesifikasi inti, verifikasi, dokumen, aplikasi/FAQ. Klik "Product 360°" untuk melihat penyebabnya.')
    pi_dossier_checked_at = fields.Datetime('Skor Dossier Dihitung', readonly=True, copy=False)
    pi_spec_count = fields.Integer('Jumlah Spesifikasi', compute='_compute_pi_dossier_counts')
    pi_relation_count = fields.Integer('Jumlah Relasi', compute='_compute_pi_dossier_counts')
    pi_document_count = fields.Integer('Jumlah Dokumen', compute='_compute_pi_dossier_counts')

    def _compute_pi_dossier_counts(self):
        Doc = self.env['clickerp.documents.document']
        for rec in self:
            rec.pi_spec_count = len(rec.pi_spec_ids)
            rec.pi_relation_count = len(rec.pi_relation_ids) + len(rec.pi_inverse_relation_ids)
            rec.pi_document_count = Doc.search_count([('res_model', '=', 'product.template'), ('res_id', '=', rec.id)]) if rec.id else 0

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._pi_dossier_refresh()
        return records

    def write(self, vals):
        if not is_internal(self.env) and {'pi_dossier_score', 'pi_dossier_checked_at'} & set(vals):
            raise AccessError(self.env._('Skor dossier dihitung sistem.'))
        before = {r.id: r.pi_spec_revision for r in self}
        res = super().write(vals)
        if SCORE_FIELDS & set(vals):
            self._pi_dossier_refresh()
        for rec in self:   # revisi dinaikkan oleh pi_core saat identitas berubah (bukan oleh jalur spesifikasi di bawah)
            if 'pi_spec_revision' not in vals and before.get(rec.id) and rec.pi_spec_revision != before[rec.id]:
                rec._pi_after_revision(self.env._('Identitas produk berubah'))
        return res

    # ------------------------------------------------------------------ dossier
    def _pi_dossier_refresh(self):
        """Hitung ulang skor dossier (cache). Aman dipanggil dari mana saja."""
        if self:
            self.env['pi.dossier.service'].refresh(self)

    def _pi_spec_changed(self, reason):
        """Spesifikasi berubah → revisi naik, tercatat di linimasa, penawaran terbuka ditandai lewat peristiwa."""
        for rec in self.sudo():
            internal(rec).write({'pi_spec_revision': rec.pi_spec_revision + 1})
            rec._pi_after_revision(reason)
        self._pi_dossier_refresh()

    def _pi_after_revision(self, reason):
        self.ensure_one()
        rec = self.sudo()
        self.env['pi.decision']._log('spec_change', rec, 'revision_%s' % rec.pi_spec_revision,
                                     self.env._('%(p)s: revisi spesifikasi %(r)s', p=rec.name, r=rec.pi_spec_revision), reason=reason)
        rec.message_post(body=self.env._('Revisi spesifikasi menjadi %(r)s. %(why)s', r=rec.pi_spec_revision, why=reason))
        self.env['clickerp.domain.event']._emit(
            'pi.spec.changed', rec, {'revision': rec.pi_spec_revision, 'reason': reason}, key=f'pi.spec.changed:{rec.id}:{rec.pi_spec_revision}')

    # ------------------------------------------------------------------ tombol
    def _pi_list_action(self, name, model, field='product_tmpl_id', view_mode='list,form'):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': view_mode,
                'domain': [(field, '=', self.id)], 'context': {'default_%s' % field: self.id}}

    def action_pi_open_specs(self):
        return self._pi_list_action(self.env._('Spesifikasi: %s', self.name), 'pi.product.spec')

    def action_pi_prepare_core_specs(self):
        """Buat baris kosong untuk semua Spesifikasi Inti kategori produk ini, tinggal diisi nilainya."""
        self.ensure_one()
        Spec = self.env['pi.product.spec']
        core = self.env['pi.spec.attribute']._applicable(self).filtered('required')
        if not core:
            category = self.categ_id
            raise guide_error(self.env, self.env._('Belum ada atribut bertanda “Spesifikasi Inti” untuk kategori %s. '
                                                   'Tandai atributnya di Produk Intelijen ▸ Konfigurasi ▸ Atribut Spesifikasi.', category.display_name),
                              'clickerp_pi_dossier.action_pi_spec_attribute', self.env._('Buka Atribut Spesifikasi'),
                              {'search_default_for_category': 1, 'spec_category_ids': category_chain(category), 'default_category_ids': category.ids, 'default_required': True},
                              record=self)
        # atribut Ya/Tidak tidak disiapkan: baris kosongnya akan terbaca sebagai jawaban "Tidak"
        missing = core.sudo(False).filtered(lambda a: a.value_type != 'boolean') - self.pi_spec_ids.attribute_id
        Spec.create([{'product_tmpl_id': self.id, 'attribute_id': a.id} for a in missing])
        return self.action_pi_open_specs()

    def action_pi_open_relations(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Relasi: %s', self.name), 'res_model': 'pi.product.relation',
                'view_mode': 'list,form', 'domain': ['|', ('from_tmpl_id', '=', self.id), ('to_tmpl_id', '=', self.id)],
                'context': {'default_from_tmpl_id': self.id}}

    def action_pi_open_applications(self):
        return self._pi_list_action(self.env._('Aplikasi: %s', self.name), 'pi.product.application')

    def action_pi_open_faqs(self):
        return self._pi_list_action(self.env._('FAQ: %s', self.name), 'pi.product.faq')

    def action_pi_open_documents(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Dokumen: %s', self.name), 'res_model': 'clickerp.documents.document',
                'view_mode': 'list,form', 'domain': [('res_model', '=', 'product.template'), ('res_id', '=', self.id)],
                'context': {'default_res_model': 'product.template', 'default_res_id': self.id}}

    def action_pi_open_360(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_pi_product360', 'name': self.env._('Product 360°: %s', self.name),
                'params': {'template_id': self.id}, 'context': {'active_id': self.id}}

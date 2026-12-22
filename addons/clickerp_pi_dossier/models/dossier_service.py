"""Skor kelengkapan dossier (0–100) dan pembacaan dokumen produk. Hanya membaca; hasil skor disimpan sebagai cache di produk."""
import logging

from odoo import api, models

from odoo.addons.clickerp_pi_core.models.util import internal

from .spec import category_chain

_logger = logging.getLogger(__name__)

WEIGHTS = {'identity': 20, 'specs': 35, 'verification': 10, 'documents': 20, 'knowledge': 10, 'description': 5}
LABELS = {'identity': 'Identitas (merek/produsen, model, nomor part)', 'specs': 'Spesifikasi inti terisi',
          'verification': 'Spesifikasi terverifikasi teknis', 'documents': 'Dokumen produk', 'knowledge': 'Aplikasi & FAQ',
          'description': 'Deskripsi penjualan'}
FALLBACK_SPECS = 5   # bila kategori belum punya atribut inti: 5 spesifikasi terisi dianggap cukup


class DossierService(models.AbstractModel):
    _name = 'pi.dossier.service'
    _description = 'Layanan Skor Dossier'

    # ------------------------------------------------------------------ dokumen
    @api.model
    def required_document_types(self, template):
        template = template.sudo()
        chain = set(category_chain(template.categ_id))
        types = self.env['pi.product.document.type'].sudo().search([])
        return types.filtered(lambda t: not t.category_ids or set(t.category_ids.ids) & chain)

    @api.model
    def document_rows(self, template, now=None):
        """Dokumen yang tertaut ke produk beserta statusnya, plus jenis wajib yang belum terpenuhi."""
        template = template.sudo()
        now = now or self.env.cr.now()
        docs = self.env['clickerp.documents.document'].sudo().search([('res_model', '=', 'product.template'), ('res_id', '=', template.id)])
        validities = self.env['pi.validity'].sudo().search([('target_model', '=', 'clickerp.documents.document'),
                                                            ('target_id', 'in', docs.ids), ('kind', '=', 'document'), ('is_current', '=', True)])
        by_doc = {v.target_id: v for v in validities}
        rows = []
        for doc in docs:
            doc_type, validity = doc.pi_document_type_id, by_doc.get(doc.id)
            if validity:
                status, until = validity._status_at(now), validity.valid_until
            else:
                status, until = ('missing' if doc_type.has_validity else 'none'), False
            usable = status in ('valid', 'expiring') or (status == 'none')
            rows.append({'document': doc, 'type': doc_type, 'status': status, 'valid_until': until, 'usable': usable,
                         'validity': validity})
        required = self.required_document_types(template).filtered('required')
        missing = [t for t in required if not any(r['type'] == t and r['usable'] for r in rows)]
        return rows, missing

    # ------------------------------------------------------------------ skor
    @api.model
    def compute(self, templates):
        out = {}
        now = self.env.cr.now()
        for template in templates.sudo():
            parts = []

            def part(code, ratio, missing):
                weight = WEIGHTS[code]
                parts.append({'code': code, 'label': LABELS[code], 'weight': weight, 'earned': round(weight * max(0.0, min(1.0, ratio)), 1),
                              'missing': missing})

            missing = []
            have = [bool(template.pi_manufacturer_id or template.pi_brand), bool(template.pi_model), bool(template.pi_part_number)]
            for ok, label in zip(have, ('merek/produsen', 'model', 'nomor part')):
                if not ok:
                    missing.append(label)
            part('identity', sum(have) / 3.0, ['Lengkapi: %s' % ', '.join(missing)] if missing else [])

            specs = template.pi_spec_ids
            filled = specs.filtered('filled')
            core = self.env['pi.spec.attribute']._applicable(template).filtered('required')
            if core:
                done = core & filled.attribute_id
                todo = core - done
                part('specs', len(done) / len(core), ['Isi spesifikasi inti: %s' % ', '.join(todo.mapped('name'))] if todo else [])
            else:
                part('specs', len(filled) / FALLBACK_SPECS, ['Belum ada spesifikasi terisi (kategori ini belum punya atribut inti)']
                     if len(filled) < FALLBACK_SPECS else [])
            part('verification', (len(filled.filtered('verified')) / len(filled)) if filled else 0.0,
                 ['Minta Verifikator Teknis memverifikasi spesifikasi'] if filled and not all(filled.mapped('verified')) else
                 (['Belum ada spesifikasi untuk diverifikasi'] if not filled else []))

            rows, doc_missing = self.document_rows(template, now)
            required = self.required_document_types(template).filtered('required')
            if required:
                ratio = (len(required) - len(doc_missing)) / len(required)
                part('documents', ratio, ['Dokumen wajib belum ada/berlaku: %s' % ', '.join(t.name for t in doc_missing)] if doc_missing else [])
            else:
                part('documents', 1.0 if rows else 0.0, [] if rows else ['Belum ada dokumen produk (datasheet/manual)'])
            knowledge = [bool(template.pi_application_ids), bool(template.pi_faq_ids)]
            part('knowledge', sum(knowledge) / 2.0, [m for ok, m in zip(knowledge, ('Tambah aplikasi/kasus penggunaan', 'Tambah FAQ')) if not ok])
            part('description', 1.0 if (template.description_sale or '').strip() else 0.0,
                 [] if (template.description_sale or '').strip() else ['Isi deskripsi penjualan'])

            score = round(sum(p['earned'] for p in parts), 1)
            causes = sorted((p for p in parts if p['missing']), key=lambda p: p['earned'] - p['weight'])[:3]
            out[template.id] = {'score': score, 'parts': parts, 'causes': causes}
        return out

    @api.model
    def refresh(self, templates):
        templates = templates.sudo().exists()
        if not templates:
            return
        results = self.compute(templates)
        now = self.env.cr.now()
        for rec in templates:
            score = results[rec.id]['score']
            if rec.pi_dossier_score != score:
                internal(rec).write({'pi_dossier_score': score, 'pi_dossier_checked_at': now})

    @api.model
    def _refresh_all(self, limit=None):
        """Cron harian dan pemasangan awal; per kelompok kecil dan tahan galat."""
        products = self.env['product.template'].sudo().with_context(active_test=False).search([], limit=limit)
        for start in range(0, len(products), 100):
            chunk = products[start:start + 100]
            try:
                with self.env.cr.savepoint():
                    self.refresh(chunk)
            except Exception:  # noqa: BLE001
                _logger.exception('Penyegaran skor dossier gagal untuk satu kelompok produk')

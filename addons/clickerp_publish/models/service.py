"""Registri layanan: layanan apa yang tersedia, siapa yang boleh memintanya, dan konteks apa yang dibawa.

Permintaannya sendiri tetap `pi.creative.request`. Semua yang datang dari peramban hanya dianggap usulan: asal, produk, pemohon, dan pelaksana disusun ulang di sini."""
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.misc import clean_context

from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib import registry
from .request import CLOSED

LOOKUP = {'source': 'lookup', 'confidence': 'high'}
MAX_PRODUCTS = 30       # rincian yang ditulis ke brief; produknya sendiri tetap tertaut semua


class ServiceRegistry(models.AbstractModel):
    _name = 'clickerp.service.registry'
    _description = 'Registri Layanan'

    # ------------------------------------------------------------------ pemeriksaan
    @api.model
    def _source(self, model, res_id):
        """Dokumen asal dengan hak pengguna sendiri. Kosong bila permintaannya tidak berasal dari dokumen."""
        if not model and not res_id:
            return None
        if model not in self.env or not hasattr(self.env[model], '_service_request_domain'):
            raise UserError(self.env._('Layanan belum bisa diminta dari jenis dokumen ini.'))
        record = self.env[model].with_user(self.env.user).with_context(clean_context(self.env.context)).browse(int(res_id or 0)).exists()
        if not record:
            raise UserError(self.env._('Dokumennya belum disimpan atau sudah dihapus.'))
        record.check_access('read')
        return record

    @api.model
    def _company(self, record=None):
        company = record.sudo().company_id if record and 'company_id' in record._fields and record._fields['company_id'].type == 'many2one' else None
        return company or self.env.company

    @api.model
    def _refusal(self, code, record=None):
        """Alasan pengguna ini tidak bisa meminta layanan ini, atau False. Urutannya: aktif, peminta, sumber, hak baca, perusahaan."""
        user, service, company = self.env.user, registry.SERVICES.get(code), self._company(record)
        if not user._is_internal():
            return self.env._('Layanan hanya bisa diminta karyawan.')
        policy = self.env['clickerp.publish.policy']._for(company)
        line = policy.service_ids.filtered(lambda l: l.code == code)
        if not service or not line.enabled:
            return self.env._('Layanan ini sedang tidak dibuka.')
        allowed = line.group_ids or policy.group_ids
        if allowed and not allowed & user.sudo().all_group_ids or service.groups and not any(user.has_group(group) for group in service.groups):
            return self.env._('Anda belum termasuk yang boleh meminta %s. Minta Manajer Kreatif atau Manajer Konten membukanya di ClickPublish ▸ Pengaturan.', service.label)
        if record is None and not service.standalone or record is not None and not service.supports(record._name):
            return self.env._('%s tidak bisa diminta dari sini.', service.label)
        if record is not None and not record.with_user(user).has_access('read'):
            return self.env._('Anda tidak punya hak membuka dokumen asalnya.')
        if company not in user.company_ids:
            return self.env._('Dokumen ini milik perusahaan lain.')
        return False

    @api.model
    def _available(self, record=None):
        """Baris layanan yang bisa diminta pengguna ini dari dokumen ini."""
        lines = self.env['clickerp.publish.policy']._for(self._company(record)).service_ids
        return lines.filtered(lambda l: not self._refusal(l.code, record))

    @api.model
    def _open_same(self, code, record=None, products=None):
        """Permintaan serupa yang masih berjalan, juga yang diminta orang lain, supaya tidak dikerjakan dua kali."""
        service = registry.SERVICES[code]
        kind = Domain('service_code', '=', code)
        if service.result == registry.ASSET:
            kind |= Domain('service_code', '=', False) & Domain('type', '=', service.type)
        places = [Domain(record._service_request_domain())] if record is not None else []
        if products:        # diminta dari dokumen lain, tetapi untuk produk yang sama
            places.append(Domain('product_ids', 'in', products.ids))
        if not places:
            return self.env['pi.creative.request'].sudo()
        return self.env['pi.creative.request'].sudo().search([('state', 'not in', CLOSED), ('company_id', '=', self._company(record).id), *(kind & Domain.OR(places))], order='id desc', limit=5)

    # ------------------------------------------------------------------ konteks
    @api.model
    def _products(self, record=None, chosen=None):
        """Produk dari dokumennya. Pilihan pemohon hanya dipakai bila dokumennya tidak menyebut produk."""
        products = record._service_products() if record is not None else None
        products = products or (chosen.with_user(self.env.user) if chosen else self.env['product.template'])
        products.check_access('read')
        return products

    @api.model
    def _datasheets(self, product):
        """Datasheet yang tertaut dan masih berlaku, dari catatan dossier yang sama dengan Product 360."""
        rows, _missing = self.env['pi.dossier.service'].document_rows(product)
        docs = self.env['clickerp.documents.document'].sudo()
        return docs.union([row['document'] for row in rows if row['usable'] and row['type'].group == 'datasheet'])

    @api.model
    def _facts(self, products):
        """Fakta yang aman dibawa: identitas, kategori, spesifikasi terverifikasi, datasheet, dan foto. Tidak pernah harga beli, margin, atau pemasok."""
        out = []
        for product in products.sudo()[:MAX_PRODUCTS]:
            photos = self.env['clickerp.documents.document'].sudo().search_count([('pi_product_ids', 'in', product.id), ('pi_asset_type_id.code', '=', 'photo'), ('pi_creative_state', '=', 'approved')])
            brand = ' '.join(filter(None, [product.pi_brand or product.pi_manufacturer_id.name, product.pi_model]))
            out.append({'name': product.name, 'sku': product.default_code or '', 'category': product.categ_id.complete_name or '', 'brand': brand,
                        'specs': ['%s: %s' % (spec.attribute_id.name, spec.display_value) for spec in product.pi_spec_ids if spec.filled and spec.verified],
                        'datasheets': self._datasheets(product), 'photos': photos, 'main_photo': bool(product.image_128)})
        return out

    @api.model
    def _fact_lines(self, facts):
        lines = []
        for fact in facts:
            photos = self.env._('foto utama ada') if fact['main_photo'] else self.env._('belum ada foto utama')
            if fact['photos']:
                photos += self.env._(', %s foto disetujui', fact['photos'])
            parts = [fact['sku'], fact['category'], fact['brand'], self.env._('%s spesifikasi terverifikasi', len(fact['specs'])),
                     self.env._('datasheet ada') if fact['datasheets'] else self.env._('belum ada datasheet'), photos]
            lines.append('- %s: %s' % (fact['name'], ' · '.join(filter(None, parts))))
        return lines

    @api.model
    def _title(self, service, record, products, context, need):
        if context.get('title'):
            about = context['title']
        elif products:
            about = ', '.join(products[:2].mapped('name')) + (self.env._(' dan %s lainnya', len(products) - 2) if len(products) > 2 else '')
        else:
            about = record.display_name if record is not None else ' '.join(need.split())[:60]
        return f'{service.label}: {about}'

    @api.model
    def _due(self, line, wanted, context):
        """Tanggal pemohon, lalu tenggat dokumennya bila masih di depan, lalu tenggat bawaan layanannya."""
        today = fields.Date.context_today(self)
        due = fields.Date.to_date(wanted) or fields.Date.to_date(context.get('due_date'))
        return due if due and due >= today else today + timedelta(days=line.days)

    # ------------------------------------------------------------------ membuat
    @api.model
    def _request(self, code, record=None, need='', due=False, products=None, force=False):
        """Buat permintaan. Semua pemeriksaan memakai hak pengguna; baru sesudahnya rekamannya ditulis sistem atas nama pengguna itu."""
        reason = self._refusal(code, record)
        if reason:
            raise AccessError(reason)
        if record is not None:
            record = self._source(record._name, record.id)
        service, company, need = registry.SERVICES[code], self._company(record), (need or '').strip()
        line = self.env['clickerp.publish.policy']._for(company).service_ids.filtered(lambda l: l.code == code)
        products = self._products(record, products)
        if service.needs_product and not products:
            raise UserError(self.env._('Pilih produknya dulu. %s selalu untuk produk tertentu.', service.label))
        if any(product.company_id and product.company_id != company for product in products.sudo()):
            raise UserError(self.env._('Ada produk milik perusahaan lain. Pilih produk %s saja.', company.name))
        if not need:
            raise UserError(self.env._('Tulis kebutuhannya, supaya hasilnya sesuai.'))
        same = self._open_same(code, record, products)
        if same and not force:
            raise UserError(self.env._('%(s)s ini sudah diminta dan masih berjalan: %(n)s. Klik “Tetap Kirim” bila memang perlu yang baru.', s=service.label, n=', '.join(same.mapped('name'))))
        context = record._service_context() if record is not None else {}
        worker = line._worker()
        priority = context.get('priority')
        Request = internal(self.env['pi.creative.request'].sudo().with_context(clean_context(self.env.context))).with_company(company)
        request = Request.create({
            **(record._service_request_vals() if record is not None else {}),
            'title': self._title(service, record, products, context, need), 'type': service.type, 'service_code': code, 'request_note': need,
            'origin_model': record._name if record is not None else False, 'origin_id': record.id if record is not None else 0,
            'product_ids': [(6, 0, products.ids)], 'requester_id': self.env.uid, 'company_id': company.id, 'assignee_id': worker.id,
            'due_date': self._due(line, due, context), 'priority': priority if priority in dict(Request._fields['priority'].selection) else '0',
            'state': 'new' if service.result == registry.ASSET else 'brief_ready'})
        self._fill_brief(request, record, context, need, products)
        request._share_sources()
        if service.result == registry.CONTENT:
            request._start_content()
        if not worker:
            self._tell_managers(request, service)
        return request.with_env(self.env)

    @api.model
    def _fill_brief(self, request, record, context, need, products):
        """Brief terisi dari dokumennya, sehingga pelaksana tinggal melengkapi. Tiap isian mencatat asalnya."""
        brief, notes = request.brief_id, []
        brief.autofill_ids.filtered(lambda a: a.field_label == 'Pesan Utama').unlink()      # kebutuhan pemohon lebih tepat daripada deskripsi produknya
        vals = {'key_message': need}
        if context.get('audience'):
            vals['audience'] = ' · '.join(filter(None, [context['audience'], brief.audience]))
            notes.append(('Audiens', vals['audience']))
        facts = self._facts(products)
        lines = [*context.get('references', ()), *([self.env._('Data produk saat diminta:'), *self._fact_lines(facts)] if facts else [])]
        if lines:
            vals['references'] = '\n'.join(lines)
            notes.append(('Referensi', self.env._('%s baris', len(lines))))
        documents = (record._service_documents() if record is not None else self.env['clickerp.documents.document']).sudo()
        documents = documents.union([fact['datasheets'] for fact in facts])
        if documents:
            vals['source_asset_ids'] = [(4, document.id) for document in documents]
            notes.append(('Aset Sumber', self.env._('%s berkas', len(documents))))
        brief.write(vals)
        for label, value in notes:
            brief._log_autofill(label, value, LOOKUP)

    @api.model
    def _tell_managers(self, request, service):
        """Belum ada pelaksananya: yang berhak menunjuk orang dikabari, supaya permintaannya tidak menggantung."""
        managers = self.env.ref(registry.MANAGERS[service.result]).sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and not u._is_superuser() and request.company_id in u.company_ids and u != self.env.user)
        if managers:
            request.message_notify(partner_ids=managers.partner_id.ids, subject=self.env._('Permintaan baru: %s', request.title),
                                   body=Markup('<p>%s</p>') % self.env._('%(u)s meminta %(s)s. Tunjuk pelaksananya.', u=self.env.user.name, s=service.label))

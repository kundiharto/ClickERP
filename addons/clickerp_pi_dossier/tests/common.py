from datetime import timedelta

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


class DossierCommon(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.categ_air = cls.env.ref('clickerp_pi_dossier.categ_pilot_airflow')
        cls.attr_speed = cls.env.ref('clickerp_pi_dossier.attr_air_speed')      # rentang, inti, batas wajar 0–100
        cls.attr_probe = cls.env.ref('clickerp_pi_dossier.attr_probe_type')      # pilihan, inti
        cls.attr_ip = cls.env.ref('clickerp_pi_dossier.attr_ip_rating')          # pilihan, umum

    def make_air_product(self, name='Anemometer Dossier', **vals):
        return self.make_product(name, categ_id=self.categ_air.id, **vals)

    def spec(self, product, attribute, user=None, **vals):
        return self.env['pi.product.spec'].with_user(user or self.buyer).create(
            {'product_tmpl_id': product.id, 'attribute_id': attribute.id, **vals})

    def process_events(self):
        self.env['clickerp.domain.event']._cron_process()

    def ready(self, name='Produk Siap'):
        product = self.make_product(name)
        self.verify(product)
        version = self.make_version(product, approve=True)
        return product, version

    def make_doc(self, product, doc_type, name='Dokumen Uji'):
        folder = self.env['clickerp.documents.folder'].search([('name', '=', 'Uji Dossier')], limit=1) \
            or self.env['clickerp.documents.folder'].create({'name': 'Uji Dossier'})
        return self.env['clickerp.documents.document'].create({
            'name': name, 'folder_id': folder.id, 'pi_document_type_id': doc_type.id,
            'res_model': 'product.template', 'res_id': product.id})

    def set_doc_validity(self, doc, days):
        return self.env['pi.validity'].create({'kind': 'document', 'target_model': 'clickerp.documents.document', 'target_id': doc.id,
                                               'end_date': (self.now + timedelta(days=days)).date()})

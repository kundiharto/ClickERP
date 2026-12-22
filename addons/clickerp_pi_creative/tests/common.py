import base64

from odoo.addons.clickerp_pi_dossier.tests.common import DossierCommon


class CreativeCommon(DossierCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users']

        def user(login, *groups):
            return Users.create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                 'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.designer = user('pc_designer', 'clickerp_pi_core.group_pi_creative')
        cls.manager = user('pc_manager', 'clickerp_pi_creative.group_pi_creative_manager')
        cls.manager2 = user('pc_manager2', 'clickerp_pi_creative.group_pi_creative_manager')
        cls.folder = cls.env.ref('clickerp_pi_creative.folder_pi_creative')
        cls.type_brochure = cls.env.ref('clickerp_pi_creative.asset_type_brochure')
        cls.type_photo = cls.env.ref('clickerp_pi_creative.asset_type_photo')

    # --- pembantu
    def make_request(self, products, type='brochure_catalog', user=None, message='Brosur teknis alat ukur', **vals):
        request = self.env['pi.creative.request'].with_user(user or self.designer).create({
            'title': 'Brosur Uji', 'type': type, 'product_ids': [(6, 0, products.ids)], 'assignee_id': self.designer.id, **vals})
        brief = request.brief_id
        brief.with_user(user or self.designer).write({'audience': 'Teknisi pemeliharaan', 'key_message': message})
        brief.with_user(user or self.designer).action_mark_ready()
        return request

    def make_asset(self, products, user=None, request=None, asset_type=None, **vals):
        return self.env['clickerp.documents.document'].with_user(user or self.designer).create({
            'name': 'Brosur Uji.pdf', 'folder_id': self.folder.id, 'datas': base64.b64encode(b'%PDF-uji-1').decode(),
            'pi_asset_type_id': (asset_type or self.type_brochure).id, 'pi_product_ids': [(6, 0, products.ids)],
            'pi_request_id': request.id if request else False, **vals})

    def approve_request_flow(self, request):
        """Mulai → unggah aset → kirim review → Manajer Kreatif menyetujui. Mengembalikan aset."""
        request.with_user(self.designer).action_start()
        asset = self.make_asset(request.product_ids, request=request)
        request.with_user(self.designer).action_submit_review()
        request.approval_request_id.with_user(self.manager).action_approve()
        return asset

    def candidate(self, name='Kandidat Kreatif'):
        return self.env['product.template'].create({'name': name, 'type': 'consu', 'pi_state': 'candidate', 'pi_brand': 'XQ', 'pi_model': 'K1'})

    def priced(self, product, price=1000.0, **kw):
        """Produk layak ditawarkan: verifikasi teknis lulus (sekali) + versi penawaran disetujui dan aktif."""
        if not self.env['pi.verification'].search_count([('product_tmpl_id', '=', product.id), ('result', '=', 'passed')]):
            self.verify(product)
        return self.make_version(product, price=price, approve=True, **kw)

from odoo.tests import new_test_user

from odoo.addons.clickerp_pi_content.tests.common import ContentCommon

PIXEL = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='


class PublishCommon(ContentCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.gudang = new_test_user(cls.env, 'pb_gudang', 'base.group_user,stock.group_stock_user', name='Gudang Uji', company_id=cls.company.id)
        cls.pembelian = new_test_user(cls.env, 'pb_pembelian', 'base.group_user,purchase.group_purchase_user', name='Pembelian Uji', company_id=cls.company.id)
        cls.policy = cls.env['clickerp.publish.policy']._for(cls.company)
        cls.policy.service_ids.write({'user_id': False, 'group_ids': [(5, 0, 0)], 'enabled': True})
        cls.policy.write({'group_ids': [(5, 0, 0)], 'track_readiness': True, 'need_photo': True, 'need_spec': True, 'need_description': True, 'need_datasheet': False})
        cls.policy.rule_ids.unlink()

    def line(self, code):
        return self.policy.service_ids.filtered(lambda l: l.code == code)

    def ask(self, code, user=None, products=None, need='Dipakai di pameran', **extra):
        """Lewat layar yang sama dengan pengguna, bukan lewat pintu belakang."""
        user = user or self.gudang
        wizard = self.env['clickerp.service.request'].with_user(user)._open_for(None, code)
        wizard.write({'need': need, 'product_ids': [(6, 0, products.ids if products else [])], **extra})
        before = self.env['pi.creative.request'].search([])
        wizard.action_send()
        return self.env['pi.creative.request'].search([]) - before

    def photo(self, product):
        product.image_1920 = PIXEL

    def spec_full(self, product, verify=True):
        rows = self.spec(product, self.attr_speed, value_min=0.4, value_max=30) | self.spec(product, self.attr_probe, value_enum=self.attr_probe._options()[0])
        core = self.env['pi.spec.attribute']._applicable(product).filtered('required') - rows.attribute_id
        for attribute in core:
            value = {'number': {'value_number': 1}, 'range': {'value_min': 1, 'value_max': 2}, 'text': {'value_text': 'x'}, 'boolean': {'value_bool': True}}.get(attribute.value_type) or {'value_enum': attribute._options()[0]}
            rows |= self.spec(product, attribute, **value)
        if verify:
            rows.with_user(self.tech).action_verify()
        return rows

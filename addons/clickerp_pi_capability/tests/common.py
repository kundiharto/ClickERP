from odoo.addons.clickerp_pi_measure.tests.common import MeasureCommon


class CapabilityCommon(MeasureCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['pi.product.capability'].search([]).unlink()   # hasil pencarian tidak boleh bergantung pada isi database

    def cap(self, product, parameter, low=None, high=None, unit=None, user=None, **vals):
        param = self.parameter(parameter)
        values = {'product_tmpl_id': product.id, 'parameter_id': param.id, 'unit_id': (self.unit(unit) if unit else param.default_unit_id).id, **vals}
        if low is not None:
            values['range_min'] = low
        if high is not None:
            values['range_max'] = high
        return self.env['pi.product.capability'].with_user(user or self.buyer).create(values)

    def search_range(self, parameter, low=None, high=None, unit=None, **kw):
        return self.env['pi.capability.service'].with_user(self.sales).search_range(
            self.parameter(parameter).id, low, high, self.unit(unit).id if unit else None, **kw)

    def found(self, answer):
        return self.env['product.product'].browse([r['product_id'] for r in answer['results']])

    def make_variants(self, name, values, **vals):
        """Seri dengan satu atribut 'Rentang'. Mengembalikan (template, {nilai: varian})."""
        attribute = self.env['product.attribute'].create({'name': 'Rentang', 'value_ids': [(0, 0, {'name': v}) for v in values]})
        template = self.make_product(name, attribute_line_ids=[(0, 0, {'attribute_id': attribute.id, 'value_ids': [(6, 0, attribute.value_ids.ids)]})], **vals)
        return template, {v.product_template_attribute_value_ids.name: v for v in template.product_variant_ids}

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


class MeasureCommon(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['pi.catalog.seed']._run()

    @classmethod
    def unit(cls, code):
        return cls.env['pi.measurement.unit'].search([('code', '=', code)])

    @classmethod
    def scale(cls, code):
        return cls.env['pi.measurement.scale'].search([('code', '=', code)])

    @classmethod
    def parameter(cls, code):
        return cls.env['pi.measurement.parameter'].search([('code', '=', code)])

    @classmethod
    def category(cls, code):
        return cls.env['product.category'].search([('code', '=', code)])

    def convert(self, value, source, target, **kw):
        return self.unit(source)._convert(value, self.unit(target), **kw)

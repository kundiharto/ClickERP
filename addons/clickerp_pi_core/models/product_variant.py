"""Layar varian mewarisi tampilan produk induknya, termasuk tombol siklus produk dan kotak tempelnya. Semuanya bekerja pada produk induknya."""
from odoo import models

BORROWED = 'action_pi_'


def _borrow(name):
    def call(self, *args, **kwargs):
        return getattr(self.product_tmpl_id, name)(*args, **kwargs)
    call.__name__ = name
    return call


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _register_hook(self):
        """Tombolnya datang dari banyak modul, jadi diambil setelah semuanya dimuat supaya tombol baru tidak terlewat."""
        super()._register_hook()
        template, variant = type(self.env['product.template']), type(self)
        for name in dir(template):
            if (name.startswith(BORROWED) or name == 'smartfill_apply') and not hasattr(variant, name):
                setattr(variant, name, _borrow(name))

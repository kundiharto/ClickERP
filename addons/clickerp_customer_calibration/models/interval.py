"""Jarak kalibrasi ulang: diatur per kategori, turun ke kategori di bawahnya, dan boleh berbeda untuk satu produk."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

RULES = {'recal_months', 'recal_skip'}
MAX_MONTHS = 120


def check_months(records, name):
    if any(not 0 <= rec[name] <= MAX_MONTHS for rec in records):
        raise ValidationError(records.env._('Jarak kalibrasi ulang harus antara 0 dan %s bulan.', MAX_MONTHS))


class ProductCategory(models.Model):
    _inherit = 'product.category'

    recal_months = fields.Integer('Kalibrasi Ulang Setiap (bulan)', tracking=True, help='0 berarti mengikuti kategori induknya.')
    recal_skip = fields.Boolean('Tidak Dikalibrasi', tracking=True, help='Mis. aksesori dan larutan. Barangnya tidak masuk daftar Alat Pelanggan.')
    recal_effective = fields.Integer('Berlaku (bulan)', compute='_compute_recal_effective', store=True, recursive=True)

    @api.depends('recal_months', 'recal_skip', 'parent_id.recal_effective')
    def _compute_recal_effective(self):
        for rec in self:
            rec.recal_effective = 0 if rec.recal_skip else rec.recal_months or rec.parent_id.recal_effective

    @api.constrains('recal_months')
    def _check_recal_months(self):
        check_months(self, 'recal_months')

    def write(self, vals):
        # Manajer Penjualan hanya mengatur jarak kalibrasinya; nama, induk, dan akun tetap milik pengelola produk.
        if not self.env.su and set(vals) - RULES - {'serial_rule'} and not self.env.user.has_group('product.group_product_manager'):    # serial_rule dijaga modulnya sendiri
            raise AccessError(self.env._('Anda hanya dapat mengubah jarak kalibrasi ulang pada kategori produk.'))
        return super().write(vals)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    recal_months = fields.Integer('Kalibrasi Ulang Setiap (bulan)', help='0 berarti mengikuti kategori produknya.')
    recal_skip = fields.Boolean('Tidak Dikalibrasi', help='Barang ini tidak masuk daftar Alat Pelanggan.')
    recal_effective = fields.Integer('Jarak Kalibrasi yang Berlaku (bulan)', compute='_compute_recal_effective', store=True, compute_sudo=True)

    @api.depends('recal_months', 'recal_skip', 'type', 'categ_id.recal_effective')
    def _compute_recal_effective(self):
        for rec in self:
            rec.recal_effective = 0 if rec.recal_skip or rec.type == 'service' else rec.recal_months or rec.categ_id.recal_effective

    @api.constrains('recal_months')
    def _check_recal_months(self):
        check_months(self, 'recal_months')

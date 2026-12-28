from odoo import SUPERUSER_ID, api

SUBJECTS = {'Karyawan', 'Pelanggan'}


def migrate(cr, version):
    """Peran Karyawan dan Pelanggan yang namanya masih itu ditandai untuk pihak dokumennya. Peran yang sudah diganti namanya dibiarkan."""
    if version:
        roles = api.Environment(cr, SUPERUSER_ID, {})['clickerp.sign.role'].search([])
        roles.filtered(lambda r: r.with_context(lang='id_ID').name in SUBJECTS).is_subject = True

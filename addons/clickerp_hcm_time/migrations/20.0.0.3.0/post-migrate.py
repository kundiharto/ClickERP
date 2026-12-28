from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Jenis yang bukan cuti berhenti ditawarkan kepada karyawan, sekali saja. Sesudah ini pilihannya milik Manajer SDM."""
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'id_ID'})
    env['hr.work.entry.type'].with_context(active_test=False).search([])._hcm_hide_non_leave()

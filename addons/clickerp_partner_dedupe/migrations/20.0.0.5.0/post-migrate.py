from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Kontak yang kolom emailnya berisi beberapa alamat dulu tidak punya email ternormalisasi."""
    cr.execute(r"SELECT id FROM res_partner WHERE email ~ '[,;\n]'")
    partners = api.Environment(cr, SUPERUSER_ID, {})['res.partner'].browse([row[0] for row in cr.fetchall()])
    if partners:
        for name in ('email_normalized', 'email_domain', 'email_is_public_domain'):
            partners.env.add_to_compute(partners._fields[name], partners)
        partners.flush_recordset()

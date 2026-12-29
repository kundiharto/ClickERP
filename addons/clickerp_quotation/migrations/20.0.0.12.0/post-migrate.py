from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Pengajuan lama: yang disetujui sama dengan yang diminta, untuk jumlah yang diminta ke atas."""
    cr.execute("""UPDATE clickerp_quotation_discount_line l SET ok_price = l.new_price, ok_discount = l.new_discount, ok_min_qty = l.qty,
                         applied = d.state IN ('approved', 'direct')
                    FROM clickerp_quotation_discount d WHERE d.id = l.discount_id AND l.ok_min_qty IS NULL""")
    api.Environment(cr, SUPERUSER_ID, {})['stock.warehouse']._sale_ready_setup()

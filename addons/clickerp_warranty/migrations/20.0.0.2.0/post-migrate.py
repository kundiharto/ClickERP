from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Hanya tiket yang punya perbaikan atau unit pengganti yang bisa berisi klaim."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False, 'tracking_disable': True})
    # Keputusan manajer sebelum daftar alasannya ada dikenali dari dasar garansi yang tertulis saat itu
    cr.execute("UPDATE repair_order SET warranty_decided = TRUE WHERE ticket_id IS NOT NULL AND NOT COALESCE(warranty_pending, FALSE) AND (warranty_basis LIKE 'Diubah %' OR warranty_basis LIKE 'Diputuskan %')")
    env.invalidate_all()
    cr.execute("""SELECT ticket_id FROM repair_order WHERE ticket_id IS NOT NULL
                   UNION SELECT ticket_id FROM clickerp_quality_alert WHERE ticket_id IS NOT NULL AND replacement_id IS NOT NULL""")
    tickets = env['clickerp.helpdesk.ticket'].browse([row[0] for row in cr.fetchall()])
    for start in range(0, len(tickets), 500):
        tickets[start:start + 500]._compute_claim_result()
    env.flush_all()

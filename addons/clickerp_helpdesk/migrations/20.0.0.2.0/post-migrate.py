from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Tahap Dibatalkan dikenali sebagai pembatalan, lalu jam penyelesaian yang dulu tercatat nol dilengkapi dari waktu tutup tiketnya."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    stage = env.ref('clickerp_helpdesk.stage_cancel', raise_if_not_found=False)
    if stage:
        stage.is_cancel = True
    env['clickerp.helpdesk.ticket.sla']._fill_history()

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Inquiry dari formulir situs dulu tanpa kanal karena dicocokkan lewat nama. Yang kosong diisi; pilihan orang tidak disentuh."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    for lead, inquiries in env['pi.inquiry'].search([('channel_id', '=', False), ('lead_id', '!=', False), ('origin', '=', 'customer')]).grouped('lead_id').items():
        channel = lead._pi_inquiry_channel()
        if channel.code == 'web_form':
            cr.execute('UPDATE pi_inquiry SET channel_id = %s WHERE id IN %s', [channel.id, tuple(inquiries.ids)])

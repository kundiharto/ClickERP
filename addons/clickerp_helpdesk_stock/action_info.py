"""Penjelasan tombol barang yang pernah dikirim di tiket."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.helpdesk.delivered.line', 'action_choose', 'medium', 'Mengisi tiket dengan barang dan nomor seri dari pengiriman ini.',
         undo='Pilih lagi baris lain lewat “Pilih dari Pengiriman”.')

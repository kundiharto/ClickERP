"""Penjelasan tombol koreksi atribusi."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.ownership.correction', 'action_confirm', 'medium', 'Mengganti pencatat pertama atau sumber lead yang salah, disertai alasan.',
         effects=['Nilai lama, nilai baru, dan alasannya dicatat di riwayat.'], undo='Lakukan koreksi lagi dengan nilai yang benar.')

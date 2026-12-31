"""Penjelasan tombol rekap pajak."""
from odoo.addons.clickerp_guide.action_info import describe

describe('hr.payroll.tax.recap', 'action_compute', 'low', 'Menyusun ulang rekap dari slip gaji tahun itu yang sudah divalidasi atau dibayar.',
         effects=['Tanda “Disetahunkan” yang sudah Anda centang dipertahankan.'])

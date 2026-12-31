"""Penjelasan tombol anggaran."""
from odoo.addons.clickerp_guide.action_info import describe

BUDGET = 'clickerp.budget'

describe(BUDGET, 'action_budget_confirm', 'medium', 'Membuka anggaran ini supaya mulai dipakai memantau realisasi.',
         undo='Klik “Setel Ulang ke Draf”.')
describe(BUDGET, 'action_budget_draft', 'medium', 'Mengembalikan anggaran ke draf.', undo='Klik “Buka” lagi.')
describe(BUDGET, 'action_budget_cancel', 'medium', 'Membatalkan anggaran ini.', undo='Klik “Setel Ulang ke Draf”.')
describe(BUDGET, 'action_budget_revise', 'medium', 'Menyimpan anggaran ini sebagai versi lama dan membuat salinan draf untuk diubah.',
         undo='Tidak ada tombol untuk mengaktifkan versi lamanya lagi.')
describe('clickerp.budget.generate', 'action_generate', 'medium', 'Membuat anggaran per periode dari anggaran dasar, dibagi menurut jumlah harinya.',
         undo='Hapus atau batalkan anggaran hasilnya yang tidak dipakai.')

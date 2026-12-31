"""Penjelasan tombol komisi."""
from odoo.tools import format_amount

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('hcm.commission.period', 'action_submit', 'medium', 'Menghitung ulang komisi bulan ini, lalu mengirimnya untuk diperiksa.',
         effects=['Yang berhak menyetujui mendapat tugas memeriksa.'],
         undo='Klik “Tarik untuk Diperbaiki” sebelum dikunci.')
describe('hcm.commission.period', 'action_withdraw', 'medium', 'Menarik periode komisi ke draf supaya bisa diperbaiki.',
         undo='Klik “Kirim untuk Diperiksa” lagi.')
describe('hcm.commission.period', 'action_lock', 'high', 'Menyetujui komisi dan menguncinya untuk dibayarkan lewat slip gaji.',
         effects=['Komisi yang bisa dibayar menjadi penyesuaian slip gaji tiap karyawan.', 'Angkanya tidak bisa diubah lagi.'],
         undo='Tidak bisa dibuka lagi. Selisihnya dicatat sebagai penyesuaian di periode berikutnya.', confirm='Ya, Setujui dan Kunci Komisi')
describe('hcm.commission.gap', 'action_exempt', 'medium', 'Menandai penjual ini tidak berkomisi, untuk bulan ini dan seterusnya.',
         effects=['Barisnya hilang dari periode yang masih draf.'],
         undo='Cabut tandanya di Kebijakan SDM, tab Komisi.')
describe('hcm.commission.entry', 'action_confirm_cost', 'medium', 'Memastikan dasar komisi menurut Keuangan, lalu menghitung ulang komisinya.',
         undo='Tidak ada tombol untuk membatalkannya. Selisihnya bisa dicatat sebagai penyesuaian.')


@facts('hcm.commission.period', 'action_lock')
def _(periods):
    env = periods.env
    return [env._('%(period)s: %(people)s orang, total %(total)s.', period=p.display_name, people=len(p.statement_ids),
                  total=format_amount(env, sum(p.statement_ids.mapped('payable')), p.company_id.currency_id)) for p in periods[:3]]


describe('hcm.commission.period', 'action_compute', 'medium', 'Menghitung ulang komisi periode ini dari data terbaru.',
         effects=['Yang sudah dipastikan Keuangan tidak ditanyakan lagi selama fakturnya sama.'], undo='Betulkan datanya, lalu hitung ulang lagi.')

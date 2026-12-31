"""Penjelasan tombol persetujuan dan kendali keuangan."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('account.payment', 'action_request_approval', 'medium', 'Mengirim pembayaran ini ke penyetuju sebelum uangnya boleh keluar.',
         effects=['Pembayaran yang disetujui lewat batch diajukan bersama batch-nya.'],
         undo='Batalkan permintaannya lewat “Batalkan” di halaman persetujuan.')
describe('account.batch.payment', 'validate_batch', 'high', 'Mengesahkan batch dan menandainya terkirim ke bank.',
         effects=['Pembayaran draf yang disetujui bersama batch ini diposting.', 'Bila batch memakai berkas bank, berkasnya dibuat.'],
         undo='Klik “Kembali ke Draf” selama bank belum memprosesnya; batch keluar hanya oleh Administrator Akuntansi.',
         check='Daftar penerima, rekening, dan nominalnya.', confirm='Ya, Validasi Batch')


@facts('account.batch.payment', 'validate_batch')
def _(batches):
    env = batches.env
    return [env._('%(name)s: %(count)s pembayaran, total %(total)s.', name=batch.name, count=len(batch.payment_ids),
                  total=formatLang(env, abs(batch.amount), currency_obj=batch.currency_id)) for batch in batches[:3]]


describe('clickerp.finance.control', 'action_suggested', 'high', 'Menyalakan persetujuan uang keluar dan penguncian riwayat jurnal dengan batas saran.',
         effects=['Pembayaran satuan dan jurnal manual mulai Rp10 juta, nota kredit mulai Rp5 juta, dan semua batch keluar perlu disetujui.',
                  'Jurnal yang pernah diposting tidak bisa dihapus.', 'Batas yang sudah Anda isi sendiri tidak ditimpa.'],
         undo='Matikan atau ubah batasnya di halaman ini.', confirm='Ya, Nyalakan Kendali')

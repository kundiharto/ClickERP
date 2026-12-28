from odoo import api, models
from odoo.exceptions import AccessError


class ClickerpForecast(models.AbstractModel):
    _inherit = 'clickerp.forecast'

    @api.model
    def cashflow(self, weeks=8):
        """Angka yang sama dengan layar Prakiraan Arus Kas, untuk Insights dan Tanya AI. Tanpa rincian dokumen."""
        if not self._sees_cash():
            raise AccessError(self.env._('Prakiraan arus kas hanya untuk bagian Keuangan dan pimpinan.'))
        weeks = max(1, min(int(weeks), 26))
        picture = self.env['clickerp.cash.plan']._picture(self.env.company, weeks)
        incoming = [i for i in picture['items'] if i['kind'] == 'receivable' and i['counted']]
        return {'saldo_awal': picture['opening'], 'batas_aman': picture['limit'], 'saldo_terendah': min(picture['lowest'], picture['opening']),
                'mingguan': [{'minggu': i, 'mulai': str(row['start']), 'masuk': row['in'], 'keluar': row['out'], 'saldo': row['balance'], 'saldo_hati_hati': row['careful']} for i, row in enumerate(picture['weeks'])],
                'minggu_pertama_negatif': next((i for i, row in enumerate(picture['weeks']) if row['balance'] < 0), None), 'minggu_pertama_di_bawah_batas': picture['low_week'],
                'penerimaan_di_luar_horizon': round(sum(i['amount'] for i in incoming if i['week'] is None), 2),
                'catatan': 'Penerimaan memakai kebiasaan bayar tiap pelanggan. Pengeluaran memuat utang, order pembelian, gaji dan setorannya, pajak, angsuran, dan pengeluaran rutin. '
                           'Penjualan yang belum terjadi tidak ditebak.'}

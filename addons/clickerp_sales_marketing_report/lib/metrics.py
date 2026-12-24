"""Kamus metrik: satu tempat untuk nama, satuan, arah, sumber, dan rumus. Target dihubungkan lewat `key`, bukan urutan kolom."""
from collections import namedtuple

Metric = namedtuple('Metric', 'key label unit group formula source additive higher cost target')
#   unit: money | count | percent | number | score     additive: targetnya boleh dibagi rata per bulan dan dijumlahkan antarorang
#   higher: makin besar makin baik     cost: memuat biaya atau laba     target: boleh diberi target

M = {}


def _add(key, label, unit, group, formula, source, additive=False, higher=True, cost=False, target=False):
    M[key] = Metric(key, label, unit, group, formula, source, additive, higher, cost, target)


# ---- A. nilai penjualan
_add('so_value', 'SO Dikonfirmasi', 'money', 'value', 'Nilai pesanan terkonfirmasi sebelum pajak dan setelah diskon, menurut tanggal konfirmasi. Pesanan batal tidak ikut.', 'Pesanan', True, target=True)
_add('so_count', 'Jumlah SO', 'count', 'value', 'Pesanan terkonfirmasi, dihitung sekali per pesanan.', 'Pesanan', True, target=True)
_add('invoice_value', 'Faktur Terbit', 'money', 'value', 'Faktur terposting sebelum pajak, menurut tanggal faktur. Belum dikurangi nota kredit.', 'Faktur', True, target=True)
_add('invoice_count', 'Jumlah Faktur', 'count', 'value', 'Faktur terposting, tidak termasuk nota kredit.', 'Faktur', True)
_add('credit_note_value', 'Nota Kredit', 'money', 'value', 'Nota kredit terposting sebelum pajak, menurut tanggalnya sendiri.', 'Nota kredit', True, higher=False)
_add('credit_note_count', 'Jumlah Nota Kredit', 'count', 'value', 'Nota kredit terposting.', 'Nota kredit', True, higher=False)
_add('net_sales', 'Penjualan Bersih', 'money', 'value', 'Faktur terbit dikurangi nota kredit, sebelum pajak.', 'Faktur dan nota kredit', True, target=True)
_add('cash_collected', 'Kas Diterima', 'money', 'value', 'Pembayaran yang sudah dialokasikan ke faktur, termasuk pajak, menurut tanggal uang diterima. Potongan pajak dan pengembalian uang mengurangi.', 'Pembayaran dan mutasi bank', True, target=True)
_add('invoice_paid_value', 'Faktur Lunas', 'money', 'value', 'Nilai sebelum pajak dari faktur yang lunas pada periode ini.', 'Faktur dan pembayaran', True, target=True)
_add('invoice_paid_count', 'Jumlah Faktur Lunas', 'count', 'value', 'Faktur yang saldonya menjadi nol karena pembayaran.', 'Faktur dan pembayaran', True)
_add('avg_so', 'Rata-rata per SO', 'money', 'value', 'Nilai SO ÷ jumlah SO.', 'Pesanan')
_add('avg_invoice', 'Rata-rata per Faktur', 'money', 'value', 'Nilai faktur terbit ÷ jumlah faktur.', 'Faktur')
# ---- B. laba
_add('gross_profit', 'Laba Kotor', 'money', 'profit', 'Penjualan bersih dikurangi HPP, untuk baris yang HPP-nya diketahui. Uang muka tidak ikut.', 'Faktur, jurnal HPP, stok, pembelian', True, cost=True, target=True)
_add('gm_pct', 'Margin Kotor', 'percent', 'profit', 'Jumlah laba kotor ÷ jumlah penjualan bersih yang HPP-nya diketahui.', 'Faktur, jurnal HPP, stok, pembelian', cost=True, target=True)
# ---- C. diskon
_add('discount_total', 'Total Diskon', 'money', 'discount', 'Potongan pada baris pesanan ditambah baris diskon dan hadiah promo.', 'Baris pesanan', True, higher=False)
_add('discount_rate', 'Tingkat Diskon', 'percent', 'discount', 'Total diskon ÷ nilai sebelum diskon.', 'Baris pesanan', higher=False, target=True)
_add('discount_avg', 'Rata-rata Diskon per SO', 'money', 'discount', 'Total diskon ÷ jumlah SO yang diberi diskon.', 'Baris pesanan', higher=False)
_add('override_count', 'Harga Khusus Disetujui', 'count', 'discount', 'Pengajuan harga di bawah batas yang disetujui pada SO periode ini.', 'Ajukan Diskon dan Rincian Harga', True, higher=False)
_add('override_rate', 'SO dengan Harga Khusus', 'percent', 'discount', 'SO yang punya sedikitnya satu persetujuan harga ÷ jumlah SO.', 'Ajukan Diskon dan Rincian Harga', higher=False)
# ---- D. pelanggan
_add('customers_active', 'Pelanggan Bertransaksi', 'count', 'customer', 'Pelanggan unik yang punya SO pada periode ini.', 'Pesanan dan kontak')
_add('customers_new', 'Pelanggan Baru', 'count', 'customer', 'Pelanggan unik yang belum punya faktur lunas sebelum SO pertamanya pada periode ini.', 'Pesanan, faktur, dan pembayaran', True, target=True)
_add('customers_existing', 'Pelanggan Lama', 'count', 'customer', 'Pelanggan unik yang sudah punya faktur lunas sebelum SO pertamanya pada periode ini.', 'Pesanan, faktur, dan pembayaran')
_add('new_active_customers', 'Pelanggan Baru Aktif', 'count', 'customer', 'Pelanggan unik yang faktur pertamanya lunas pada periode ini.', 'Faktur dan pembayaran', True, target=True)
_add('customer_growth', 'Pertumbuhan Pelanggan', 'percent', 'customer', 'Selisih pelanggan unik dengan periode sebelumnya ÷ pelanggan unik periode sebelumnya.', 'Pesanan dan kontak')
_add('sq_new', 'SQ ke Pelanggan Baru', 'count', 'customer', 'Penawaran ke pelanggan yang belum punya faktur lunas saat penawaran dikirim. Ini jumlah penawaran, bukan pelanggan.', 'Penawaran dan faktur', True, target=True)
_add('sq_existing', 'SQ ke Pelanggan Lama', 'count', 'customer', 'Penawaran ke pelanggan yang sudah punya faktur lunas saat penawaran dikirim.', 'Penawaran dan faktur', True)
# ---- E dan F. funnel dan konversi
_add('sq_count', 'Jumlah SQ', 'count', 'funnel', 'Penawaran yang pernah terkirim, menurut tanggal kirim pertama. Revisi tidak dihitung lagi.', 'Penawaran dan versinya', True, target=True)
_add('sq_value', 'Nilai SQ', 'money', 'funnel', 'Nilai terakhir penawaran sebelum pajak.', 'Penawaran dan versinya', True, target=True)
_add('do_count', 'Jumlah DO', 'count', 'funnel', 'Pengiriman ke pelanggan yang selesai, termasuk pengiriman sebagian.', 'Pengiriman', True)
_add('do_value', 'Nilai DO', 'money', 'funnel', 'Jumlah terkirim × harga bersih di pesanannya.', 'Pengiriman dan pesanan', True)
_add('return_count', 'Retur Barang', 'count', 'funnel', 'Penerimaan kembali dari pelanggan yang selesai.', 'Pengiriman', True, higher=False)
_add('return_value', 'Nilai Retur Barang', 'money', 'funnel', 'Jumlah kembali × harga bersih di pesanannya.', 'Pengiriman dan pesanan', True, higher=False)
_add('so_cancel_count', 'SO Batal', 'count', 'funnel', 'Pesanan yang pernah dikonfirmasi lalu dibatalkan pada periode ini.', 'Pesanan', True, higher=False)
_add('so_cancel_value', 'Nilai SO Batal', 'money', 'funnel', 'Nilai pesanan yang dibatalkan setelah dikonfirmasi.', 'Pesanan', True, higher=False)
_add('period_conversion', 'SO terhadap SQ', 'percent', 'funnel', 'Jumlah SO ÷ jumlah SQ pada periode yang sama. SO bisa berasal dari SQ bulan lalu, jadi nilainya bisa di atas 100%. Untuk konversi sebenarnya lihat Konversi 30, 60, dan 90 Hari.', 'Penawaran dan pesanan')
_add('cohort_30d', 'Konversi 30 Hari', 'percent', 'funnel', 'SQ yang dikirim pada periode ini dan menjadi SO dalam 30 hari ÷ SQ yang umurnya sudah 30 hari.', 'Penawaran dan pesanan', target=True)
_add('cohort_60d', 'Konversi 60 Hari', 'percent', 'funnel', 'Sama, dalam 60 hari.', 'Penawaran dan pesanan', target=True)
_add('cohort_90d', 'Konversi 90 Hari', 'percent', 'funnel', 'Sama, dalam 90 hari.', 'Penawaran dan pesanan', target=True)
# ---- G. menang dan kalah
_add('won_count', 'Menang', 'count', 'winloss', 'Peluang yang penawarannya menjadi SO pada periode ini. Beberapa penawaran untuk satu peluang dihitung sekali.', 'Penawaran dan CRM', True)
_add('lost_count', 'Kalah', 'count', 'winloss', 'Peluang yang pernah diberi penawaran lalu ditandai kalah, atau yang semua penawarannya dibatalkan, pada periode ini.', 'Penawaran dan CRM', True, higher=False)
_add('win_rate', 'Win Rate', 'percent', 'winloss', 'Menang ÷ (menang + kalah). Penawaran yang masih terbuka tidak dihitung.', 'Penawaran dan CRM', target=True)
_add('lost_value', 'Nilai Kalah', 'money', 'winloss', 'Nilai penawaran terakhir dari tiap peluang yang kalah.', 'Penawaran dan CRM', True, higher=False)
# ---- H. piutang
_add('ar_outstanding', 'Piutang', 'money', 'receivable', 'Saldo faktur yang belum dibayar pada tanggal batas, termasuk pajak. Pembayaran sebagian sudah dikurangi.', 'Faktur dan pembayaran', higher=False)
_add('ar_overdue', 'Piutang Lewat Tempo', 'money', 'receivable', 'Bagian piutang yang melewati tanggal jatuh tempo.', 'Faktur dan pembayaran', higher=False)
_add('ar_overdue_share', 'Porsi Lewat Tempo', 'percent', 'receivable', 'Piutang lewat tempo ÷ seluruh piutang.', 'Faktur dan pembayaran', higher=False, target=True)
# ---- I. retensi
_add('repeat_customers', 'Pelanggan Berulang', 'count', 'retention', 'Pelanggan yang difakturkan pada periode ini dan sudah pernah difakturkan pada tanggal sebelumnya.', 'Faktur', target=True)
_add('repeat_rate', 'Porsi Pelanggan Berulang', 'percent', 'retention', 'Pelanggan berulang ÷ pelanggan yang difakturkan pada periode ini.', 'Faktur', target=True)
_add('retention_rate', 'Retensi', 'percent', 'retention', 'Pelanggan yang membeli pada jendela sebelumnya dan membeli lagi pada jendela terakhir ÷ pelanggan jendela sebelumnya.', 'Faktur', target=True)
_add('churn_risk_count', 'Berisiko Berhenti', 'count', 'retention', 'Pelanggan yang sudah lewat dari siklus belinya sendiri. Tanda untuk ditindaklanjuti, bukan kepastian.', 'Faktur', higher=False)
# ---- J. konsentrasi
_add('top_1_rep_share', 'Porsi 1 Sales Teratas', 'percent', 'concentration', 'Penjualan bersih sales terbesar ÷ seluruh penjualan bersih.', 'Faktur', higher=False)
_add('top_3_rep_share', 'Porsi 3 Sales Teratas', 'percent', 'concentration', 'Penjualan bersih 3 sales terbesar ÷ seluruh penjualan bersih.', 'Faktur', higher=False)
_add('top_5_customer_share', 'Porsi 5 Pelanggan Teratas', 'percent', 'concentration', 'Penjualan bersih 5 pelanggan terbesar ÷ seluruh penjualan bersih.', 'Faktur', higher=False)
# ---- K. cross-sell
_add('lines_per_so', 'Produk per SO', 'number', 'attach', 'Jumlah produk berbeda per SO, dijumlahkan ÷ jumlah SO.', 'Baris pesanan')
_add('accessory_rate', 'SO dengan Aksesori', 'percent', 'attach', 'SO yang memuat produk utama dan aksesori ÷ SO yang memuat produk utama.', 'Baris pesanan dan kategori produk', target=True)
_add('calibration_rate', 'SO dengan Jasa Kalibrasi', 'percent', 'attach', 'SO yang memuat produk utama dan jasa kalibrasi ÷ SO yang memuat produk utama.', 'Baris pesanan dan kategori produk', target=True)
_add('cross_sell_rate', 'Cross-sell', 'percent', 'attach', 'SO yang memuat produk utama serta aksesori atau jasa kalibrasi ÷ SO yang memuat produk utama.', 'Baris pesanan dan kategori produk', target=True)
# ---- CSAT
_add('csat', 'Kepuasan Pelanggan', 'score', 'csat', 'Jumlah nilai (1–5) ÷ jumlah penilaian yang masuk. Tiket tanpa penilaian tidak dihitung.', 'Helpdesk', target=True)

GROUPS = [('value', 'Nilai Penjualan'), ('profit', 'Laba'), ('discount', 'Diskon dan Harga Khusus'), ('customer', 'Pelanggan'), ('funnel', 'Funnel dan Konversi'),
          ('winloss', 'Menang dan Kalah'), ('receivable', 'Piutang'), ('retention', 'Retensi'), ('concentration', 'Konsentrasi'), ('attach', 'Cross-sell'), ('csat', 'Kepuasan Pelanggan')]
TARGETABLE = [m for m in M.values() if m.target]
COST_KEYS = frozenset(k for k, m in M.items() if m.cost)
# Metrik yang targetnya diisi dalam persen (45 = 45%).
PERCENT_KEYS = frozenset(k for k, m in M.items() if m.unit == 'percent')

ARCHETYPES = [('balanced', 'Seimbang'), ('hunter', 'Hunter (mencari pelanggan baru)'), ('farmer', 'Farmer (merawat pelanggan lama)')]
# Usulan bobot per peran, berjumlah 100. Angka targetnya diisi pengelola target.
PRESETS = {
    'balanced': [('net_sales', 40), ('new_active_customers', 15), ('repeat_customers', 15), ('win_rate', 15), ('cash_collected', 15)],
    'hunter': [('so_value', 30), ('customers_new', 35), ('sq_new', 15), ('win_rate', 20)],
    'farmer': [('net_sales', 30), ('repeat_customers', 30), ('retention_rate', 25), ('cash_collected', 15)],
}

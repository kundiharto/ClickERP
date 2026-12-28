"""Definisi proses bisnis. Statusnya tetap milik dokumen; di sini hanya urutan yang sah, batas wajar, prasyarat, dan penanggung jawabnya.

Batas wajar dalam hari kalender adalah titik awal yang dipakai mendeteksi pekerjaan mandek. Target resmi tetap di Kebijakan SLA (Kinerja Kerja)."""
from odoo.addons.clickerp_insights.lib.registry import Relation, Stage, add_event, add_process, add_relations

from .insight_catalog import confirmed_orders, demand, discoveries, discovery_inquiries, linked_requests, open_overrides, order_inquiries, overdue_invoices, supplier_profile


def need(test, text):
    """Prasyarat tahap: keterangan yang kurang, atau False."""
    return lambda r: False if test(r) else text


SALES, PURCHASING, FINANCE, MARKOM, PEOPLE, PRODUCT = 'Sales', 'Purchasing', 'Finance', 'Markom', 'SDM', 'Admin Produk'

# 1. Inquiry menjadi penawaran
add_process('inquiry', name='Inquiry sampai Penawaran', model='pi.inquiry', domain='sales', order=10, exceptions='Inquiry batal atau kalah boleh dibuka lagi dan kembali ke Baru.', stages={
    'new': Stage('Baru', ('analyzing', 'matched', 'sourcing', 'unfulfillable', 'lost', 'cancelled'), 1, 'Isi kebutuhan lalu klik “Cocokkan Produk”', SALES,
                 (need(lambda r: r.line_ids, 'daftar kebutuhan produk'), need(lambda r: r.owner_id, 'penanggung jawab'))),
    'analyzing': Stage('Dianalisis', ('matched', 'sourcing', 'quoted', 'won', 'unfulfillable', 'lost', 'cancelled'), 2, 'Putuskan produk untuk setiap kebutuhan', SALES,
                       (need(lambda r: not r.line_ids.filtered(lambda l: l.match_status == 'incomplete'), 'data produk pada sebagian kebutuhan'),)),
    'sourcing': Stage('Menunggu Sourcing', ('analyzing', 'matched', 'quoted', 'won', 'unfulfillable', 'lost', 'cancelled'), 4, 'Kabari pelanggan dan pantau pencariannya', PURCHASING),
    'matched': Stage('Siap Ditawarkan', ('analyzing', 'sourcing', 'quoted', 'won', 'unfulfillable', 'lost', 'cancelled'), 1, 'Klik “Buat Penawaran”', SALES),
    'quoted': Stage('Sudah Ditawarkan', ('won', 'lost', 'cancelled'), 5, 'Tindak lanjuti jawaban pelanggan', SALES),
    'won': Stage('Menang', ('quoted', 'matched', 'analyzing', 'sourcing', 'new'), end=True), 'lost': Stage('Kalah', ('new',), end=True, fail=True), 'unfulfillable': Stage('Tidak Bisa Dipenuhi', ('analyzing', 'matched', 'sourcing'), end=True, fail=True),
    'cancelled': Stage('Dibatalkan', ('new',), end=True, fail=True)})
add_relations('pi.inquiry',
              Relation('Pencarian produk', find=discoveries, blocks=True), Relation('Pengecualian harga', find=open_overrides, blocks=True),
              Relation('Penawaran', path='sale_order_ids'), Relation('Pelanggan', path='partner_id'), Relation('Peluang', path='lead_id'), Relation('Produk yang diminta', path='line_ids.product_tmpl_id'))

# 2. Pencocokan dan sourcing
add_process('sourcing', name='Pencarian dan Sourcing Produk', model='pi.discovery.request', domain='sourcing', order=20, exceptions='Pencarian boleh ditutup tanpa hasil dengan catatan alasannya.', stages={
    'new': Stage('Baru', ('searching', 'candidates_found', 'cannot_fulfill', 'cancelled'), 1, 'Klik “Mulai Pencarian”', PURCHASING, (need(lambda r: r.owner_id, 'penanggung jawab Purchasing'),)),
    'searching': Stage('Mencari', ('candidates_found', 'cannot_fulfill', 'cancelled'), 3, 'Catat kandidat dan minta penawaran pemasok', PURCHASING, (need(lambda r: r.option_ids, 'kandidat produk'),)),
    'candidates_found': Stage('Kandidat Ditemukan', ('verifying', 'resolved', 'cannot_fulfill', 'cancelled'), 2, 'Minta verifikasi teknis', PURCHASING),
    'verifying': Stage('Diverifikasi', ('resolved', 'cannot_fulfill', 'cancelled', 'candidates_found'), 3, 'Tandai kandidat terpilih, lalu selesaikan', 'Verifikator Teknis',
                       (need(lambda r: r.selected_option_id, 'kandidat terpilih'),)),
    'resolved': Stage('Selesai', end=True), 'cannot_fulfill': Stage('Tidak Bisa Dipenuhi', end=True, fail=True), 'cancelled': Stage('Dibatalkan', end=True, fail=True)})
add_relations('pi.discovery.request', Relation('Inquiry yang menunggu', find=discovery_inquiries), Relation('Kandidat produk', path='option_ids.product_tmpl_id', blocks=True))

# 3. Verifikasi pemasok
add_process('supplier', name='Verifikasi Pemasok', model='pi.supplier.profile', domain='sourcing', order=30, exceptions='Pemasok yang ditangguhkan harus ditinjau ulang sebelum dipakai lagi.', stages={
    'draft': Stage('Draf', ('under_review',), 7, 'Klik “Mulai Tinjauan”', PURCHASING),
    'under_review': Stage('Ditinjau', ('approved', 'rejected'), 4, 'Selesaikan daftar periksa, lalu ajukan persetujuan', PURCHASING,
                          (need(lambda r: r.latest_verification_result in ('passed', 'passed_with_conditions'), 'verifikasi pemasok yang lulus'),)),
    'approved': Stage('Disetujui', ('suspended', 'under_review'), end=True), 'suspended': Stage('Ditangguhkan', ('under_review',), 14, 'Tinjau ulang atau hentikan kerja sama', PURCHASING),
    'rejected': Stage('Ditolak', ('under_review',), end=True, fail=True)})
add_relations('pi.supplier.profile', Relation('Persetujuan', find=linked_requests, blocks=True), Relation('Kontak pemasok', path='partner_id'))

# 4. Validasi produk
add_process('product', name='Validasi Produk', model='product.template', domain='product', stage='pi_state', order=40, exceptions='Produk lama langsung berstatus Aktif dan tidak diminta mengulang validasi.', stages={
    'candidate': Stage('Kandidat', ('under_review', 'archived'), 5, 'Lengkapi data, lalu ajukan tinjauan', PURCHASING, (need(lambda r: r.categ_id, 'kategori'), need(lambda r: r.uom_id, 'satuan'))),
    'under_review': Stage('Ditinjau', ('approved', 'archived'), 4, 'Selesaikan verifikasi teknis, lalu setujui', PRODUCT),
    'approved': Stage('Disetujui', ('active', 'discontinued'), end=True), 'active': Stage('Aktif', ('discontinued',), end=True),
    'discontinued': Stage('Dihentikan', ('active', 'archived'), end=True, fail=True), 'archived': Stage('Diarsipkan', end=True, fail=True)})
add_relations('product.template', Relation('Inquiry yang membutuhkan', find=demand))

# 5. Masa berlaku komersial
add_process('commercial', name='Harga dan Masa Berlaku', model='pi.offer.version', domain='pricing', order=50, exceptions='Versi lama digantikan otomatis saat versi baru aktif.', stages={
    'draft': Stage('Draf', ('in_review', 'withdrawn'), 5, 'Lengkapi harga dan masa berlaku, lalu ajukan', 'Pricing', (need(lambda r: r.selling_price > 0, 'harga jual'), need(lambda r: r.valid_until_date, 'masa berlaku'))),
    'in_review': Stage('Menunggu Persetujuan', ('approved', 'active', 'draft', 'withdrawn'), 2, 'Penyetuju memutuskan harga', 'Penyetuju Harga'),
    'approved': Stage('Disetujui', ('active', 'withdrawn', 'expired', 'superseded'), 3, 'Klik “Aktifkan”', 'Pricing'),
    'active': Stage('Aktif', ('superseded', 'expired', 'withdrawn', 'draft'), end=True), 'superseded': Stage('Digantikan', end=True), 'expired': Stage('Berakhir', ('draft',), end=True, fail=True),
    'withdrawn': Stage('Ditarik', end=True, fail=True)})
add_relations('pi.offer.version', Relation('Persetujuan', path='approval_request_id', blocks=True), Relation('Produk', path='product_tmpl_id'))

# 6. Persetujuan harga dan pembelian
add_process('approval', name='Persetujuan', model='clickerp.approval.request', domain='pricing', order=60, exceptions='Permintaan yang ditolak boleh dikembalikan ke draf dan dikirim lagi.', stages={
    'new': Stage('Draf', ('pending',), 3, 'Lengkapi, lalu kirim', 'Pemohon'), 'pending': Stage('Menunggu', ('approved', 'refused', 'cancel'), 2, 'Penyetuju memutuskan', 'Penyetuju', (need(lambda r: r.approver_ids, 'penyetuju'),)),
    'approved': Stage('Disetujui', ('cancel',), end=True), 'refused': Stage('Ditolak', ('new', 'pending', 'cancel'), end=True, fail=True), 'cancel': Stage('Dibatalkan', ('new',), end=True, fail=True)})
add_relations('clickerp.approval.request', Relation('Dokumen yang menunggu', find=lambda r: r._linked_record()))
add_process('price_exception', name='Pengecualian Harga', model='pi.price.override', domain='pricing', order=61, stages={
    'pending': Stage('Menunggu', ('approved', 'rejected', 'cancelled', 'invalidated'), 1, 'Penyetuju memutuskan harga khusus', 'Penyetuju Harga'), 'approved': Stage('Disetujui', ('invalidated',), end=True),
    'rejected': Stage('Ditolak', end=True, fail=True), 'cancelled': Stage('Dibatalkan', end=True, fail=True), 'invalidated': Stage('Gugur', end=True, fail=True)})
add_relations('pi.price.override', Relation('Inquiry', path='inquiry_id'), Relation('Pelanggan', path='partner_id'))


# 7. Pembelian
def purchase_stage(order):
    return 'received' if order.state == 'purchase' and order.receipt_status in ('full', False) else order.state


add_process('purchase', name='Pembelian', model='purchase.order', domain='purchase', stage=purchase_stage, order=70, exceptions='Pesanan jasa tanpa penerimaan barang dianggap selesai saat dikonfirmasi.', stages={
    'draft': Stage('Permintaan Harga', ('sent', 'to approve', 'purchase', 'received', 'cancel'), 5, 'Lengkapi, lalu kirim atau konfirmasi', PURCHASING, (need(lambda r: r.order_line, 'barang yang dipesan'),)),
    'sent': Stage('Terkirim ke Pemasok', ('draft', 'to approve', 'purchase', 'received', 'cancel'), 5, 'Tindak lanjuti jawaban pemasok', PURCHASING),
    'to approve': Stage('Menunggu Persetujuan', ('purchase', 'received', 'cancel', 'draft'), 2, 'Penyetuju memutuskan', 'Penyetuju Pembelian'),
    'purchase': Stage('Menunggu Barang', ('received', 'cancel'), 0, 'Pantau kedatangan barang', PURCHASING), 'received': Stage('Selesai', ('purchase', 'cancel'), end=True),
    'cancel': Stage('Dibatalkan', ('draft',), end=True, fail=True)})
add_relations('purchase.order', Relation('Persetujuan', find=linked_requests, blocks=True), Relation('Status pemasok', find=supplier_profile, blocks=True), Relation('Pemasok', path='partner_id'))

# 8. Penjualan dan tindak lanjut pelanggan
add_process('sales', name='Penawaran dan Tindak Lanjut', model='sale.order', domain='sales', order=80, stages={
    'draft': Stage('Draf Penawaran', ('sent', 'sale', 'cancel'), 2, 'Periksa, lalu kirim ke pelanggan', SALES, (need(lambda r: r.order_line, 'produk yang ditawarkan'),)),
    'sent': Stage('Terkirim', ('sale', 'cancel', 'draft'), 5, 'Hubungi pelanggan untuk kepastian', SALES), 'sale': Stage('Pesanan', ('cancel',), end=True), 'cancel': Stage('Dibatalkan', ('draft',), end=True, fail=True)})
add_relations('sale.order', Relation('Inquiry', find=order_inquiries), Relation('Pelanggan', path='partner_id'), Relation('Peluang', path='opportunity_id'), Relation('Faktur', path='invoice_ids'))
add_relations('res.partner', Relation('Pesanan terakhir', find=lambda r: confirmed_orders(r)[:3]), Relation('Faktur menunggak', find=lambda r: overdue_invoices(r)[:5]))

# 9. Markom dan penerbitan
add_process('creative', name='Permintaan Materi', model='pi.creative.request', domain='marketing', order=90, exceptions='Materi boleh dimulai tanpa harga bila sampelnya tersedia.', stages={
    'new': Stage('Baru', ('brief_ready', 'cancelled'), 2, 'Lengkapi brief', 'Pemohon', (need(lambda r: r.brief_state == 'ready', 'brief yang siap'),)),
    'brief_ready': Stage('Brief Siap', ('in_production', 'cancelled'), 2, 'Klik “Mulai Produksi”', MARKOM, (need(lambda r: not r.blocker, 'data produk yang menjadi syarat'),)),
    'in_production': Stage('Dikerjakan', ('review', 'cancelled', 'brief_ready'), 5, 'Kirim ke review', MARKOM), 'review': Stage('Direview', ('approved', 'revision', 'in_production', 'cancelled'), 2, 'Penyetuju memeriksa hasil', 'Peninjau'),
    'revision': Stage('Revisi', ('review', 'cancelled'), 3, 'Perbaiki, lalu kirim ulang', MARKOM), 'approved': Stage('Disetujui', ('delivered', 'cancelled'), 2, 'Serahkan ke pemohon', MARKOM),
    'delivered': Stage('Diserahkan', end=True), 'cancelled': Stage('Dibatalkan', ('new', 'brief_ready'), end=True, fail=True)})
add_relations('pi.creative.request', Relation('Persetujuan', path='approval_request_id', blocks=True), Relation('Produk', path='product_ids', blocks=True))
add_process('publishing', name='Konten dan Penerbitan', model='pi.content', domain='marketing', order=91, exceptions='Konten terbit bisa kembali ke Perlu Diperbarui saat data produknya berubah.', stages={
    'idea': Stage('Ide', ('planned', 'drafting', 'archived')), 'planned': Stage('Direncanakan', ('drafting', 'archived', 'idea'), 0, 'Klik “Mulai Menulis”', MARKOM),
    'drafting': Stage('Ditulis', ('review', 'archived'), 5, 'Selesaikan tulisan, lalu kirim review', MARKOM, (need(lambda r: r.version_ids, 'naskah'),)),
    'review': Stage('Direview', ('approved', 'drafting'), 2, 'Penyetuju memeriksa naskah', 'Peninjau'), 'approved': Stage('Disetujui', ('scheduled', 'published', 'drafting', 'review', 'archived'), 3, 'Jadwalkan terbit', MARKOM),
    'scheduled': Stage('Dijadwalkan', ('published', 'drafting', 'update_needed', 'archived'), 0, 'Terbitkan sesuai jadwal', MARKOM),
    'update_needed': Stage('Perlu Diperbarui', ('drafting', 'review', 'published', 'unpublished', 'archived'), 3, 'Perbarui isinya', MARKOM), 'published': Stage('Terbit', ('update_needed', 'drafting', 'unpublished', 'scheduled', 'archived'), end=True),
    'unpublished': Stage('Diturunkan', ('scheduled', 'drafting', 'published', 'archived'), end=True, fail=True), 'archived': Stage('Diarsipkan', ('idea', 'drafting'), end=True, fail=True)})
add_relations('pi.content', Relation('Publikasi', path='publication_ids'), Relation('Produk', path='product_ids', blocks=True))
add_process('publication', name='Publikasi di Website', model='pi.publication', domain='marketing', order=92, stages={
    'scheduled': Stage('Dijadwalkan', ('published', 'unpublished'), 0, 'Terbitkan sesuai jadwal', 'Pengelola Website'), 'published': Stage('Terbit', ('stale', 'broken', 'unpublish_requested', 'unpublished'), end=True),
    'stale': Stage('Isinya Usang', ('published', 'unpublish_requested', 'unpublished', 'broken'), 3, 'Terbitkan versi terbaru', 'Pengelola Website'),
    'broken': Stage('Tautan Rusak', ('published', 'stale', 'unpublish_requested', 'unpublished'), 1, 'Perbaiki halamannya', 'Pengelola Website'),
    'unpublish_requested': Stage('Diminta Turun', ('unpublished', 'published'), 2, 'Turunkan halamannya', 'Pengelola Website'), 'unpublished': Stage('Diturunkan', ('published',), end=True, fail=True)})
add_relations('pi.publication', Relation('Konten', path='content_id', blocks=True))


# 10. Faktur dan penagihan
def invoice_stage(move):
    if move.move_type != 'out_invoice':
        return False
    if move.state == 'posted':
        return 'paid' if move.payment_state in ('paid', 'in_payment', 'reversed') else 'open'
    return move.state


add_process('collection', name='Faktur dan Penagihan', model='account.move', domain='finance', stage=invoice_stage, order=100, exceptions='Pembayaran sebagian tetap di tahap Menunggu Pembayaran sampai lunas.', stages={
    'draft': Stage('Draf', ('open', 'paid', 'cancel'), 2, 'Periksa, lalu posting faktur', FINANCE, (need(lambda r: r.partner_id, 'pelanggan'), need(lambda r: r.invoice_line_ids, 'baris faktur'))),
    'open': Stage('Menunggu Pembayaran', ('paid', 'draft', 'cancel'), 0, 'Tagih saat jatuh tempo', FINANCE), 'paid': Stage('Lunas', ('open', 'draft'), end=True), 'cancel': Stage('Dibatalkan', ('draft',), end=True, fail=True)})
add_relations('account.move', Relation('Pelanggan', find=lambda r: r.partner_id if r.is_sale_document() else r.partner_id.browse()), Relation('Pemasok', find=lambda r: r.partner_id if r.is_purchase_document() else r.partner_id.browse()), Relation('Pesanan', path='invoice_line_ids.sale_line_ids.order_id'))

# 11. SDM
add_process('leave', name='Pengajuan Cuti', model='hr.leave', domain='people', order=110, stages={
    'confirm': Stage('Menunggu Atasan', ('validate1', 'validate', 'refuse', 'cancel'), 2, 'Atasan memutuskan', 'Atasan'), 'validate1': Stage('Menunggu SDM', ('validate', 'refuse', 'cancel'), 2, 'SDM memutuskan', PEOPLE),
    'validate': Stage('Disetujui', ('refuse', 'cancel', 'confirm'), end=True), 'refuse': Stage('Ditolak', ('confirm',), end=True, fail=True), 'cancel': Stage('Dibatalkan', ('confirm',), end=True, fail=True)})
add_process('expense', name='Pengeluaran Karyawan', model='hr.expense', domain='people', order=111, stages={
    'draft': Stage('Draf', ('submitted',), 14, 'Lengkapi bukti, lalu ajukan', 'Karyawan'), 'submitted': Stage('Menunggu Atasan', ('approved', 'refused', 'draft'), 3, 'Atasan memutuskan', 'Atasan'),
    'approved': Stage('Menunggu Pembayaran', ('posted', 'in_payment', 'paid', 'refused', 'draft'), 5, 'Finance membayar', FINANCE), 'posted': Stage('Dibukukan', ('in_payment', 'paid', 'approved', 'draft'), end=True),
    'in_payment': Stage('Dibayarkan', ('paid', 'posted'), end=True), 'paid': Stage('Lunas', end=True), 'refused': Stage('Ditolak', ('draft',), end=True, fail=True)})

# ---------------------------------------------------------------------- peristiwa
# process = pekerjaan berpindah tahap; domain = keadaan data berubah; technical = bukti teknis pengiriman.
for code, label, kind in (
        ('work.source.changed', 'Dokumen berpindah tahap atau penanggung jawab', 'process'), ('work.source.wait', 'Dokumen mulai atau selesai menunggu persetujuan', 'process'), ('work.evidence', 'WhatsApp terkirim atau dibalas', 'technical'),
        ('pi.inquiry.line.matched', 'Kebutuhan mendapat produk', 'domain'), ('pi.inquiry.line.unmatched', 'Kebutuhan tidak menemukan produk', 'domain'), ('pi.discovery.resolved', 'Pencarian produk selesai', 'process'),
        ('pi.product.state.changed', 'Status produk berubah', 'process'), ('pi.supplier.approved', 'Pemasok disetujui', 'process'), ('pi.supplier.suspended', 'Pemasok ditangguhkan', 'process'),
        ('pi.supplier.quotation.received', 'Penawaran pemasok diterima', 'domain'), ('pi.supplier.quotation.expired', 'Penawaran pemasok berakhir', 'domain'),
        ('pi.offer.version.submitted', 'Harga diajukan', 'process'), ('pi.offer.version.activated', 'Harga aktif', 'process'), ('pi.offer.version.expired', 'Harga berakhir', 'domain'), ('pi.validity.expiring', 'Masa berlaku hampir habis', 'domain'),
        ('pi.validity.expired', 'Masa berlaku habis', 'domain'), ('pi.content.update_needed', 'Konten perlu diperbarui', 'domain'), ('pi.publication.broken', 'Halaman rusak', 'technical'), ('pi.publication.stale', 'Halaman usang', 'domain'),
        ('pi.creative.escalated', 'Revisi materi melewati batas', 'process'),
        ('sale.cost.raised', 'Harga beli barang di penawaran naik', 'domain'), ('sale.ready.changed', 'Jadwal barang pesanan berubah', 'domain')):
    add_event(code, label, kind)

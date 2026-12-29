"""Kamus layanan yang bisa diminta dari dokumen mana pun.

Kode menentukan apa hasilnya dan syaratnya. Pengaturan tiap perusahaan hanya bisa mempersempitnya: mematikan, membatasi peminta, menunjuk pelaksana."""
from dataclasses import dataclass

ASSET, CONTENT, PUBLICATION = 'asset', 'content', 'publication'
RESULTS = [(ASSET, 'Materi'), (CONTENT, 'Konten'), (PUBLICATION, 'Halaman website')]
# yang mengerjakan, dan yang menunjuk orangnya bila belum ada
WORKERS = {ASSET: 'clickerp_pi_core.group_pi_creative', CONTENT: 'clickerp_pi_core.group_pi_content', PUBLICATION: 'clickerp_pi_core.group_pi_content'}
MANAGERS = {ASSET: 'clickerp_pi_creative.group_pi_creative_manager', CONTENT: 'clickerp_pi_content.group_pi_content_manager', PUBLICATION: 'clickerp_pi_content.group_pi_content_manager'}
ANY = '*'
SERVICES = {}


@dataclass(frozen=True)
class Service:
    code: str
    label: str
    result: str                     # yang dikerjakan: materi disetujui di permintaannya, konten di versinya, halaman selesai saat tayang
    type: str                       # jenis materi di Studio Kreatif
    needs_product: bool = False
    sources: tuple = (ANY,)         # model asal yang didukung; ANY = semua yang terdaftar
    standalone: bool = True         # boleh diminta dari ClickPublish, tanpa dokumen asal
    groups: tuple = ()              # peminta wajib punya salah satunya; kosong = semua karyawan
    content_type: str = ''
    reuse: bool = False             # memperbaiki konten produk yang sudah tayang, bukan membuat yang baru
    days: int = 7                   # tenggat bawaan
    ask: str = ''                   # contoh yang tampil di isian kebutuhan

    def supports(self, model):
        return ANY in self.sources or model in self.sources


def add_service(code, label, result, type, **vals):
    SERVICES[code] = Service(code=code, label=label, result=result, type=type, **vals)


def choices():
    return [(service.code, service.label) for service in SERVICES.values()]


add_service('product_article', 'Artikel Produk', CONTENT, 'copy', needs_product=True, content_type='product', ask='Mis. bahas cara memilih rentang ukur untuk ruang bersih.')
add_service('product_brochure', 'Brosur', ASSET, 'brochure_catalog', needs_product=True, ask='Mis. dipakai di pameran 20 Januari, A4 dua sisi.')
add_service('product_photo', 'Foto', ASSET, 'photo', needs_product=True, days=5, ask='Mis. latar putih, tampak depan dan samping, beserta kotaknya.')
add_service('product_video', 'Video', ASSET, 'video', days=14, ask='Mis. cara menyalakan alat dan membaca hasilnya, paling lama 60 detik.')
add_service('graphic_design', 'Desain Grafis', ASSET, 'graphic', ask='Mis. spanduk 3 x 1 meter untuk ruang tunggu.')
add_service('web_listing', 'Tampilkan di Website', PUBLICATION, 'copy', needs_product=True, ask='Mis. tampilkan sebelum promosi bulan depan dimulai.')
add_service('seo_improvement', 'Perbaikan SEO', CONTENT, 'copy', content_type='seo', reuse=True, ask='Mis. halamannya tidak muncul saat dicari dengan kata "flow meter".')

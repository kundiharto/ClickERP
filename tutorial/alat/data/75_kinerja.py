"""Pekerjaan November dan Desember 2026 untuk bab Kinerja Kerja. Dijalankan sekali, setelah data aplikasi.
Dokumennya sungguhan dan melewati alur biasa; hanya jamnya yang dimundurkan supaya ada riwayat untuk dibaca."""
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest.mock import patch

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True, mail_create_nosubscribe=True, mail_auto_subscribe_no_notify=True))
if env["clickerp.kpi.period"].search_count([("name", "=", "November 2026")]):
    raise SystemExit("Data kinerja sudah ada.")
Jam = type(env["clickerp.work.hours"])


@contextmanager
def pukul(bulan, tanggal, jam, menit=0):
    """Jam WIB."""
    saat = datetime(2026, bulan, tanggal, jam, menit) - timedelta(hours=7)
    with patch.object(Jam, "_now", lambda self: saat), patch("odoo.fields.Datetime.now", lambda *a: saat), patch.object(env.cr, "now", lambda: saat, create=True):
        yield saat


orang = {k: env.ref(f"{M}.user_{k}") for k in ("ratna", "dimas", "bayu", "wulan", "agus", "maya", "nina", "fajar")}
sebagai = lambda siapa, model: env[model].with_user(orang[siapa]).with_context(**env.context).sudo()
klinik, kafe = env.ref(f"{M}.klinik"), env.ref(f"{M}.kafe")

# --- Tiket Fajar: (judul, pelanggan, masuk, selesai) ---------------------------------------------------------------
tim = env["clickerp.helpdesk.team"].search([], limit=1)
tahap = tim.stage_ids if "stage_ids" in tim._fields else env["clickerp.helpdesk.stage"].search([])
print("tahap", [(t.name, t.closed if "closed" in t._fields else t.fold) for t in tahap])
TIKET = [
    ("AC ruang tunggu berisik", klinik, (11, 2, 9), (11, 3, 11)), ("Remote AC tidak merespons", kafe, (11, 4, 10), (11, 4, 15)),
    ("Minta jadwal cuci AC", klinik, (11, 6, 9), (11, 9, 10)), ("AC ruang rapat bocor", klinik, (11, 10, 8), (11, 16, 10)),
    ("Lampu filter SK-200 menyala", kafe, (11, 17, 13), (11, 18, 10)), ("Tanya garansi kompresor", klinik, (11, 24, 9), (11, 25, 9)),
    ("AC lantai dua mati sendiri", klinik, (12, 1, 9), (12, 7, 15)), ("Bau tidak sedap dari AC", kafe, (12, 3, 10), (12, 4, 11)),
    ("Suhu AC tidak stabil", klinik, (12, 8, 9), (12, 14, 14)), ("Pasang ulang pipa buangan", kafe, (12, 10, 13), (12, 11, 15)),
    ("AC ruang farmasi kurang dingin", klinik, (12, 14, 9), (12, 18, 10)), ("Filter SK-200 perlu diganti", kafe, (12, 21, 9), (12, 21, 15)),
    ("AC kasir menetes", kafe, (12, 17, 9), None), ("Permintaan cek berkala", klinik, (12, 23, 14), None),
]
terima, kerja, tutup = tahap[0], tahap[1], next(t for t in tahap if (t.closed if "closed" in t._fields else t.fold))
for judul, siapa, masuk, selesai in TIKET:
    with pukul(*masuk):
        t = sebagai("fajar", "clickerp.helpdesk.ticket").create({"name": judul, "partner_id": siapa.id, "team_id": tim.id, "user_id": orang["fajar"].id, "stage_id": terima.id})
    with pukul(masuk[0], masuk[1], masuk[2] + 1):
        t.write({"stage_id": kerja.id, "first_response_date": env["clickerp.work.hours"]._now()})
    if selesai:
        with pukul(*selesai):
            t.write({"stage_id": tutup.id})

# --- Penawaran Dimas: (pelanggan, produk, jumlah, dibuat, terkirim) ------------------------------------------------
TAWAR = [(klinik, "ac", 2, (11, 3, 9), (11, 3, 15)), (kafe, "sk200", 1, (11, 5, 10), (11, 6, 9)), (klinik, "sk200", 3, (11, 11, 9), (11, 12, 14)), (kafe, "ac", 1, (11, 18, 9), (11, 18, 16)),
         (klinik, "ac", 4, (11, 23, 10), (11, 24, 11)), (kafe, "sk200", 2, (12, 2, 9), (12, 2, 14)), (klinik, "sk200", 2, (12, 4, 9), (12, 7, 10)), (kafe, "ac", 2, (12, 9, 13), (12, 10, 11)),
         (klinik, "ac", 1, (12, 15, 9), (12, 15, 15)), (kafe, "ac", 3, (12, 18, 9), (12, 21, 10)), (klinik, "sk200", 5, (12, 23, 10), None)]
for siapa, produk, jumlah, dibuat, kirim in TAWAR:
    with pukul(*dibuat) as saat:
        so = sebagai("dimas", "sale.order").create({"partner_id": siapa.id, "user_id": orang["dimas"].id, "date_order": saat,
                                                    "order_line": [(0, 0, {"product_id": env.ref(f"{M}.{produk}").product_variant_id.id, "product_uom_qty": jumlah})]})
    if kirim:
        with pukul(*kirim):
            so.write({"state": "sent"})

# --- Pembelian Bayu: lama menunggu jawaban pemasok ----------------------------------------------------------------
BELI = [("pemasok_ac", "ac", 5, (11, 2, 9), (11, 2, 13), (11, 6, 10)), ("pemasok_komponen", "filter", 10, (11, 9, 9), (11, 9, 11), (11, 13, 14)), ("pemasok_komponen", "kipas", 6, (11, 16, 9), (11, 16, 14), (11, 20, 10)),
        ("pemasok_ac", "ac", 3, (11, 23, 9), (11, 23, 12), (11, 27, 11)), ("pemasok_komponen", "panel", 8, (11, 26, 9), (11, 26, 11), (11, 30, 15)),
        ("pemasok_ac", "ac", 4, (12, 1, 9), (12, 1, 13), (12, 7, 10)), ("pemasok_komponen", "rangka", 6, (12, 3, 9), (12, 3, 11), (12, 9, 14)), ("pemasok_komponen", "filter", 12, (12, 8, 9), (12, 8, 14), (12, 14, 10)),
        ("pemasok_ac", "ac", 2, (12, 10, 9), (12, 10, 12), (12, 16, 11)), ("pemasok_komponen", "kipas", 9, (12, 15, 9), (12, 15, 11), (12, 21, 15)), ("pemasok_ac", "ac", 6, (12, 21, 9), (12, 21, 13), None)]
for pemasok, produk, jumlah, dibuat, kirim, pesan in BELI:
    p = env.ref(f"{M}.{produk}").product_variant_id
    with pukul(*dibuat) as saat:
        po = sebagai("bayu", "purchase.order").create({"partner_id": env.ref(f"{M}.{pemasok}").id, "user_id": orang["bayu"].id, "date_order": saat,
                                                       "order_line": [(0, 0, {"product_id": p.id, "product_qty": jumlah, "price_unit": p.standard_price})]})
    with pukul(*kirim):
        po.write({"state": "sent"})
    if pesan:
        with pukul(*pesan):
            po.button_confirm()

# --- Aktivitas gudang Wulan: (ringkasan, dibuat, tenggat, selesai) ------------------------------------------------
TUGAS = [("Hitung stok filter HEPA", (11, 3, 8), (11, 4), (11, 4, 11)), ("Rapikan rak komponen", (11, 9, 8), (11, 11), (11, 10, 15)), ("Cek suhu gudang", (11, 16, 8), (11, 17), (11, 17, 10)),
         ("Kirim laporan stok bulanan", (11, 25, 8), (11, 27), (11, 27, 14)), ("Hitung stok kipas", (11, 27, 8), (11, 30), (11, 30, 9)),
         ("Hitung stok rangka", (12, 2, 8), (12, 3), (12, 3, 11)), ("Pisahkan barang rusak", (12, 7, 8), (12, 9), (12, 9, 10)), ("Cek label rak", (12, 10, 8), (12, 11), (12, 11, 15)),
         ("Hitung stok panel kontrol", (12, 14, 8), (12, 16), (12, 16, 9)), ("Siapkan area barang masuk", (12, 17, 8), (12, 18), (12, 18, 14)),
         ("Hitung stok AC akhir tahun", (12, 18, 8), (12, 22), None), ("Laporan barang lambat bergerak", (12, 22, 8), (12, 29), None)]
gudang = env.ref(f"{M}.pemasok_komponen")
for ringkas, dibuat, tenggat, selesai in TUGAS:
    with pukul(*dibuat):
        a = sebagai("wulan", "mail.activity").create({"res_model_id": env["ir.model"]._get_id("res.partner"), "res_id": gudang.id, "summary": ringkas, "user_id": orang["wulan"].id,
                                                      "date_deadline": datetime(2026, *tenggat).date(), "activity_type_id": env.ref("mail.mail_activity_data_todo").id})
    if selesai:
        with pukul(*selesai):
            a.action_done()

# --- Persetujuan: Fajar meminta, Ratna memutuskan ------------------------------------------------------------------
kategori = env["clickerp.approval.category"].search([("name", "=", "Pengadaan")], limit=1)
if orang["ratna"] not in kategori.approver_ids.user_id:
    kategori.write({"approver_ids": [(0, 0, {"user_id": orang["ratna"].id, "required": True})]})
MINTA = [("Selang refrigeran baru", 850_000, (11, 5, 9), (11, 5, 14)), ("Sepatu keselamatan", 1_200_000, (11, 19, 10), (11, 20, 11)), ("Tangga lipat 3 meter", 1_750_000, (12, 2, 9), (12, 4, 10)),
         ("Manifold gauge digital", 2_400_000, (12, 9, 9), (12, 9, 15)), ("Bor beton cadangan", 1_600_000, (12, 16, 10), (12, 18, 9)), ("Pompa vakum cadangan", 3_500_000, (12, 22, 9), None)]
for judul, nilai, minta, putus in MINTA:
    with pukul(*minta):
        r = sebagai("fajar", "clickerp.approval.request").create({"name": judul, "category_id": kategori.id, "request_owner_id": orang["fajar"].id, "quantity": 1, "amount": nilai, "reason": "Untuk pekerjaan pemasangan dan perawatan."})
        r.action_confirm()
    if putus:
        with pukul(*putus):
            r.with_user(orang["ratna"]).action_approve()

env.flush_all()
Periode = env["clickerp.kpi.period"].sudo()
with pukul(11, 30, 18):
    Periode._current(env.company)
Periode._cron_aggregate()  # sama dengan yang berjalan sendiri tiap jam
env.cr.commit()
antre = env["clickerp.domain.event"].search([("code", "=like", "work.%"), ("state", "!=", "done")])
print("peristiwa tertunda:", len(antre), set(antre.mapped("state")))
print("proses:", {p.name: env["clickerp.sla.instance"].search_count([("process_id", "=", p.id)]) for p in env["clickerp.work.process"].search([])})
for s in env["clickerp.kpi.snapshot"].search([("scope", "=", "employee"), ("sample", ">", 0)]):
    print(s.period_id.name, s.employee_id.name, s.sample, s.late_count, *(s._value(x) and round(s._value(x)) for x in ("speed", "throughput", "quality", "composite")), s.primary_classification)

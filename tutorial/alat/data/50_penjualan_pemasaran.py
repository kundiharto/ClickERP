"""Data tambahan untuk bab penjualan, Produk Intelijen, dan pemasaran. Aman diulang.
Dijalankan setelah 10_perusahaan.py. Semua nama dan alamat rekaan."""
from odoo import fields

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True, mail_create_nosubscribe=True))


def simpan(kunci, model, nilai):
    """Buat atau perbarui rekaman dengan kunci tetap."""
    rec = env.ref(f"{M}.{kunci}", raise_if_not_found=False)
    if rec:
        rec.write(nilai)
        return rec
    rec = env[model].create(nilai)
    env["ir.model.data"].create({"module": M, "name": kunci, "model": model, "res_id": rec.id, "noupdate": True})
    return rec


# Bab Langganan: jasa yang ditagih berulang.
simpan("paket_servis", "product.template", {
    "name": "Paket Servis AC Tahunan", "default_code": "SVC-AC-TH", "categ_id": env.ref(f"{M}.kat_jasa").id, "type": "service",
    "list_price": 600_000, "sale_ok": True, "purchase_ok": False, "invoice_policy": "order", "clickerp_recurring": True,
})

# Bab Sourcing: dua calon barang dari dua pemasok, harga pemasoknya sudah diperiksa Bayu.
kering = simpan("pemasok_kering", "res.partner", {
    "name": "PT Udara Kering Sentosa", "is_company": True, "street": "Jl. Contoh Industri No. 14", "city": "Tangerang",
    "country_id": env.ref("base.id").id, "phone": "+62 21 5550 0614", "email": "sales@udarakering.example.com", "supplier_rank": 1})
bayu = env.ref(f"{M}.user_bayu")
hari_ini = fields.Date.context_today(env.user)
for kunci, nama, kode, pemasok, harga, kirim, garansi in (
        ("dh20", "Dehumidifier DH-20", "DH-20", env.ref(f"{M}.pemasok_komponen"), 2_600_000, 21, 6),
        ("kr20", "Dehumidifier KR-20", "KR-20", kering, 2_900_000, 5, 12)):
    calon = simpan(kunci, "product.template", {
        "name": nama, "default_code": kode, "categ_id": env.ref(f"{M}.kat_dagang").id, "type": "consu", "is_storable": True,
        "description_sale": "Pengering udara 20 liter per hari, listrik 220 volt."})
    if not env.ref(f"{M}.{kunci}_kutipan", raise_if_not_found=False):
        kutipan = env["pi.supplier.quotation"].with_user(bayu).create({
            "partner_id": pemasok.id, "supplier_reference": f"PH-{kode}", "currency_id": env.company.currency_id.id,
            "valid_from_date": hari_ini, "valid_until_date": fields.Date.add(hari_ini, days=60),
            "line_ids": [(0, 0, {"product_tmpl_id": calon.id, "min_qty": 1, "unit_price": harga, "lead_time_days": kirim,
                                 "warranty_months": garansi, "description_supplier": nama})]})
        kutipan.action_verify()
        env["ir.model.data"].create({"module": M, "name": f"{kunci}_kutipan", "model": kutipan._name, "res_id": kutipan.id, "noupdate": True})

# Bab Inquiry dan Analitik: tiga permintaan lama untuk barang yang belum dijual. Nomornya sendiri supaya urutan INQ tidak bergeser,
# dan tanpa peluang supaya papan CRM tetap seperti di studi kasus.
apotek = simpan("apotek", "res.partner", {
    "name": "Apotek Sehat Keluarga", "is_company": True, "street": "Jl. Contoh Farmasi No. 5", "city": "Bandung",
    "country_id": env.ref("base.id").id, "phone": "+62 22 5550 0505", "email": "admin@apoteksehat.example.com"})
arsip = simpan("arsip", "res.partner", {
    "name": "Studio Arsip Lestari", "is_company": True, "street": "Jl. Contoh Pustaka No. 9", "city": "Bandung",
    "country_id": env.ref("base.id").id, "phone": "+62 22 5550 0909", "email": "halo@arsiplestari.example.com"})
peluang = env["crm.lead"].with_context(active_test=False).search([], limit=1)
for i, (pelanggan, jumlah, hari) in enumerate(((apotek, 2, 75), (arsip, 1, 45), (apotek, 1, 20)), 1):
    if peluang and not env.ref(f"{M}.permintaan_lama_{i}", raise_if_not_found=False):
        lama = simpan(f"permintaan_lama_{i}", "pi.inquiry", {
            "name": f"INQ-LAMA-{i}", "origin": "customer", "lead_id": peluang.id, "partner_id": pelanggan.id, "owner_id": env.ref(f"{M}.user_dimas").id,
            "line_ids": [(0, 0, {"name": "Pengering Udara Ruangan", "qty": jumlah, "match_status": "unmatched"})]})
        env.flush_all()
        waktu = fields.Datetime.subtract(fields.Datetime.now(), days=hari)
        env.cr.execute("update pi_inquiry set lead_id = null, create_date = %s, state = 'cancelled' where id = %s", (waktu, lama.id))
        env.cr.execute("update pi_inquiry_line set create_date = %s where inquiry_id = %s", (waktu, lama.id))
        env.invalidate_all()

# Bab Email dan SMS marketing: satu daftar penerima yang sudah setuju menerima kabar.
milis = simpan("milis_pelanggan", "mailing.list", {"name": "Pelanggan Bandung Raya", "is_public": False})
for kunci, orang, usaha, surel, nomor in (
        ("klinik", "Laras Anggraini", "PT Klinik Sehat Bersama", "laras@kliniksehat.example.com", "+62 812 0000 0208"),
        ("kafe", "Pemilik Kopi Sudut", "CV Kopi Sudut Kota", "pemilik@kopisudut.example.com", "+62 812 0000 0303"),
        ("apotek", "Admin Apotek", "Apotek Sehat Keluarga", "admin@apoteksehat.example.com", "+62 812 0000 0505")):
    simpan(f"milis_{kunci}", "mailing.contact", {
        "name": orang, "company_name": usaha, "email": surel, "list_ids": [(6, 0, milis.ids)],
        **({"mobile": nomor} if "mobile" in env["mailing.contact"]._fields else {})})

env.cr.commit()
print("Data penjualan dan pemasaran siap")

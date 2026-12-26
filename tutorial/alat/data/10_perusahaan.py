"""Perusahaan contoh PT Sejuk Karya Nusantara: orang, pelanggan, pemasok, dan produk.
Aman diulang: data yang sudah ada diperbarui, bukan digandakan.
Semua nama, nomor, dan alamat email rekaan (example.com memang disediakan untuk contoh)."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Skrip ini mengganti kata sandi pengguna. Hanya untuk database yang namanya memuat 'tutorial'.")

MODUL = "clickerp_tutorial"
SANDI = open("/tutorial/.sandi-latihan").read().strip()  # acak, dibuat server_uji.sh, tidak masuk git
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True, no_reset_password=True, mail_create_nosubscribe=True))


def simpan(kunci, model, nilai):
    """Buat atau perbarui rekaman dengan kunci tetap."""
    rec = env.ref(f"{MODUL}.{kunci}", raise_if_not_found=False)
    if rec:
        rec.write(nilai)
        return rec
    rec = env[model].create(nilai)
    env["ir.model.data"].create({"module": MODUL, "name": kunci, "model": model, "res_id": rec.id, "noupdate": True})
    return rec


idn = env.ref("base.id")
jabar = env["res.country.state"].search([("country_id", "=", idn.id), ("name", "ilike", "Jawa Barat")], limit=1)
wib = "Asia/Jakarta"

env.company.write({
    "street": "Jl. Contoh Industri No. 12", "city": "Bandung", "state_id": jabar.id, "zip": "40212",
    "phone": "+62 22 5550 0112", "email": "halo@sejukkarya.example.com", "website": "https://sejukkarya.example.com",
})
env.company.partner_id.tz = wib
env.ref("base.user_admin").write({"tz": wib, "email": "admin@sejukkarya.example.com", "login": "admin@sejukkarya.example.com", "password": SANDI, "tour_enabled": False})

# --- Orang ---------------------------------------------------------------------------------------------------------
ORANG = [
    ("ratna", "Ratna Wijaya", "Direktur", "Manajemen", ["role_admin"]),
    ("dimas", "Dimas Prakoso", "Staf Penjualan", "Penjualan", ["role_sales"]),
    ("bayu", "Bayu Santoso", "Staf Pembelian", "Pembelian & Gudang", ["role_supply"]),
    ("wulan", "Wulan Handayani", "Staf Gudang", "Pembelian & Gudang", ["role_warehouse"]),
    ("agus", "Agus Setiawan", "Supervisor Produksi", "Produksi", ["role_production"]),
    ("maya", "Maya Puspita", "Akuntan", "Keuangan", ["role_accountant"]),
    ("nina", "Nina Kartika", "Kepala SDM", "SDM", ["role_hr_manager"]),
    ("fajar", "Fajar Nugroho", "Teknisi & Layanan", "Layanan", ["role_service"]),
]
orang = {}
for kunci, nama, jabatan, bagian, peran in ORANG:
    dept = simpan("dept_" + "".join(c for c in bagian.lower() if c.isalpha()), "hr.department", {"name": bagian})
    user = simpan(f"user_{kunci}", "res.users", {
        "name": nama, "login": f"{kunci}@sejukkarya.example.com", "email": f"{kunci}@sejukkarya.example.com",
        "lang": "id_ID", "tz": wib,
    })
    user.write({"password": SANDI, "group_ids": [(4, env.ref(f"clickerp_roles.{p}").id) for p in peran]})
    simpan(f"emp_{kunci}", "hr.employee", {
        "name": nama, "user_id": user.id, "department_id": dept.id, "job_title": jabatan, "work_email": user.email, "tz": wib,
    })
    orang[kunci] = user
# Tidak ada paket peran yang memuat kedua hak ini, jadi diberikan langsung kepada orangnya.
orang["fajar"].write({"group_ids": [(4, env.ref("clickerp_pi_core.group_pi_technical").id)]})
orang["ratna"].write({"group_ids": [(4, env.ref("clickerp_pi_pricing.group_discount_approver").id)]})

# --- Pelanggan dan pemasok -----------------------------------------------------------------------------------------
def mitra(kunci, nama, kota, jalan, telepon, surel, **lain):
    return simpan(kunci, "res.partner", {
        "name": nama, "street": jalan, "city": kota, "state_id": jabar.id, "country_id": idn.id,
        "phone": telepon, "email": surel, "lang": "id_ID", **lain,
    })

tempo30 = env["account.payment.term"].search([("name", "=", "30 Hari")], limit=1)
klinik = mitra("klinik", "PT Klinik Sehat Bersama", "Bandung", "Jl. Contoh Kesehatan No. 8", "+62 22 5550 0208",
               "pengadaan@kliniksehat.example.com", user_id=orang["dimas"].id, property_payment_term_id=tempo30.id)
simpan("klinik_pic", "res.partner", {
    "name": "Laras Anggraini", "parent_id": klinik.id, "function": "Kepala Pengadaan", "lang": "id_ID",
    "email": "laras@kliniksehat.example.com", "phone": "+62 812 0000 0208", "type": "contact",
})
mitra("kafe", "CV Kopi Sudut Kota", "Cimahi", "Jl. Contoh Kuliner No. 3", "+62 22 5550 0303",
      "pemilik@kopisudut.example.com", user_id=orang["dimas"].id)
ac = mitra("pemasok_ac", "PT Dingin Makmur Distribusi", "Bekasi", "Jl. Contoh Gudang No. 21", "+62 21 5550 0421",
           "sales@dinginmakmur.example.com", property_supplier_payment_term_id=tempo30.id)
komponen = mitra("pemasok_komponen", "CV Komponen Udara Prima", "Karawang", "Jl. Contoh Pabrik No. 5", "+62 267 5550 055",
                 "order@komponenudara.example.com", property_supplier_payment_term_id=tempo30.id)

# --- Produk --------------------------------------------------------------------------------------------------------
kat_jual = simpan("kat_dagang", "product.category", {"name": "Barang Dagang"})
kat_jadi = simpan("kat_jadi", "product.category", {"name": "Barang Jadi"})
kat_bahan = simpan("kat_bahan", "product.category", {"name": "Bahan & Komponen"})
kat_jasa = simpan("kat_jasa", "product.category", {"name": "Jasa"})


def barang(kunci, nama, kode, barcode, kat, jual, modal, *, dijual=True, dibeli=False, pemasok=None):
    tmpl = simpan(kunci, "product.template", {
        "name": nama, "default_code": kode, "barcode": barcode, "categ_id": kat.id, "type": "consu", "is_storable": True,
        "list_price": jual, "standard_price": modal, "sale_ok": dijual, "purchase_ok": dibeli,
    })
    if pemasok:
        simpan(f"{kunci}_harga", "product.supplierinfo", {
            "partner_id": pemasok.id, "product_tmpl_id": tmpl.id, "price": modal, "min_qty": 1, "delay": 3})
    return tmpl


barang("ac", "AC Split 1 PK", "AC-1PK", "2000000000015", kat_jual, 4_000_000, 3_200_000, dibeli=True, pemasok=ac)
barang("sk200", "Pembersih Udara SK-200", "SK-200", "2000000000022", kat_jadi, 2_500_000, 1_350_000)
barang("filter", "Filter HEPA SK-200", "FLT-HEPA", "2000000000039", kat_bahan, 450_000, 300_000, dibeli=True, pemasok=komponen)
barang("rangka", "Rangka SK-200", "RGK-200", "2000000000046", kat_bahan, 0, 450_000, dijual=False, dibeli=True, pemasok=komponen)
barang("kipas", "Kipas 12 Inci", "KPS-12", "2000000000053", kat_bahan, 0, 350_000, dijual=False, dibeli=True, pemasok=komponen)
barang("panel", "Panel Kontrol SK-200", "PNL-200", "2000000000060", kat_bahan, 0, 250_000, dijual=False, dibeli=True, pemasok=komponen)
simpan("jasa_pasang", "product.template", {
    "name": "Jasa Pemasangan AC", "default_code": "JS-PASANG", "categ_id": kat_jasa.id, "type": "service",
    "list_price": 250_000, "sale_ok": True, "purchase_ok": False, "invoice_policy": "order",
})

# --- Pengaturan: kolom diskon di baris penawaran --------------------------------------------------------------------
if not env.ref("base.group_user") in env.ref("sale.group_discount_per_so_line").implied_by_ids:
    env["res.config.settings"].create({"group_discount_per_so_line": True}).execute()

# PDF dibuat di dalam kontainer, yang mengenal server di port 8069 (bukan port yang dibuka di komputer).
env["ir.config_parameter"].set_str("report.url", "http://localhost:8069")

env.cr.commit()
print("Selesai:", env["res.users"].search_count([("share", "=", False)]), "pengguna,",
      env["product.template"].search_count([]), "produk,", "jabar:", jabar.name)

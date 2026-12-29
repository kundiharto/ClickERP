"""Keadaan layar untuk gambar Pusat Panduan: kirim langsung, kartu garansi, pinjaman demo, dan proyek pasar. Aman diulang.
Dijalankan sesudah 70_panduan_jual.py, pada salinan titik simpan yang sama. Semua nama rekaan."""
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True, no_reset_password=True,
                       skip_dedupe_check=True, skip_duplicate_check=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
hari = env.company._clickerp_local_day()
dimas, ratna, bayu, wulan = (R(f"user_{n}") for n in ("dimas", "ratna", "bayu", "wulan"))
gudang = env["stock.warehouse"].search([("company_id", "=", env.company.id)], limit=1).lot_stock_id
indonesia = env.ref("base.id").id


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def pelanggan(kunci, nama, jalan, kota, **lain):
    return simpan(kunci, "res.partner", {"name": nama, "is_company": True, "street": jalan, "city": kota, "country_id": indonesia, "customer_rank": 1, "user_id": dimas.id, **lain})


def alat(kunci, nama, kode, harga, **lain):
    return simpan(kunci, "product.product", {"name": nama, "default_code": kode, "type": "consu", "is_storable": True, "tracking": "serial", "list_price": harga, "categ_id": R("kat_dagang").id,
                                             "quote_warranty_months": 12, **lain})


def pesanan(kunci, partner, barang, jumlah, **baris):
    return simpan(kunci, "sale.order", {"partner_id": partner.id, "user_id": dimas.id, "order_line": [(0, 0, {"product_id": barang.id, "product_uom_qty": jumlah, **baris})]})


def tanpa_konfirmasi_order(kerja):
    """Pesanan contoh ini langsung jadi; persetujuan pelanggannya bukan bagian yang digambar."""
    kendali = env["clickerp.sale.control"].browse(env["clickerp.sale.control"].action_open_current()["res_id"]).sudo()
    semula = kendali.confirm_mode
    kendali.confirm_mode = "off"
    kerja()
    kendali.confirm_mode = semula


def kirim_langsung():
    klinik = pelanggan("g_klinik_timur", "PT Medika Timur Nusantara", "Jl. Contoh Pelabuhan No. 17", "Makassar", email="gudang@medikatimur.example.com", phone="+62 411 5550 117")
    pendingin = alat("g_chiller", "Pendingin Ruang Bersih 10 PK", "PRB-10", 96_000_000,
                     seller_ids=[(0, 0, {"partner_id": R("pemasok_ac").id, "price": 71_000_000, "delay": 14})])
    tawar = pesanan("g_langsung", klinik, pendingin, 2)
    tawar.order_line.direct_ship = False    # yang dipotret tombolnya, sebelum diklik

    def jadi():
        jual = pesanan("g_langsung_jadi", klinik, pendingin, 1)
        if jual.state in ("draft", "sent"):
            jual.order_line.direct_ship = True
            jual.action_confirm()
        beli = jual.order_line.purchase_line_ids.order_id
        if beli.state in ("draft", "sent"):
            beli.button_confirm()
        if not ada("g_langsung_po"):
            tandai("g_langsung_po", beli)
        print("KIRIM LANGSUNG", jual.name, jual.state, beli.name, beli.state, beli.direct_open)
    tanpa_konfirmasi_order(jadi)


def garansi():
    jasa = simpan("g_jasa_garansi", "product.product", {"name": "Perpanjangan Garansi 12 Bulan", "default_code": "JS-GRS", "type": "service", "list_price": 1_250_000, "invoice_policy": "order"})
    env["clickerp.warranty.policy"]._for(env.company).write({"extension_product_id": jasa.id, "track": "all", "remind_min": 0})
    rumah, penghitung = R("g_klinik_baru"), alat("g_partikel", "Penghitung Partikel Udara PU-100", "PU-100", 28_500_000)

    def jadi():
        for n, lalu in (("1", 350), ("2", 344), ("3", 120)):
            if ada(f"g_garansi_{n}"):
                continue
            nomor = env["stock.lot"].create({"name": f"PU100-26-00{n}1", "product_id": penghitung.id})
            env["stock.quant"]._update_available_quantity(penghitung, gudang, 1, lot_id=nomor)
            jual = pesanan(f"g_garansi_{n}", rumah, penghitung, 1, price_unit=28_500_000)
            jual.action_confirm()
            kirim = jual.picking_ids
            kirim.action_assign()
            kirim.move_ids.move_line_ids.lot_id = nomor
            kirim.move_ids.picked = True
            kirim.with_context(skip_backorder=True).button_validate()
            saat = f"{hari - timedelta(lalu)} 03:00:00"
            kirim.move_ids.move_line_ids.date = saat
            env.flush_all()
            env.cr.execute("UPDATE stock_picking SET date_done = %s WHERE id = %s", (saat, kirim.id))
            env.cr.execute("UPDATE sale_order SET date_order = %s::timestamp - interval '5 days' WHERE id = %s", (saat, jual.id))
            env.invalidate_all()
    tanpa_konfirmasi_order(jadi)
    env["clickerp.customer.unit"]._sync_deliveries(env.company)
    unit = env["clickerp.customer.unit"].search([("product_id", "=", penghitung.id)], order="warranty_end")
    print("GARANSI", [(u.serial, str(u.warranty_end), u.warranty_state, u.warranty_source) for u in unit])
    if not ada("g_kartu"):
        tandai("g_kartu", unit[0])


def pinjaman():
    penghitung = alat("g_termal", "Kamera Termal KT-320", "KT-320", 42_000_000)
    if ada("g_pinjam"):
        return
    nomor = env["stock.lot"].create({"name": "KT320-DEMO-01", "product_id": penghitung.id})
    env["stock.quant"]._update_available_quantity(penghitung, gudang, 1, lot_id=nomor)
    pinjam = tandai("g_pinjam", env["clickerp.demo.loan"].with_user(dimas).create({
        "partner_id": R("g_kontraktor").id, "note": "Uji coba mencari kebocoran saluran udara di proyek Bekasi", "line_ids": [(0, 0, {"product_id": penghitung.id, "lot_id": nomor.id})]}))
    pinjam.action_prepare()
    keluar = pinjam.sudo().picking_ids
    keluar.move_ids.picked = True
    keluar.with_context(skip_backorder=True).button_validate()
    print("PINJAMAN", pinjam.name, pinjam.state)


def proyek():
    rsud = pelanggan("g_rsud", "RSUD Contoh Harapan", "Jl. Contoh Sehat No. 5", "Cirebon", user_id=False)
    pemenang = pelanggan("g_pemenang", "PT Karya Contoh Mandiri", "Jl. Contoh Niaga No. 40", "Bandung", user_id=False)
    intan = ada("user_intan") or tandai("user_intan", env["res.users"].create({"name": "Intan Permata", "login": "intan@sejukkarya.example.com", "email": "intan@sejukkarya.example.com", "lang": "id_ID",
                                                                              "tz": "Asia/Jakarta", "group_ids": [(6, 0, dimas.group_ids.ids)]}))
    Proyek = env["clickerp.market.project"].with_user(dimas)
    bukti = lambda jenis, nama, lalu, **lain: (0, 0, {"kind": jenis, "name": nama, "date": hari - timedelta(lalu), **lain})
    if not ada("g_proyek_baru"):
        tandai("g_proyek_baru", Proyek.create({
            "name": "Ruang Isolasi Klinik Contoh Sejahtera", "segment": "b2b", "end_user_id": R("klinik").id, "city": "Bandung", "need": "4 pendingin ruang bersih dan 6 penghitung partikel udara",
            "value": 520_000_000, "evidence_ids": [bukti("meeting", "Rapat kebutuhan dengan kepala sarana", 12), bukti("need", "Daftar kebutuhan alat yang diminta klinik", 5)]}))
    if not ada("g_proyek"):
        sudah = tandai("g_proyek", Proyek.create({
            "name": "Alat Ruang Operasi RSUD Contoh Harapan", "segment": "b2g", "end_user_id": rsud.id, "city": "Cirebon", "need": "pendingin ruang bersih, penghitung partikel udara, kamera termal",
            "value": 1_850_000_000, "tender_system": "Portal pengadaan contoh", "evidence_ids": [bukti("notice", "Rencana pengadaan diumumkan", 30, source_class="public", link="https://contoh.example.com/rup/2026")]}))
        sudah.action_submit()
        sudah.with_user(ratna).action_verify()
        print("PROYEK", sudah.code, sudah.stage, sudah.verify_state)
    if not ada("g_inquiry_proyek"):
        tanya = tandai("g_inquiry_proyek", env["pi.inquiry"].with_user(intan).create({
            "origin": "customer", "partner_id": pemenang.id, "owner_id": intan.id, "note": "Kami pemenang pengadaan di RSUD Contoh Harapan, butuh pendingin ruang bersih dan penghitung partikel udara.",
            "line_ids": [(0, 0, {"name": "Pendingin ruang bersih 10 PK", "qty": 4}), (0, 0, {"name": "Penghitung partikel udara", "qty": 6})]}))
        env.flush_all()
    tanya = R("g_inquiry_proyek").with_user(intan)
    print("INQUIRY", tanya.name, tanya.market_note)


for kerja in (kirim_langsung, garansi, pinjaman, proyek):
    try:
        with env.cr.savepoint():
            kerja()
    except Exception as galat:
        print("LEWAT", kerja.__name__, type(galat).__name__, str(galat)[:300])
env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = ada(kunci)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

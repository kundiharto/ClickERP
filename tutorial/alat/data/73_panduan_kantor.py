"""Keadaan layar untuk gambar Pusat Panduan: Finance, Pembelian, Gudang, Mutu, dan Produksi. Aman diulang.
Dijalankan sesudah 70_panduan_jual.py, pada salinan titik simpan yang sama. Semua nama rekaan."""
import base64
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
hari = env.company._clickerp_local_day()
rp, dolar = env.company.currency_id, env.ref("base.USD")
maya, bayu, wulan, agus, dimas = (R(f"user_{n}") for n in ("maya", "bayu", "wulan", "agus", "dimas"))
bank, laci, beli_j = (env["account.journal"].search([("code", "=", k)], limit=1) for k in ("BNK1", "CSH1", "TAGIHAN"))
akun = lambda jenis: env["account.account"].search([("account_type", "=", jenis)], limit=1)
varian = lambda kunci: R(kunci).product_variant_id
jam = lambda n, pukul="03:00:00": f"{hari + timedelta(n)} {pukul}"


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def tagihan(kunci, pemasok, nomor, jumlah, hari_lalu=3, terbit=True, **lain):
    move = simpan(kunci, "account.move", {"move_type": "in_invoice", "partner_id": pemasok.id, "ref": nomor, "invoice_date": hari - timedelta(hari_lalu), "date": hari - timedelta(hari_lalu),
                                          "invoice_line_ids": [(0, 0, {"name": "Suku cadang pendingin", "quantity": 1, "price_unit": jumlah, "tax_ids": [(5,)]})], **lain})
    if terbit and move.state == "draft":
        move.action_post()
    return move


def kas_kecil():
    laci.write({"name": "Kas Kecil Kantor", "petty_limit": 2_000_000})
    if ada("g_kas_1"):
        return
    beban = akun("expense")
    for n, (untuk, jumlah, lalu) in enumerate((("Isi laci dari bank", 2_000_000, 6), ("Bensin antar barang", -150_000, 4), ("Materai dan fotokopi", -45_000, 3), ("Galon air minum", -60_000, 1)), 1):
        garis = tandai(f"g_kas_{n}", env["account.bank.statement.line"].create({"journal_id": laci.id, "date": hari - timedelta(lalu), "payment_ref": untuk, "amount": jumlah}))
        if jumlah < 0:
            garis.move_id.line_ids.filtered(lambda l: l.account_id == laci.suspense_account_id).account_id = beban


def pemungut():
    dinas = simpan("g_dinas", "res.partner", {"name": "Dinas Kesehatan Kota Contoh", "is_company": True, "street": "Jl. Contoh Balai Kota No. 1", "city": "Bandung", "country_id": env.ref("base.id").id,
                                              "email": "keuangan@dinkes.example.com", "customer_rank": 1})
    posisi = env["account.fiscal.position"].search([("name", "ilike", "Pemungut")], limit=1)
    dinas.property_account_position_id = posisi
    simpan("g_faktur_dinas", "account.move", {"move_type": "out_invoice", "partner_id": dinas.id, "invoice_date": hari, "invoice_user_id": dimas.id,
                                              "invoice_line_ids": [(0, 0, {"product_id": varian("ac").id, "quantity": 5, "price_unit": 4_000_000})]})


def tagihan_ganda():
    tagihan("g_tagihan_asli", R("pemasok_komponen"), "INV-2026-0881", 3_750_000)
    tagihan("g_tagihan_ganda", R("pemasok_komponen"), "INV-2026-0881", 3_750_000, terbit=False)


def dp_pemasok():
    tagihan("g_dp_akhir", R("pemasok_ac"), "FKT/1290", 25_600_000, 1, terbit=False)
    bayar = ada("g_dp_bayar") or tandai("g_dp_bayar", env["account.payment"].create({"payment_type": "outbound", "partner_type": "supplier", "partner_id": R("pemasok_ac").id, "amount": 7_500_000,
                                                                                  "journal_id": bank.id, "memo": "DP P00004", "date": hari - timedelta(8)}))
    if bayar.state == "draft":
        bayar.action_post()
    if R("g_dp_akhir").state == "draft":
        R("g_dp_akhir").action_post()


def dibaca_otomatis():
    draf = simpan("g_baca", "account.move", {"move_type": "in_invoice"})
    if not draf.message_main_attachment_id:
        isi = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 420 595]/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>>>endobj 5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj 4 0 obj<</Length 330>>stream\nBT /F 18 Tf 40 530 Td (FAKTUR) Tj /F 11 Tf 0 -34 Td (CV Komponen Contoh) Tj 0 -20 Td (Nomor: INV-2026-0902) Tj 0 -20 Td (Tanggal: 28/12/2026) Tj 0 -20 Td (Jatuh tempo: 27/01/2027) Tj 0 -40 Td (Kipas motor 10 x 185.000   1.850.000) Tj 0 -20 Td (Total   Rp 1.850.000) Tj ET\nendstream endobj\ntrailer<</Root 1 0 R>>"
        lampiran = env["ir.attachment"].create({"name": "INV-2026-0902.pdf", "raw": isi, "mimetype": "application/pdf", "res_model": "account.move", "res_id": draf.id})
        draf.message_main_attachment_id = lampiran


def rekening_dolar():
    dolar.active = True
    for lalu, kurs in ((20, 15_900), (0, 16_250)):
        if not env["res.currency.rate"].search([("currency_id", "=", dolar.id), ("name", "=", hari - timedelta(lalu)), ("company_id", "=", env.company.id)]):
            env["res.currency.rate"].create({"currency_id": dolar.id, "name": hari - timedelta(lalu), "inverse_company_rate": kurs, "company_id": env.company.id})
    luar = simpan("g_pemasok_luar", "res.partner", {"name": "Northwind Cooling Ltd", "is_company": True, "country_id": env.ref("base.sg").id, "supplier_rank": 1, "email": "sales@northwind.example.com"})
    jurnal = simpan("g_bank_dolar", "account.journal", {"name": "Bank Dolar", "type": "bank", "code": "BUSD", "currency_id": dolar.id})
    tagihan("g_tagihan_dolar", luar, "NW-5521", 1200, 18, currency_id=dolar.id)
    simpan("g_mutasi_dolar", "account.bank.statement.line", {"journal_id": jurnal.id, "date": hari, "payment_ref": "TRF NORTHWIND NW-5521", "partner_id": luar.id, "amount": -1200})


def mutasi_ganda():
    for n, (ket, jumlah, lalu) in enumerate((("TRF KLINIK SEHAT BERSAMA", 8_325_000, 5), ("TRF KLINIK SEHAT BERSAMA", 8_325_000, 5), ("BIAYA ADMIN", -15_000, 4), ("BIAYA ADMIN", -15_000, 4), ("SETORAN TUNAI", 1_200_000, 2)), 1):
        simpan(f"g_mutasi_{n}", "account.bank.statement.line", {"journal_id": bank.id, "date": hari - timedelta(lalu), "payment_ref": ket, "amount": jumlah})


def masa_berlaku():
    for n, (barang, lagi, asal) in enumerate((("sk200", 12, "Sertifikat kalibrasi SK-0147"), ("ac", 25, "Surat dukungan prinsipal 2026"), ("filter", 75, "Sertifikat uji filter LU-33")), 1):
        jenis = dict(env["pi.validity"]._fields["kind"].selection)
        simpan(f"g_berlaku_{n}", "pi.validity", {"kind": next((k for k in jenis if "cert" in k or "doc" in k), next(iter(jenis))), "target_model": "product.template", "target_id": R(barang).id,
                                                "valid_until": jam(lagi), "source": asal, "responsible_id": wulan.id})


def gudang():
    env["res.config.settings"].create({"group_stock_multi_locations": True}).execute()
    wh = env["stock.warehouse"].search([], limit=1)
    rak = simpan("g_rak", "stock.location", {"name": "Rak B-02", "location_id": wh.lot_stock_id.id, "usage": "internal"})
    gerak = lambda kunci, jumlah: (0, 0, {"product_id": varian(kunci).id, "product_uom_qty": jumlah, "location_id": wh.lot_stock_id.id, "location_dest_id": rak.id})
    pindah = simpan("g_pindah", "stock.picking", {"picking_type_id": wh.int_type_id.id, "location_id": wh.lot_stock_id.id, "location_dest_id": rak.id, "user_id": bayu.id, "move_ids": [gerak("filter", 6)]})
    if pindah.state == "draft":
        pindah.action_confirm()


def unit_berseri():
    """Alat bernomor seri: diterima 5 unit yang harus diukur, dan satu yang sudah sampai di pelanggan."""
    termo = simpan("g_termo_seri", "product.template", {"name": "Termometer Ruang TR-10", "default_code": "TR-10", "categ_id": R("kat_dagang").id, "type": "consu", "is_storable": True, "tracking": "serial", "list_price": 950_000})
    wh = env["stock.warehouse"].search([], limit=1)
    pemasok, luar = env.ref("stock.stock_location_suppliers"), env.ref("stock.stock_location_customers")
    simpan("g_titik", "clickerp.quality.point", {"title": "Ukur suhu pada 25 °C", "product_ids": [(6, 0, termo.product_variant_id.ids)], "picking_type_ids": [(6, 0, wh.in_type_id.ids)], "test_type": "measure",
                                                 "norm": 25, "tolerance_min": 24.5, "tolerance_max": 25.5, "unit": "°C", "user_id": agus.id, "check_scope": "unit"})
    R("g_titik").check_scope = "unit"
    masuk = lambda jumlah, asal, tujuan, jenis: env["stock.picking"].create({"picking_type_id": jenis.id, "location_id": asal.id, "location_dest_id": tujuan.id, "partner_id": R("pemasok_komponen").id if asal == pemasok else R("klinik").id,
                                                                    "move_ids": [(0, 0, {"product_id": termo.product_variant_id.id, "product_uom_qty": jumlah, "location_id": asal.id, "location_dest_id": tujuan.id})]})
    def isi(picking, nomor):
        picking.action_confirm()
        gerak = picking.move_ids
        gerak.move_line_ids.unlink()
        for s in nomor:
            lot = env["stock.lot"].search([("name", "=", s), ("product_id", "=", gerak.product_id.id)], limit=1) or env["stock.lot"].create({"name": s, "product_id": gerak.product_id.id})
            env["stock.move.line"].create({"move_id": gerak.id, "picking_id": picking.id, "product_id": gerak.product_id.id, "lot_id": lot.id, "quantity": 1, "location_id": gerak.location_id.id, "location_dest_id": gerak.location_dest_id.id})
        gerak.picked = True
        return picking
    if not ada("g_ukur_seri"):
        isi(tandai("g_ukur_seri", masuk(5, pemasok, wh.lot_stock_id, wh.in_type_id)), [f"TR10-26-0{n}" for n in range(51, 56)])
        periksa = env["clickerp.quality.check"].search([("picking_id", "=", R("g_ukur_seri").id)])
        print("PERIKSA", len(periksa), periksa.mapped("serial"))
        for satu, angka in zip(periksa, (25.1, 24.9, 26.2)):
            satu.write({"measure": angka, "measured": True})
    if not ada("g_seri_lacak"):     # satu alat yang riwayatnya lengkap: diterima, lalu dikirim ke pelanggan
        titik = R("g_titik")
        titik.active = False
        order = env["sale.order"].create({"partner_id": R("klinik").id, "user_id": dimas.id, "order_line": [(0, 0, {"product_id": termo.product_variant_id.id, "product_uom_qty": 1})]})
        isi(masuk(1, pemasok, wh.lot_stock_id, wh.in_type_id), ["TR10-25-019"]).with_context(skip_backorder=True)._action_done()
        order.write({"state": "sale"})
        order._action_confirm()
        isi(order.picking_ids[:1], ["TR10-25-019"]).with_context(skip_backorder=True)._action_done()
        tandai("g_seri_lacak", env["stock.lot"].search([("name", "=", "TR10-25-019"), ("product_id", "=", termo.product_variant_id.id)], limit=1))
        titik.active = True


def uang_masuk():
    """Saldo awal bank dan dua piutang, supaya prakiraan arus kasnya wajar: cukup di awal, kurang menjelang akhir bulan."""
    modal = simpan("g_saldo_awal", "account.bank.statement.line", {"journal_id": bank.id, "date": hari - timedelta(25), "payment_ref": "Setoran modal pemilik", "amount": 60_000_000})
    gantung = modal.move_id.line_ids.filtered(lambda l: l.account_id == bank.suspense_account_id)
    if gantung:
        gantung.account_id = env["account.account"].search([("account_type", "=", "equity")], limit=1)
    for n, (pelanggan, jumlah, tempo) in enumerate(((R("klinik"), 30_000_000, 10), (R("kafe"), 12_500_000, 31)), 1):
        faktur = simpan(f"g_piutang_{n}", "account.move", {"move_type": "out_invoice", "partner_id": pelanggan.id, "invoice_date": hari - timedelta(5), "invoice_date_due": hari + timedelta(tempo), "invoice_payment_term_id": False,
                                                          "invoice_user_id": dimas.id, "invoice_line_ids": [(0, 0, {"product_id": varian("ac").id, "quantity": 1, "price_unit": jumlah, "tax_ids": [(5,)]})]})
        if faktur.state == "draft":
            faktur.action_post()


def alat_standar():
    kategori = simpan("g_kat_standar", "maintenance.equipment.category", {"name": "Alat Standar", "needs_calibration": True})
    for n, (nama, seri, lagi) in enumerate((("Termometer Acuan", "STD-T-01", 20), ("Anemometer Acuan", "STD-A-01", -6), ("Higrometer Acuan", "STD-H-01", None)), 1):
        alat = simpan(f"g_standar_{n}", "maintenance.equipment", {"name": nama, "serial_no": seri, "category_id": kategori.id, "technician_user_id": agus.id})
        if lagi is not None:
            simpan(f"g_standar_{n}_jadwal", "maintenance.request", {"name": f"Kalibrasi {nama}", "equipment_id": alat.id, "maintenance_type": "preventive", "schedule_date": jam(lagi), "user_ids": [(6, 0, agus.ids)]})


def alat_pelanggan():
    termo = R("g_termo_seri").product_variant_id
    termo.product_tmpl_id.recal_months = 12
    templat = simpan("g_templat_kal", "clickerp.calibration.template", {"name": "Termometer ruang", "method": "IK-KAL-03", "product_ids": [(6, 0, termo.ids)],
                                                                      "point_ids": [(0, 0, {"name": "Suhu", "unit": "°C", "nominal": n, "tolerance": 0.5}) for n in (15, 25, 35)]})
    for n, (seri, lalu) in enumerate((("TR10-25-011", 350), ("TR10-25-012", 344), ("TR10-25-019", 330)), 1):
        simpan(f"g_unit_{n}", "clickerp.customer.unit", {"partner_id": R("klinik").id, "product_id": termo.id, "serial": seri, "delivered_on": hari - timedelta(lalu), "user_id": dimas.id})
    if not ada("g_hasil_kal"):
        Hasil = env["clickerp.calibration.result"]
        unit = R("g_unit_3")
        hasil = tandai("g_hasil_kal", Hasil.sudo().create([Hasil._vals_for(product=unit.product_id, partner=unit.partner_id, company=unit.company_id, unit=unit)]))
        hasil.write({"technician_id": agus.id, "standard_ids": [(6, 0, R("g_standar_1").ids)], "environment": "23 °C, 55% RH"})
        for titik, angka in zip(hasil.point_ids, (15.1, 25.2, 35.1)):
            titik.write({"reading": angka, "measured": True, "uncertainty": 0.1})


def lebih_dari_pesanan():
    beli = simpan("g_beli_lebih", "purchase.order", {"partner_id": R("pemasok_komponen").id, "user_id": wulan.id, "order_line": [(0, 0, {"product_id": varian("filter").id, "product_qty": 20, "price_unit": 300_000})]})
    if beli.state == "draft":
        beli.button_confirm()
        env["ir.model.data"].search([("module", "=", M), ("name", "=", "g_terima_lebih")]).unlink()
        terima = tandai("g_terima_lebih", beli.picking_ids[:1])
        terima.move_ids.write({"quantity": 24, "picked": True})


def salah_kirim():
    wh = env["stock.warehouse"].search([], limit=1)
    if ada("g_salah_kirim"):
        return
    kirim = tandai("g_salah_kirim", env["stock.picking"].create({"picking_type_id": wh.out_type_id.id, "location_id": wh.lot_stock_id.id, "location_dest_id": env.ref("stock.stock_location_customers").id, "partner_id": R("kafe").id,
                                                                 "origin": "S00003", "move_ids": [(0, 0, {"product_id": varian("filter").id, "product_uom_qty": 2, "location_id": wh.lot_stock_id.id, "location_dest_id": env.ref("stock.stock_location_customers").id})]}))
    kirim.action_confirm()
    kirim.move_ids.write({"quantity": 2, "picked": True})
    kirim.with_context(skip_backorder=True)._action_done()


def biaya_impor():
    env.company.write({"landed_cost_active": True, "landed_cost_since": hari - timedelta(30)})
    beli = simpan("g_beli_impor", "purchase.order", {"partner_id": R("g_pemasok_luar").id, "user_id": wulan.id, "currency_id": dolar.id, "order_line": [(0, 0, {"product_id": varian("sk200").id, "product_qty": 10, "price_unit": 95})]})
    if beli.state == "draft":
        beli.button_confirm()
        terima = tandai("g_terima_impor", beli.picking_ids[:1])
        terima.move_ids.write({"quantity": 10, "picked": True})
        terima.with_context(skip_backorder=True)._action_done()
    terima = R("g_terima_impor")
    biaya = env["stock.landed.cost"].search([("picking_ids", "in", terima.ids)], limit=1) or env["stock.landed.cost"].browse(terima.with_user(wulan).action_landed_cost().get("res_id"))
    if not biaya.cost_lines:
        for n, (nama, jumlah, cara) in enumerate((("Ongkos kirim laut", 4_200_000, "by_weight"), ("Bea masuk", 1_350_000, "by_current_cost_price")), 1):
            jasa = simpan(f"g_jasa_impor_{n}", "product.product", {"name": nama, "type": "service", "landed_cost_ok": True})
            biaya.write({"cost_lines": [(0, 0, {"product_id": jasa.id, "name": nama, "price_unit": jumlah, "split_method": cara})]})


def produksi():
    """Rakitan yang komponennya bernomor seri, sudah dijadwalkan di meja rakit."""
    sensor = simpan("g_sensor", "product.template", {"name": "Sensor Partikel PM2.5", "default_code": "SNS-PM", "categ_id": R("kat_bahan").id, "type": "consu", "is_storable": True, "tracking": "serial"})
    jadi = simpan("g_sk300", "product.template", {"name": "Pembersih Udara SK-300", "default_code": "SK-300", "categ_id": R("kat_jadi").id, "type": "consu", "is_storable": True, "tracking": "serial", "list_price": 3_900_000})
    wh = env["stock.warehouse"].search([], limit=1)
    for n in range(1, 4):
        lot = simpan(f"g_sensor_{n}", "stock.lot", {"name": f"SNS-26-07{n}", "product_id": sensor.product_variant_id.id})
        if not lot.product_qty:
            env["stock.quant"]._update_available_quantity(sensor.product_variant_id, wh.lot_stock_id, 1, lot_id=lot)
    bom = simpan("g_bom", "mrp.bom", {"product_tmpl_id": jadi.id, "product_qty": 1, "bom_line_ids": [(0, 0, {"product_id": sensor.product_variant_id.id, "product_qty": 1}), (0, 0, {"product_id": varian("kipas").id, "product_qty": 1})],
                                      "operation_ids": [(0, 0, {"name": "Rakit SK-300", "workcenter_id": R("meja_rakit").id, "time_cycle_manual": 45})]})
    mo = simpan("g_mo", "mrp.production", {"product_id": jadi.product_variant_id.id, "product_qty": 1, "bom_id": bom.id, "user_id": agus.id})
    if mo.state == "draft":
        mo.action_confirm()
        mo.action_assign()


for nama, kerja in list(globals().items()):
    if nama in ("kas_kecil", "pemungut", "tagihan_ganda", "dp_pemasok", "dibaca_otomatis", "rekening_dolar", "mutasi_ganda", "masa_berlaku", "gudang", "unit_berseri", "uang_masuk", "alat_standar", "alat_pelanggan", "lebih_dari_pesanan", "salah_kirim", "biaya_impor", "produksi"):
        try:
            with env.cr.savepoint():
                kerja()
        except Exception as galat:
            print("LEWAT", nama, type(galat).__name__, str(galat)[:300])
env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = ada(kunci)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

"""Keadaan layar untuk gambar Pusat Panduan: Sales, Sales Proyek, dan Admin Sales. Aman diulang.
Dijalankan pada salinan titik simpan "aplikasi" yang modulnya sudah versi terbaru. Semua nama rekaan."""
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
hari = env.company._clickerp_local_day()


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def simpan(kunci, model, nilai):
    rec = ada(kunci)
    if rec:
        return rec
    rec = env[model].create(nilai)
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def barang(kunci, jumlah, **lain):
    return (0, 0, {"product_id": R(kunci).product_variant_id.id, "product_uom_qty": jumlah, **lain})


dimas, ratna = R("user_dimas"), R("user_ratna")
rumah = simpan("g_klinik_baru", "res.partner", {"name": "PT Graha Medika Nusantara", "is_company": True, "street": "Jl. Contoh Kesehatan No. 21", "city": "Bandung",
                                                "country_id": env.ref("base.id").id, "phone": "+62 22 5550 0721", "email": "pengadaan@grahamedika.example.com", "customer_rank": 1})
kontraktor = simpan("g_kontraktor", "res.partner", {"name": "PT Bangun Cipta Selaras", "is_company": True, "street": "Jl. Contoh Konstruksi No. 8", "city": "Bekasi",
                                                    "country_id": env.ref("base.id").id, "phone": "+62 21 5550 0808", "email": "proyek@bangunselaras.example.com", "customer_rank": 1})
kontan, tempo = env.ref("account.account_payment_term_immediate"), env.ref("account.account_payment_term_30days")

# Kendali Penjualan: termin standar 30 hari dan DP 30%, serta minimum pesanan untuk filter.
kendali = env["clickerp.sale.control"].browse(env["clickerp.sale.control"].action_open_current()["res_id"]).sudo()
kendali.write({"payment_term_id": tempo.id, "dp_percent": 0.3})
R("filter").sale_moq = 10

pesan = lambda kunci, partner, baris, **lain: simpan(kunci, "sale.order", {"partner_id": partner.id, "user_id": dimas.id, "payment_term_id": tempo.id, "prepayment_percent": 0.3, "order_line": baris, **lain})
pesan("g_termin", rumah, [barang("ac", 6), barang("jasa_pasang", 6)], payment_term_id=env.ref("account.account_payment_term_45days").id, prepayment_percent=0.1)
pesan("g_moq", R("kafe"), [barang("filter", 4)])
pesan("g_po_lama", R("klinik"), [barang("sk200", 5)], client_order_ref="PO/KSB/2026/118").write({"state": "sale"})
pesan("g_po_dobel", R("klinik"), [barang("sk200", 5)], client_order_ref="PO/KSB/2026/118")
pesan("g_konfirmasi", rumah, [barang("ac", 3), barang("jasa_pasang", 3)])

# Sewa alat.
ratna.write({"group_ids": [(4, env.ref("clickerp_pi_pricing.group_discount_approver").id)]})  # data dasar yang lama belum menunjuknya
kategori = simpan("g_kat_alat", "maintenance.equipment.category", {"name": "Alat Sewa"})
alat = simpan("g_dehum", "maintenance.equipment", {"name": "Dehumidifier Industri 50 L", "serial_no": "DHI-50-001", "category_id": kategori.id, "rental_ok": True, "rental_day_price": 350_000, "rental_week_price": 2_000_000, "rental_deposit": 1_500_000})
simpan("g_blower", "maintenance.equipment", {"name": "Blower Pengering Lantai", "serial_no": "BLW-02", "category_id": kategori.id, "rental_ok": True, "rental_day_price": 125_000})
if not ada("g_sewa_1"):
    sewa = pesan("g_sewa_1", kontraktor, [])
    env["clickerp.rental.plan"].create({"order_id": sewa.id, "equipment_id": alat.id, "date_out": hari + timedelta(6), "date_back": hari + timedelta(10)}).action_confirm()
    sewa.write({"state": "sale"})
    sewa._action_confirm()
pesan("g_sewa_2", rumah, [])

# Daftar harga baru yang berlaku mulai tanggal tertentu.
simpan("g_harga_baru", "product.pricelist", {"name": "Harga 2027", "item_ids": [(0, 0, {
    "applied_on": "3_global", "compute_price": "markup", "base": "list_price", "price_discount": -5, "price_round": 1000, "date_start": "2027-01-31 17:00:00"})]})


def bagian(nama, kerja):
    """Satu bagian yang gagal tidak membatalkan yang lain."""
    try:
        with env.cr.savepoint():
            kerja()
    except Exception as galat:
        print("LEWAT", nama, type(galat).__name__, str(galat)[:300])


def konfirmasi_order():
    kendali.write({"confirm_mode": "all", "confirm_channel": "message" if "message" in dict(kendali._fields["confirm_channel"].selection) else kendali.confirm_channel, "confirm_handler_ids": [(6, 0, ratna.ids)]})
    order = R("g_konfirmasi")
    if not order._order_confirm_current():
        order.with_user(dimas).action_order_confirm_request()


def delegasi():
    kotak = simpan("g_wa_dimas", "clickerp.wa.inbox", {"name": "Sales Dimas", "omni_inbox_id": 9001, "inbox_type": "sales_user", "owner_user_id": dimas.id})
    simpan("g_delegasi", "clickerp.wa.inbox.permission", {"user_id": ratna.id, "inbox_id": kotak.id, "can_act_as_backup": True, "can_send_from_erp": True,
                                                         "valid_until": f"{hari + timedelta(7)} 10:00:00", "grant_note": "Dimas cuti sampai awal Januari"})


def kemampuan():
    ukur, satuan = env["pi.measurement.parameter"], env["pi.measurement.unit"]
    suhu, celsius = ukur.search([("name_id", "=", "Suhu"), ("is_group", "=", False)], limit=1), satuan.search([("name_id", "=", "derajat Celsius")], limit=1)
    for kunci, nama, kode, bawah, atas, akurasi in (("g_termo_1", "Termometer Inframerah TI-550", "TI-550", -50, 550, 1.5), ("g_termo_2", "Termometer Kontak TK-200", "TK-200", -40, 200, 0.5)):
        barang_ = simpan(kunci, "product.template", {"name": nama, "default_code": kode, "categ_id": R("kat_dagang").id, "type": "consu", "is_storable": True, "list_price": 1_850_000})
        simpan(f"{kunci}_ukur", "pi.product.capability", {"product_tmpl_id": barang_.id, "parameter_id": suhu.id, "unit_id": celsius.id, "range_min": bawah, "range_max": atas, "accuracy_abs": akurasi, "accuracy_unit_id": celsius.id, "is_primary": True})


def cocokkan_po():
    order = pesan("g_po_cocok", R("klinik"), [barang("ac", 4), barang("jasa_pasang", 4)])
    if order.state == "draft":
        order.write({"state": "sent"})


def tiket():
    tim = env["clickerp.helpdesk.team"].search([], limit=1)
    tim.write({"use_rating": True, "use_sla": True})
    tahap = {t.name: t for t in env["clickerp.helpdesk.stage"].with_context(lang="id_ID").search([])}
    fajar = R("user_fajar")
    R("sk200").product_variant_id.quote_warranty_months = 12
    env.ref(f"{M}.g_tiket_garansi", raise_if_not_found=False) and R("g_tiket_garansi").write({"serial": False, "delivered_on": hari - timedelta(95), "warranty_months": 12})
    seri = simpan("g_seri", "stock.lot", {"name": "SK200-26-0147", "product_id": R("sk200").product_variant_id.id})
    simpan("g_tiket_garansi", "clickerp.helpdesk.ticket", {"name": "Pembersih udara mati sendiri", "team_id": tim.id, "partner_id": R("klinik").id, "user_id": fajar.id, 
                                                          "product_id": R("sk200").product_variant_id.id, "delivered_on": hari - timedelta(95), "warranty_months": 12, "description": "<p>Sejak Senin alat mati sendiri setelah sepuluh menit.</p>"})
    for n, (judul, pelanggan, nilai, komentar) in enumerate((("Filter berbunyi kasar", "klinik", "5", "Teknisinya cepat dan ramah."), ("AC lantai dua bocor", "kafe", "1", "Sudah dua kali datang, masih menetes."),
                                                             ("Jadwal servis berkala", "klinik", "5", False), ("Remote tidak berfungsi", "kafe", "3", "Penggantinya agak lama.")), 1):
        t = simpan(f"g_tiket_nilai_{n}", "clickerp.helpdesk.ticket", {"name": judul, "team_id": tim.id, "partner_id": R(pelanggan).id, "user_id": fajar.id})
        t.write({"stage_id": tahap["Selesai"].id, "rating_score": nilai, "rating_comment": komentar, "rating_date": env.cr.now()})
    sla = env["clickerp.helpdesk.sla"]
    simpan("g_sla_1", sla._name, {"name": "Direspons dalam 4 jam", "team_id": tim.id, "stage_id": tahap["Sedang Dikerjakan"].id, "time_hours": 4})
    simpan("g_sla_2", sla._name, {"name": "Selesai dalam 2 hari kerja", "team_id": tim.id, "stage_id": tahap["Selesai"].id, "time_hours": 16})
    # Target hanya menempel pada tiket yang dibuat sesudahnya. Jamnya dimundurkan supaya ada yang berhasil dan ada yang gagal.
    for n, (judul, pelanggan, jam) in enumerate((("Udara tidak dingin", "klinik", 3), ("Suara berdecit", "kafe", 30), ("Minta jadwal servis", "klinik", 1), ("Lampu indikator berkedip", "kafe", 60), ("Pipa berembun", "klinik", 8)), 1):
        if ada(f"g_tiket_sla_{n}"):
            continue
        t = simpan(f"g_tiket_sla_{n}", "clickerp.helpdesk.ticket", {"name": judul, "team_id": tim.id, "partner_id": R(pelanggan).id, "user_id": fajar.id})
        env.flush_all()
        env.cr.execute("UPDATE clickerp_helpdesk_ticket SET create_date = create_date - %s * interval '1 hour' WHERE id = %s", (jam * 3, t.id))
        env.cr.execute("UPDATE clickerp_helpdesk_ticket_sla SET deadline = deadline - %s * interval '1 hour' WHERE ticket_id = %s", (jam * 3, t.id))
        env.invalidate_all()
        t.write({"stage_id": tahap["Sedang Dikerjakan"].id})
        if n != 5:
            t.write({"stage_id": tahap["Selesai"].id})


def peluang():
    """Peluang proyek yang nilai dan tanggalnya sudah ada di penawarannya, tetapi belum di peluangnya."""
    for kunci, nama, pelanggan, baris, hari_lagi in (("g_peluang_1", "Tata udara gedung rawat inap", rumah, [barang("ac", 40), barang("jasa_pasang", 40)], 45),
                                                    ("g_peluang_2", "Pendingin ruang kantor proyek", kontraktor, [barang("ac", 18), barang("jasa_pasang", 18)], 20)):
        lead = simpan(kunci, "crm.lead", {"name": nama, "type": "opportunity", "partner_id": pelanggan.id, "user_id": dimas.id, "expected_revenue": 0})
        order = pesan(f"{kunci}_so", pelanggan, baris, opportunity_id=lead.id, validity_date=hari + timedelta(hari_lagi))
        if order.state == "draft":
            order.write({"state": "sent"})


def pembelian_mundur():
    """Barang untuk pesanan pelanggan yang kedatangannya diundur pemasok."""
    order = pesan("g_mundur", R("klinik"), [barang("ac", 8)], commitment_date=f"{hari + timedelta(9)} 03:00:00")
    if order.state == "draft":
        order.write({"state": "sale"})
        order._action_confirm()
    beli = simpan("g_mundur_po", "purchase.order", {"partner_id": R("pemasok_ac").id, "user_id": R("user_wulan").id, "date_planned": f"{hari + timedelta(5)} 03:00:00",
                                                    "order_line": [(0, 0, {"product_id": R("ac").product_variant_id.id, "product_qty": 8, "price_unit": 3_200_000, "sale_line_id": order.order_line[:1].id, "date_planned": f"{hari + timedelta(5)} 03:00:00"})]})
    if beli.state == "draft":
        beli.button_confirm()
    beli.order_line.write({"date_planned": f"{hari + timedelta(21)} 03:00:00"})


def target():
    lembar = simpan("g_target", "clickerp.sales.target", {"user_id": dimas.id, "year": hari.year, "month": str(hari.month)})
    angka = {"net_sales": 60_000_000, "new_active_customers": 2, "repeat_customers": 3, "win_rate": 40, "cash_collected": 50_000_000}
    for baris in lembar.line_ids.filtered(lambda b: not b.target_value):
        baris.target_value = angka.get(baris.metric_key, 5)


for nama, kerja in {"peluang": peluang, "pembelian_mundur": pembelian_mundur, "target": target, "konfirmasi_order": konfirmasi_order, "delegasi": delegasi, "kemampuan": kemampuan, "cocokkan_po": cocokkan_po, "tiket": tiket}.items():
    bagian(nama, kerja)

# Penawaran yang sudah lama dikirim tetapi belum dijawab, dan pesanan yang barangnya mundur.
env.flush_all()
for kunci, lama in (("g_peluang_1_so", 9), ("g_peluang_2_so", 6)):
    env.cr.execute("UPDATE sale_order SET date_order = now() - %s * interval '1 day', create_date = now() - %s * interval '1 day' WHERE id = %s", (lama, lama, R(kunci).id))
    env.cr.execute("UPDATE clickerp_quotation_version SET sent_at = now() - %s * interval '1 day' WHERE order_id = %s", (lama, R(kunci).id))
    env.cr.execute("UPDATE mail_message SET date = now() - %s * interval '1 day', create_date = now() - %s * interval '1 day' WHERE model = 'sale.order' AND res_id = %s", (lama, lama, R(kunci).id))
env.invalidate_all()
R("g_mundur")._sync_ready_date()
env.cr.commit()
env.cr.execute("UPDATE clickerp_insight_rule SET last_run_at = NULL WHERE code IN ('order_delayed', 'quote_no_reply')")   # dinilai ulang sekarang juga
env.invalidate_all()
env["clickerp.insight.engine"]._cron_run()
# Keduanya menyimpan sendiri di tengah jalan, jadi dijalankan paling akhir.
env["clickerp.sales.report.ready"]._cron_prepare()
env["clickerp.insight"]._cron_refresh_all()
print("REKOMENDASI", [(i.user_id.login, i.title) for i in env["clickerp.insight"].search([("user_id", "in", (dimas | ratna).ids)]) if "title" in i._fields][:20])
env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    print("GAMBAR", kunci, R(kunci).id, R(kunci).display_name)

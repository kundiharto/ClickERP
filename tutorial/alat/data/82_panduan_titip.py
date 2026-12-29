"""Keadaan layar untuk gambar Pusat Panduan: pembagian komisi, titip jual dua arah, profil kontak, jaminan tender, dan klaim garansi berulang. Aman diulang.
Dijalankan sesudah 78_panduan_unit.py, pada salinan titik simpan yang sama. Semua nama rekaan."""
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True, no_reset_password=True,
                       skip_dedupe_check=True, skip_duplicate_check=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
kantor = env.company
hari = kantor._clickerp_local_day()
dimas, ratna, bayu, wulan, maya, fajar, intan = (R(f"user_{n}") for n in ("dimas", "ratna", "bayu", "wulan", "maya", "fajar", "intan"))
wh = env["stock.warehouse"].search([("company_id", "=", kantor.id)], limit=1)
gudang = wh.lot_stock_id
indonesia = env.ref("base.id").id


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def perusahaan(kunci, nama, jalan, kota, **lain):
    return simpan(kunci, "res.partner", {"name": nama, "is_company": True, "street": jalan, "city": kota, "country_id": indonesia, **lain})


def barang(kunci, nama, kode, harga, **lain):
    return simpan(kunci, "product.product", {"name": nama, "default_code": kode, "type": "consu", "is_storable": True, "list_price": harga, "categ_id": R("kat_dagang").id, **lain})


def validasi(transfer, lalu=0):
    """Selesaikan transfernya, lalu mundurkan tanggalnya."""
    transfer = transfer.sudo()
    transfer.move_ids.picked = True
    transfer.with_context(skip_backorder=True).button_validate()
    if transfer.state != "done":
        raise ValueError(f"{transfer.name} masih {transfer.state}")
    if lalu:
        saat = f"{hari - timedelta(lalu)} 03:00:00"
        env.flush_all()
        env.cr.execute("UPDATE stock_picking SET date_done = %s WHERE id = %s", (saat, transfer.id))
        env.cr.execute("UPDATE stock_move SET date = %s WHERE picking_id = %s", (saat, transfer.id))
        env.cr.execute("UPDATE stock_move_line SET date = %s WHERE picking_id = %s", (saat, transfer.id))
        env.invalidate_all()


def tanpa_konfirmasi_order(kerja):
    """Pesanan contoh ini langsung jadi; persetujuan pelanggannya bukan bagian yang digambar."""
    kendali = env["clickerp.sale.control"].browse(env["clickerp.sale.control"].action_open_current()["res_id"]).sudo()
    semula = kendali.confirm_mode
    kendali.confirm_mode = "off"
    try:
        kerja()
    finally:
        kendali.confirm_mode = semula


def kontribusi():
    """Intan menemukan dan menggarap pabriknya dua bulan, lalu Dimas yang menutupnya."""
    if ada("g_kontribusi"):
        return
    pegawai = simpan("emp_intan", "hr.employee", {"name": intan.name, "user_id": intan.id, "job_title": "Staf Penjualan", "work_email": intan.email, "department_id": R("dept_penjualan").id})
    simpan("g_skema_bagi", "hcm.commission.plan", {"name": "Komisi penjualan bersama", "date_from": hari.replace(month=1, day=1), "employee_ids": [(6, 0, (pegawai | R("emp_dimas")).ids)],
                                                   "tier_ids": [(0, 0, {"amount_from": 0, "rate": 1})]})
    tim = env["crm.team"].search([("company_id", "in", (False, kantor.id))], limit=1)
    for orang in dimas | intan:
        if not orang.crm_team_member_ids:
            env["crm.team.member"].create({"crm_team_id": tim.id, "user_id": orang.id})
    pabrik = perusahaan("g_pabrik", "PT Pangan Contoh Lestari", "Jl. Contoh Pabrik No. 60", "Karawang", customer_rank=1, user_id=intan.id)
    peluang = tandai("g_peluang_pabrik", env["crm.lead"].with_user(intan).create({"name": "Pendingin gudang bahan baku", "type": "opportunity", "partner_id": pabrik.id, "user_id": intan.id,
                                                                                 "expected_revenue": 210_000_000}))
    env.flush_all()
    env.cr.execute("UPDATE crm_lead SET create_date = %s WHERE id = %s", (f"{hari - timedelta(70)} 02:00:00", peluang.id))
    env.invalidate_all()
    peluang.sudo().user_id = dimas
    env.flush_all()
    env.cr.execute("UPDATE clickerp_ownership_history SET changed_at = %s WHERE res_model = 'crm.lead' AND res_id = %s AND kind = 'owner' AND new_owner_id = %s", (f"{hari - timedelta(9)} 02:00:00", peluang.id, dimas.id))
    env.invalidate_all()

    def jadi():
        jual = env["sale.order"].create({"partner_id": pabrik.id, "user_id": dimas.id, "opportunity_id": peluang.id, "order_line": [(0, 0, {"product_id": R("g_chiller").id, "product_uom_qty": 2})]})
        jual.action_confirm()
        if jual.state != "sale":
            raise ValueError(f"{jual.name} masih {jual.state}")
        tandai("g_pesanan_pabrik", jual)
    tanpa_konfirmasi_order(jadi)
    rec = env["clickerp.attribution"].sudo()._collect(R("g_pesanan_pabrik").sudo(), env["clickerp.contribution.policy"]._for(kantor))
    tandai("g_kontribusi", rec)
    print("KONTRIBUSI", rec.state, rec.hold_reason, [(s.user_id.name, s.percent) for s in rec.share_ids], [(c.user_id.name, c.kind_name, c.evidence) for c in rec.contribution_ids])


def titip_toko():
    kantor.consign_out = True
    toko = perusahaan("g_toko", "Toko Alat Contoh Jaya", "Jl. Contoh Niaga No. 14", "Bandung", customer_rank=1, user_id=dimas.id, email="toko@alatjaya.example.com")
    termo = barang("g_termo_saku", "Termometer Saku TS-20", "TS-20", 385_000, standard_price=210_000)
    lembap = barang("g_lembap", "Pengukur Kelembapan Ruang KR-5", "KR-5", 540_000, standard_price=300_000)
    if ada("g_titip"):
        return
    env["stock.quant"]._update_available_quantity(termo, gudang, 60)
    env["stock.quant"]._update_available_quantity(lembap, gudang, 25)
    titik = tandai("g_titip", env["clickerp.consign.point"].with_user(dimas).create({"partner_id": toko.id, "user_id": dimas.id, "commission": 5, "note": "Toko melapor tiap awal bulan. Barang rusak pajangan ditanggung toko."}))
    for baris, lalu in ([(termo, 12)], 104), ([(termo, 8), (lembap, 6)], 38):
        kirim = env["clickerp.consign.note"].with_user(dimas).create({"point_id": titik.id, "kind": "send", "line_ids": [(0, 0, {"product_id": p.id, "qty": q}) for p, q in baris]})
        kirim.action_prepare()
        validasi(kirim.sudo().picking_ids, lalu)
    env.flush_all()
    env.cr.execute("UPDATE clickerp_consign_point SET count_from = %s WHERE id = %s", (hari - timedelta(38), titik.id))
    env.invalidate_all()
    titik.modified(["count_from"])
    laku = env["clickerp.consign.note"].browse(titik.with_user(dimas).action_sold()["res_id"])
    tandai("g_titip_laku", laku)
    print("TITIP TOKO", titik.display_name, titik.stock_qty, titik.oldest_days, titik.next_count, [(b.product_id.name, b.stock_qty) for b in laku.line_ids])


def titip_pemasok():
    kantor.write({"consign_in": True, "consign_in_document": "bill"})
    penitip = perusahaan("g_penitip", "PT Sensor Contoh Prima", "Jl. Contoh Elektronik No. 9", "Jakarta", supplier_rank=1, email="penjualan@sensorprima.example.com")
    ph = barang("g_ph", "pH Meter Saku PH-7", "PH-7", 1_450_000, standard_price=980_000)
    tds = barang("g_tds", "Pengukur TDS Air TD-3", "TD-3", 620_000, standard_price=410_000)
    pemasok = ada("g_vendor_titip") or tandai("g_vendor_titip", env["clickerp.consign.vendor"].with_user(bayu).create({
        "partner_id": penitip.id, "user_id": bayu.id, "note": "Ditagih tiap akhir bulan. Barang lebih dari 6 bulan boleh dikembalikan.",
        "line_ids": [(0, 0, {"product_id": ph.id, "price": 980_000}), (0, 0, {"product_id": tds.id, "price": 410_000})]}))
    if ada("g_terima_titip"):
        return
    terima = tandai("g_terima_titip", env["stock.picking"].create({
        "picking_type_id": wh.in_type_id.id, "partner_id": penitip.id, "consign_in": True, "location_id": env.ref("stock.stock_location_suppliers").id, "location_dest_id": gudang.id,
        "move_ids": [(0, 0, {"product_id": p.id, "product_uom_qty": q, "uom_id": p.uom_id.id, "location_id": env.ref("stock.stock_location_suppliers").id, "location_dest_id": gudang.id}) for p, q in ((ph, 10), (tds, 15))]}))
    terima.action_confirm()
    validasi(terima, 45)

    def jual():
        for pelanggan, isi, lalu in ((R("klinik"), [(ph, 3)], 18), (R("g_klinik_baru"), [(ph, 1), (tds, 4)], 6)):
            pesanan = env["sale.order"].create({"partner_id": pelanggan.id, "user_id": dimas.id, "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in isi]})
            pesanan.action_confirm()
            pesanan.picking_ids.action_assign()
            validasi(pesanan.picking_ids, lalu)
    tanpa_konfirmasi_order(jual)
    pemasok.invalidate_recordset()
    print("TITIP PEMASOK", pemasok.display_name, "sisa", pemasok.stock_qty, "laku", pemasok.open_qty, pemasok.open_amount)


def profil():
    pembeli = perusahaan("g_profil", "PT Rekayasa Contoh Utama", "Jl. Contoh Teknik No. 31", "Bekasi", customer_rank=1, user_id=dimas.id, email="info@rekayasacontoh.example.com")
    peran = lambda nama: env.ref(f"clickerp_contact_profile.role_{nama}").ids
    for kunci, nama, jabatan, surel, isi in (("g_orang_beli", "Hendra Gunawan", "Kepala Pembelian", "hendra", "buyer"), ("g_orang_uang", "Sari Melati", "Staf Keuangan", "sari", "finance"), ("g_orang_teknik", "Yoga Pratama", "Insinyur Proyek", "yoga", "technical")):
        simpan(kunci, "res.partner", {"name": nama, "parent_id": pembeli.id, "function": jabatan, "email": f"{surel}@rekayasacontoh.example.com", "type": "contact", "contact_role_ids": [(6, 0, peran(isi))]})
    if not ada("g_hubungan"):
        tandai("g_hubungan", env["clickerp.partner.relation"].create({"partner_id": pembeli.id, "type_id": env.ref("clickerp_contact_profile.type_contractor").id, "other_id": R("g_pabrik").id,
                                                                     "date_from": hari - timedelta(120), "note": "Pemasangan pendingin gudang"}))
    env["clickerp.contact.recipient"].browse(env["clickerp.contact.recipient"]._open()["res_id"]).sudo().by_role = True
    simpan("g_tawar_peran", "sale.order", {"partner_id": pembeli.id, "user_id": dimas.id, "order_line": [(0, 0, {"product_id": R("g_chiller").id, "product_uom_qty": 1})]})
    print("PROFIL", pembeli.name, pembeli.child_ids.mapped("name"))


def jaminan():
    aturan = env["clickerp.tender.bond.rule"]._for(kantor)
    akun = lambda kunci, kode, nama, jenis: simpan(kunci, "account.account", {"code": kode, "name": nama, "account_type": jenis})
    aturan.write({"finance_user_id": maya.id, "journal_id": env["account.journal"].search([("type", "=", "general"), ("company_id", "=", kantor.id)], limit=1).id,
                  "deposit_account_id": akun("g_akun_jaminan", "119901", "Uang Jaminan Tender", "asset_current").id, "fee_account_id": akun("g_akun_provisi", "619901", "Biaya Provisi Jaminan", "expense").id,
                  "payment_account_id": akun("g_akun_jalan", "119902", "Pembayaran dalam Perjalanan", "asset_current").id})
    bank = perusahaan("g_bank_jaminan", "Bank Contoh Nusantara", "Jl. Contoh Keuangan No. 2", "Jakarta")
    Jaminan, proyek = env["clickerp.tender.bond"].with_user(dimas), R("g_proyek")
    jenis = lambda nama: env.ref(f"clickerp_tender_bond.type_{nama}").id
    if not ada("g_jaminan_draf"):
        tandai("g_jaminan_draf", Jaminan.create({"project_id": proyek.id, "kind_id": jenis("performance"), "issuer_id": bank.id, "number": "BG-2026-0417", "date_issue": hari, "date_end": hari + timedelta(180),
                                                 "fee": 1_850_000, "deposit": 9_250_000}))
    if not ada("g_jaminan_jalan"):
        jalan = tandai("g_jaminan_jalan", Jaminan.create({"project_id": proyek.id, "kind_id": jenis("bid"), "percent": 2, "issuer_id": bank.id, "number": "BG-2026-0388", "date_issue": hari - timedelta(68), "date_end": hari + timedelta(22),
                                                          "fee": 450_000, "deposit": 3_700_000}))
        jalan.action_activate()
        uang = env["account.move"].browse(jalan.with_user(maya).action_book_out()["res_id"])
        uang.action_post()
        jalan.sudo()._cron_watch()
    if not ada("g_jaminan_tarik"):
        tarik = tandai("g_jaminan_tarik", Jaminan.create({"partner_id": perusahaan("g_sekolah", "Dinas Pendidikan Contoh", "Jl. Contoh Balai Kota No. 3", "Bogor").id, "kind_id": jenis("bid"), "amount": 12_000_000, "issuer_id": bank.id, "number": "BG-2026-0251",
                                                          "date_issue": hari - timedelta(100), "date_end": hari + timedelta(40), "fee": 300_000, "deposit": 12_000_000}))
        tarik.action_activate()
        env["account.move"].browse(tarik.with_user(maya).action_book_out()["res_id"]).action_post()
        tarik.action_release()
    print("JAMINAN", [(j.display_name, j.state, j.amount, j.days_left) for j in (R("g_jaminan_draf") | R("g_jaminan_jalan") | R("g_jaminan_tarik")).sudo()])


def klaim():
    """Penghitung partikel yang sama masuk servis tiga kali: dua sudah ditanggung garansi, yang ketiga baru dibuka."""
    unit = env["clickerp.customer.unit"].search([("product_id", "=", R("g_partikel").id), ("serial", "=", "PU100-26-0031")], limit=1)
    aturan = env["clickerp.warranty.policy"]._for(kantor)
    aturan.write({"covered_text": "Kerusakan komponen saat dipakai wajar\nOngkos kerja teknisi", "excluded_text": "Kerusakan karena jatuh atau terkena air\nFilter dan baterai"})
    tim = env["clickerp.helpdesk.team"].search([], limit=1)
    selesai = env["clickerp.helpdesk.stage"].with_context(lang="id_ID").search([("name", "=", "Selesai")], limit=1)
    for n, (judul, lalu) in enumerate((("Angka partikel melompat-lompat", 92), ("Pompa hisapnya mati", 41), ("Layar padam lagi setelah dinyalakan", 0)), 1):
        if ada(f"g_klaim_{n}"):
            continue
        tiket = tandai(f"g_klaim_{n}", env["clickerp.helpdesk.ticket"].create({"name": judul, "team_id": tim.id, "partner_id": unit.partner_id.id, "user_id": fajar.id, "product_id": unit.product_id.id, "serial": unit.serial}))
        if not lalu:
            continue
        env["clickerp.repair.request"].with_user(fajar).create({"ticket_id": tiket.id}).action_confirm()
        servis = tiket.sudo().repair_ids[:1]
        if servis.state == "draft":
            servis.action_validate()
        servis.action_repair_done()
        tiket.stage_id = selesai
        env.flush_all()
        env.cr.execute("UPDATE clickerp_helpdesk_ticket SET create_date = %s WHERE id = %s", (f"{hari - timedelta(lalu)} 03:00:00", tiket.id))
        env.cr.execute("UPDATE repair_order SET create_date = %s WHERE id = %s", (f"{hari - timedelta(lalu)} 04:00:00", servis.id))
        env.invalidate_all()
        print("SERVIS", servis.name, servis.state, servis.under_warranty)
    tiga = R("g_klaim_3")
    print("KLAIM", tiga.warranty_state, tiga.repeat_failure, tiga.history_note)


for kerja in (kontribusi, titip_toko, titip_pemasok, profil, jaminan, klaim):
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

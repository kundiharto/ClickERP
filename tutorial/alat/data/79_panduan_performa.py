"""Keadaan layar untuk gambar Performa dan Beban: lima sales dengan beban, ketersediaan, dan indeks yang berbeda. Aman diulang.
Semua nama rekaan. Indeks dan bebannya dihitung sistem dari dokumen di bawah, tidak ada angka yang ditulis langsung."""
from datetime import datetime, timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True, no_reset_password=True, mail_notify_force_send=False,
                       skip_dedupe_check=True, skip_duplicate_check=True, market_later=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
kantor = env.company
hari = kantor._clickerp_local_day()
sekarang = datetime.now().replace(microsecond=0)
dimas, ratna = R("user_dimas"), R("user_ratna")
indonesia = env.ref("base.id").id


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def sales(kunci, nama):
    surel = f"{kunci}@sejukkarya.example.com"
    return simpan(f"user_{kunci}", "res.users", {"name": nama, "login": surel, "email": surel, "lang": "id_ID", "tz": "Asia/Jakarta", "group_ids": [(6, 0, dimas.group_ids.ids)]})


intan, yoga, rangga, tari = sales("intan", "Intan Permata"), sales("yoga", "Yoga Pranata"), sales("rangga", "Rangga Saputra"), sales("tari", "Tari Anggraini")
# (menang, jumlah prospek lama), faktur per bulan (juta), target per bulan (juta), (balasan tepat, jumlah), (tindak lanjut tepat, jumlah), terlambat sekarang,
# lalu urusan terbuka: baru, dikerjakan, ditawari, negosiasi
TIM = {
    dimas: ((14, 46), 236, 250, (7, 15), (13, 24), 6, (6, 4, 8, 4)),
    intan: ((13, 40), 148, 160, (12, 13), (19, 21), 0, (4, 2, 4, 1)),
    yoga: ((8, 34), 118, 150, (8, 12), (14, 19), 2, (5, 3, 6, 3)),
    rangga: ((9, 31), 104, 130, (9, 11), (15, 18), 0, (4, 3, 5, 1)),
    tari: ((0, 3), 0, 0, (0, 0), (0, 0), 0, (4, 1, 0, 0)),
}
PEMBELI = [("PT Cahaya Niaga Contoh", "Bandung"), ("CV Tirta Mandiri Contoh", "Semarang"), ("Klinik Sehat Bersama Contoh", "Bogor"), ("PT Pangan Lestari Contoh", "Surabaya"), ("Hotel Melati Contoh", "Yogyakarta"),
           ("PT Logistik Dingin Contoh", "Bekasi")]
KEBUTUHAN = ["AC ruang server", "Pendingin ruang produksi", "Perawatan tahunan AC", "AC kantor cabang", "Pendingin gudang obat", "Penggantian unit lama"]
pembeli = [simpan(f"g_beli_{n}", "res.partner", {"name": nama, "is_company": True, "street": f"Jl. Contoh No. {n + 1}", "city": kota, "country_id": indonesia, "customer_rank": 1, "email": f"beli{n}@pelanggan.example.com"})
           for n, (nama, kota) in enumerate(PEMBELI)]
jasa = simpan("g_jasa_beban", "product.product", {"name": "Paket Pendingin Ruangan", "default_code": "PKT-PDG", "type": "service", "invoice_policy": "order", "list_price": 24_000_000, "taxes_id": False})
harga = simpan("g_sebab_harga", "crm.lost.reason", {"name": "Harga tidak masuk anggaran"})
sql = lambda perintah, isi: (env.flush_all(), env.cr.execute(perintah, isi), env.invalidate_all())


def judul(n):
    return f"{KEBUTUHAN[n % len(KEBUTUHAN)]} · {PEMBELI[n % len(PEMBELI)][0]}"


def regu():
    tim = dimas.sale_team_id or env["crm.team"].search([("name", "ilike", "Penjualan")], limit=1) or env["crm.team"].search([], limit=1)
    anggota = env["crm.team.member"].search([])
    anggota.filtered(lambda a: a.user_id not in (dimas | intan | yoga | rangga | tari)).active = False    # Administrator bukan sales
    for orang in TIM:
        if orang not in anggota.user_id:
            env["crm.team.member"].create({"crm_team_id": tim.id, "user_id": orang.id})
    karyawan = env["hr.employee"].search([("user_id", "=", rangga.id)], limit=1) or env["hr.employee"].create({"name": rangga.name, "user_id": rangga.id, "company_id": kantor.id})
    if not ada("g_cuti_rangga"):
        tandai("g_cuti_rangga", env["resource.calendar.leaves"].create({"name": "Cuti tahunan", "resource_id": karyawan.resource_id.id, "company_id": kantor.id, "date_from": sekarang - timedelta(days=1), "date_to": sekarang + timedelta(days=2)}))


def prospek_lama():
    """Peluang yang sudah cukup umur untuk dinilai, menang beserta pesanannya atau kalah beserta sebabnya."""
    for orang, ((menang, jumlah), *_lain) in TIM.items():
        if env["crm.lead"].with_context(active_test=False).search_count([("user_id", "=", orang.id), ("won_status", "in", ("won", "lost"))]):
            continue
        baris = env["crm.lead"].create([{"name": judul(n), "type": "opportunity", "user_id": orang.id, "company_id": kantor.id, "partner_id": pembeli[n % 6].id} for n in range(jumlah)])
        pesanan = env["sale.order"].create([{"partner_id": lead.partner_id.id, "user_id": orang.id, "company_id": kantor.id, "opportunity_id": lead.id} for lead in baris[:menang]])
        for n, lead in enumerate(baris):
            lahir = sekarang - timedelta(days=34 + (n * 7) % 80)
            jadi = n < menang
            sql("UPDATE crm_lead SET create_date = %s, date_closed = %s, won_status = %s, active = %s, probability = %s, lost_reason_id = %s WHERE id = %s",
                [lahir, lahir + timedelta(days=9), "won" if jadi else "lost", jadi, 100 if jadi else 0, None if jadi or n % 9 == 0 else harga.id, lead.id])
            if jadi:
                sql("UPDATE sale_order SET state = 'sale', date_order = %s, create_date = %s WHERE id = %s", [lahir + timedelta(days=9), lahir + timedelta(days=2), pesanan[n].id])


def omzet():
    for orang, (_prospek, sebulan, target, *_lain) in TIM.items():
        if not target or env["clickerp.sales.target"].search_count([("user_id", "=", orang.id), ("line_ids.target_value", ">", 0)]):
            continue
        for tahun, bulan in sorted({((hari - timedelta(days=n)).year, (hari - timedelta(days=n)).month) for n in range(0, 95, 5)}):
            lembar = env["clickerp.sales.target"].search([("user_id", "=", orang.id), ("year", "=", tahun), ("month", "=", str(bulan))])
            lembar.unlink()
            env["clickerp.sales.target"].create({"scope_type": "user", "user_id": orang.id, "year": tahun, "month": str(bulan), "line_ids": [(5,), (0, 0, {"metric_key": "net_sales", "target_value": target * 1_000_000, "weight_pct": 100})]})
        for n, lalu in enumerate((8, 22, 38, 52, 68, 82)):
            tagihan = env["account.move"].create({"move_type": "out_invoice", "partner_id": pembeli[n].id, "invoice_user_id": orang.id, "invoice_date": hari - timedelta(days=lalu),
                                                  "invoice_line_ids": [(0, 0, {"product_id": jasa.id, "name": jasa.name, "quantity": 1, "price_unit": sebulan * 500_000, "tax_ids": False})]})
            tagihan.action_post()


def balasan():
    """Inquiry pelanggan yang dibalas dari ClickERP: sebagian dalam batas, sisanya terlambat."""
    for orang, (_prospek, _omzet, _target, (tepat, jumlah), *_lain) in TIM.items():
        if not jumlah or env["pi.inquiry"].search_count([("owner_id", "=", orang.id), ("state", "=", "lost")]):
            continue
        baris = env["pi.inquiry"].create([{"origin": "customer", "partner_id": pembeli[n % 6].id, "owner_id": orang.id, "company_id": kantor.id, "line_ids": [(0, 0, {"name": KEBUTUHAN[n % 6], "qty": 1})]} for n in range(jumlah)])
        for n, tanya in enumerate(baris):
            senin = hari - timedelta(days=hari.weekday() + 7 * (1 + n % 8))
            masuk = datetime(senin.year, senin.month, senin.day, 2) + timedelta(days=n % 3)       # 09.00 WIB
            pesan = tanya.message_post(body="Baik, kami siapkan penawarannya.", partner_ids=tanya.partner_id.ids, message_type="comment", subtype_xmlid="mail.mt_comment", author_id=orang.partner_id.id)
            sql("UPDATE mail_message SET date = %s WHERE id = %s", [masuk + timedelta(hours=1 if n < tepat else 75), pesan.id])
            sql("UPDATE pi_inquiry SET create_date = %s, state = 'lost' WHERE id = %s", [masuk, tanya.id])
        peluang = baris.lead_id     # Inquiry membuat peluangnya sendiri. Yang terbuka diisi di bawah, supaya jumlahnya pasti.
        sql("UPDATE pi_inquiry SET lead_id = NULL WHERE id = ANY(%s)", [baris.ids])
        peluang.unlink()


def terbuka():
    """Urusan yang sedang berjalan, dari prospek baru sampai negosiasi."""
    for orang, (*_lain, (baru, dikerjakan, ditawari, nego)) in TIM.items():
        if env["sale.order"].search_count([("user_id", "=", orang.id), ("order_line.product_id", "=", jasa.id)]):
            continue
        baris = env["crm.lead"].create([{"name": judul(n + 1), "type": "opportunity", "user_id": orang.id, "company_id": kantor.id, "partner_id": pembeli[(n + 1) % 6].id, "expected_revenue": 24_000_000}
                                        for n in range(baru + dikerjakan + ditawari + nego)])
        for n, lead in enumerate(baris[baru:]):
            tawar = env["sale.order"].create({"partner_id": lead.partner_id.id, "user_id": orang.id, "opportunity_id": lead.id, "validity_date": hari + timedelta(days=20), "order_line": [(0, 0, {"product_id": jasa.id, "product_uom_qty": 1})]})
            if n >= dikerjakan:
                tawar.action_quotation_sent()
            if n >= dikerjakan + ditawari:
                tawar.action_quote_revise()
                tawar.action_quotation_sent()


def tindak_lanjut():
    jenis, model = env.ref("mail.mail_activity_data_todo").id, env["ir.model"]._get_id("crm.lead")
    for orang, (*_awal, (tepat, jumlah), terlambat, _terbuka) in TIM.items():
        if env["mail.activity"].with_context(active_test=False).search_count([("user_id", "=", orang.id), ("res_model", "=", "crm.lead")]):
            continue
        urusan = env["crm.lead"].search([("user_id", "=", orang.id), ("won_status", "=", "pending")])
        for n in range(jumlah):
            tenggat = hari - timedelta(days=3 + (n * 5) % 80)
            kerja = env["mail.activity"].create({"res_model_id": model, "res_id": urusan[n % len(urusan)].id, "user_id": orang.id, "activity_type_id": jenis, "date_deadline": tenggat, "summary": "Tanyakan keputusan pelanggan"})
            if n < jumlah - terlambat:
                sql("UPDATE mail_activity SET active = FALSE, date_done = %s WHERE id = %s", [tenggat - timedelta(days=1) if n < tepat else tenggat + timedelta(days=3), kerja.id])


def hitung():
    aturan = env["clickerp.allocation.policy"]._for(kantor)
    daftar = env["clickerp.sales.capacity"]._ensure(kantor)
    aturan.write({"base_mode": "fixed", "base_points": round(daftar.filtered(lambda d: d.user_id == dimas).points / 0.97)})     # Dimas hampir penuh, juga bila skrip lain menambah penawarannya
    daftar.filtered(lambda d: d.user_id == tari).base_points = 25     # masih baru
    env["clickerp.sales.index"]._refresh(kantor)
    env.flush_all(), env.invalidate_all()
    for d in daftar:
        if not ada(f"g_performa_{d.user_id.login.split('@')[0]}"):
            tandai(f"g_performa_{d.user_id.login.split('@')[0]}", d)
        print("PERFORMA", d.user_id.name, d.scored and round(d.score, 1), d.confidence, d.points, d.full_points, round(d.used), d.band, d.presence, d.overdue_count, round(d.factor), d.flags)
        for baris in d.line_ids:
            print("   ", baris.part, baris.used, round(baris.points), baris.basis)


for kerja in (regu, prospek_lama, omzet, balasan, terbuka, tindak_lanjut, hitung):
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

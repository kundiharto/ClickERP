"""Keadaan layar untuk gambar Pusat Panduan: IT, Manajemen, dan lintas peran. Aman diulang.
Dijalankan sesudah 74_panduan_sdm.py, pada salinan titik simpan yang sama. Semua nama rekaan."""
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True, no_reset_password=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
hari = env.company._clickerp_local_day()
akun = lambda nama: R(f"user_{nama}")


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def akun_baru():
    simpan("g_akun_baru", "res.users", {"name": "Laras Anindya", "login": "laras@sejukkarya.example.com", "email": "laras@sejukkarya.example.com", "group_ids": [(6, 0, env.ref("clickerp_roles.role_sales").ids)]})
    simpan("g_akun_impor", "res.users", {"name": "Bagas Impor", "login": "bagas@sejukkarya.example.com", "email": "bagas@sejukkarya.example.com", "group_ids": [(6, 0, env.ref("base.group_user").ids)]})


def kontak_ganda():
    for n, nama in enumerate(("CV Sumber Dingin Abadi", "CV. Sumber Dingin Abadi"), 1):
        simpan(f"g_ganda_{n}", "res.partner", {"name": nama, "is_company": True, "phone": "+62 22 5550 0777", "email": "halo@sumberdingin.example.com", "city": "Bandung"})


def produk_ganda():
    for n, (nama, kode) in enumerate((("Anemometer Digital AN-20", "AN-20"), ("Anemometer Digital AN20", "AN20")), 1):
        simpan(f"g_produk_ganda_{n}", "product.template", {"name": nama, "default_code": kode, "categ_id": R("kat_dagang").id, "type": "consu", "is_storable": True, "list_price": 1_450_000})


def halaman_produk():
    situs = env["pi.website"].search([], limit=1) or simpan("g_situs", "pi.website", {"name": "Situs Utama", "base_url": "https://www.sejukkarya.example.com"})
    for n, (kunci, keadaan) in enumerate((("sk200", "broken"), ("ac", "ok")), 1):
        baris = ada(f"g_halaman_{n}") or env["pi.product.website"].search([("product_tmpl_id", "=", R(kunci).id), ("website_id", "=", situs.id)], limit=1) or env["pi.product.website"].create({"product_tmpl_id": R(kunci).id, "website_id": situs.id})
        ada(f"g_halaman_{n}") or tandai(f"g_halaman_{n}", baris)
        env.flush_all()
        env.cr.execute("UPDATE pi_product_website SET link_state = %s, broken = %s, url = %s, http_status = %s WHERE id = %s",
                       (keadaan, keadaan == "broken", f"https://www.sejukkarya.example.com/produk/{kunci}", 404 if keadaan == "broken" else 200, baris.id))
        env.invalidate_all()


def pengganti():
    simpan("g_pengganti", "clickerp.approval.delegation", {"user_id": akun("ratna").id, "substitute_id": akun("maya").id, "date_from": hari + timedelta(5), "date_to": hari + timedelta(12), "reason": "Dinas luar kota"})


def menunggak():
    """Penawaran untuk pelanggan yang menunggak, tertahan sampai diputuskan."""
    kendali = env["clickerp.sale.control"].browse(env["clickerp.sale.control"].action_open_current()["res_id"])
    kendali.write({"overdue_hold": True, "overdue_days": 14, "overdue_amount": 1_000_000})
    faktur = simpan("g_tunggakan", "account.move", {"move_type": "out_invoice", "partner_id": R("g_kontraktor").id, "invoice_date": hari - timedelta(75), "invoice_date_due": hari - timedelta(45), "invoice_payment_term_id": False,
                                                    "invoice_user_id": akun("dimas").id, "invoice_line_ids": [(0, 0, {"name": "Sewa pendingin proyek", "quantity": 1, "price_unit": 12_750_000, "tax_ids": [(5,)]})]})
    if faktur.state == "draft":
        faktur.action_post()
    order = simpan("g_penunggak", "sale.order", {"partner_id": R("g_kontraktor").id, "user_id": akun("dimas").id, "payment_term_id": env.ref("account.account_payment_term_30days").id, "prepayment_percent": 0.3,
                                                 "order_line": [(0, 0, {"product_id": R("ac").product_variant_id.id, "product_uom_qty": 6})]})
    print("MENUNGGAK", order._control_issues())


def siap_indent():
    simpan("g_indent", "sale.order", {"partner_id": R("klinik").id, "user_id": akun("dimas").id, "payment_term_id": env.ref("account.account_payment_term_30days").id, "prepayment_percent": 0.3,
                                      "order_line": [(0, 0, {"product_id": R(k).product_variant_id.id, "product_uom_qty": n}) for k, n in (("sk200", 30), ("ac", 12), ("jasa_pasang", 12))]})


def log_ai():
    """Tiga usulan asisten AI: satu disetujui, satu ditolak, satu di luar hak pemintanya."""
    if ada("g_usulan_1"):
        return
    obrolan = simpan("g_obrolan", "clickerp.ai.conversation", {"name": "Perbarui janji kirim", "user_id": akun("dimas").id})
    order = R("g_mundur")
    for n, (jenis, ringkas, nilai) in enumerate((("action_approved", "Ubah Janji Pengiriman S00021 menjadi 21 Januari 2027", {"commitment_date": "2027-01-21 03:00:00"}),
                                                 ("action_rejected", "Ubah termin S00021 menjadi 60 hari", {"payment_term_id": env.ref("account.account_payment_term_30days").id})), 1):
        usulan = tandai(f"g_usulan_{n}", env["clickerp.ai.action"].sudo().create({"conversation_id": obrolan.id, "user_id": akun("dimas").id, "kind": "write", "model": "sale.order", "res_ids": order.ids, "values": nilai, "summary": ringkas,
                                                                              "state": "executed" if n == 1 and "executed" in dict(env["clickerp.ai.action"]._fields["state"].selection) else env["clickerp.ai.action"]._fields["state"].selection[-1][0]}))
        env["clickerp.ai.log"].sudo().create({"user_id": akun("dimas").id, "conversation_id": obrolan.id, "kind": jenis, "tool": "propose_write", "args": '{"id": %s}' % usulan.id})
    env["clickerp.ai.log"].sudo().create({"user_id": akun("bayu").id, "kind": "tool_error", "tool": "search_records", "result": "Tidak punya hak membaca data gaji"})


def pengunjung():
    """Dua pengunjung situs yang membaca beberapa halaman."""
    situs = env["website"].search([], limit=1)
    laman = env["website.page"].search([("website_id", "in", (False, situs.id))], limit=4)
    for n, nama in enumerate(("klinik_pic", "kafe"), 1):
        if ada(f"g_pengunjung_{n}"):
            continue
        tamu = tandai(f"g_pengunjung_{n}", env["website.visitor"].create({"access_token": str(R(nama).id), "partner_id": R(nama).id, "website_id": situs.id, "last_connection_datetime": env.cr.now()}))
        for satu in laman[: 2 + n]:
            env["website.track"].create({"visitor_id": tamu.id, "page_id": satu.id, "url": satu.url, "visit_datetime": env.cr.now()})


def pencadangan():
    """Riwayat pencadangan contoh. Layanannya tidak ada di server uji, jadi waktunya ditulis langsung."""
    aturan = env["clickerp.backup.policy"].sudo().search([], limit=1)
    aturan.run_ids.unlink()
    for lalu, jenis in ((6, "restore_test"), (2, "backup"), (1, "backup"), (0, "backup")):       # yang terbaru dibuat terakhir
        malam = f"{hari - timedelta(lalu + 1)}"      # 01.00 WIB = 18.00 UTC hari sebelumnya
        env["clickerp.backup.run"].sudo().create({"policy_id": aturan.id, "kind": jenis, "state": "done", "requested": f"{malam} 18:00:00", "started": f"{malam} 18:00:00", "finished": f"{malam} 18:06:00",
                                                  "name": f"sejukkarya-{hari - timedelta(lalu):%Y%m%d}-0100", "db_bytes": 184_000_000, "free_bytes": 96_000_000_000, "table_count": 1204, "file_count": 3120})
    env.flush_all()
    env.cr.execute("UPDATE clickerp_backup_policy SET service_seen = now() AT TIME ZONE 'UTC' + interval '1 day'")
    env.invalidate_all()


for nama in ("akun_baru", "kontak_ganda", "produk_ganda", "halaman_produk", "pengganti", "menunggak", "siap_indent", "log_ai", "pengunjung", "pencadangan"):
    try:
        with env.cr.savepoint():
            globals()[nama]()
    except Exception as galat:
        print("LEWAT", nama, type(galat).__name__, str(galat)[:300])
env.cr.commit()
for nama_model in ("partner.duplicate.candidate", "product.duplicate.pair"):       # pemindaian menyimpan sendiri di tengah jalan
    if nama_model in env and hasattr(env[nama_model], "_cron_scan"):
        env[nama_model]._cron_scan()
        env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = ada(kunci)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

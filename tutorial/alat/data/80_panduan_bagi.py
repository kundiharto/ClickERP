"""Keadaan layar untuk gambar pembagian prospek: dua minggu Inquiry baru yang kebanyakan jatuh ke Dimas, beserta usulan sistemnya. Aman diulang.
Dijalankan sesudah 79_panduan_performa.py. Semua nama rekaan. Usulannya dihitung sistem satu per satu, menurut urutan masuknya."""
from datetime import datetime, timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True, mail_notify_force_send=False,
                       skip_dedupe_check=True, skip_duplicate_check=True, market_later=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
kantor = env.company
hari = kantor._clickerp_local_day()
D, I, Y, G, T = (R(f"user_{n}") for n in ("dimas", "intan", "yoga", "rangga", "tari"))


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


aturan = env["clickerp.allocation.policy"]._for(kantor)
# Inquiry lama dari skrip sebelumnya hanya bahan menghitung respons; peluangnya sudah dilepas, jadi tidak ikut simulasi.
env.cr.execute("UPDATE pi_inquiry SET state = 'cancelled' WHERE lead_id IS NULL AND origin = 'customer'")
env.invalidate_all()
if not ada("g_aturan_khusus"):
    tandai("g_aturan_khusus", env["clickerp.allocation.rule"].create({"name": "Ruang laboratorium", "keywords": "laboratorium, ruang bersih", "kind": "must", "user_ids": [(6, 0, (I | Y).ids)]}))
# (hari yang lalu, pelanggan, kota, kebutuhan, yang menangani)
MASUK = [
    (14, "PT Sinar Abadi Contoh", "Bekasi", "AC kantor cabang", D), (14, "Rumah Makan Selera Contoh", "Depok", "Pendingin ruang makan", D), (13, "CV Karya Lestari Contoh", "Bandung", "AC ruang server", I),
    (13, "Klinik Harapan Contoh", "Bogor", "AC ruang laboratorium", D), (12, "PT Bumi Pangan Contoh", "Surabaya", "Pendingin gudang bahan", D), (12, "Toko Elektronik Contoh", "Semarang", "Penggantian unit lama", Y),
    (11, "Hotel Kenanga Contoh", "Yogyakarta", "AC kamar 24 unit", D), (11, "PT Sinar Abadi Contoh", "Bekasi", "Perawatan tahunan AC", D), (10, "Sekolah Cendekia Contoh", "Bekasi", "AC ruang kelas", G), (10, "PT Kemas Jaya Contoh", "Tangerang", "Pendingin ruang produksi", D),
    (9, "Apotek Sehat Contoh", "Bogor", "Pendingin gudang obat", I), (8, "PT Logam Mulia Contoh", "Cikarang", "Pendingin panel listrik", D), (8, "Kantor Notaris Contoh", "Jakarta", "AC ruang rapat", Y), (7, "Universitas Nusa Contoh", "Malang", "AC ruang laboratorium", D),
    (7, "PT Tekstil Indah Contoh", "Solo", "Pendingin ruang mesin", D), (6, "Kafe Senja Contoh", "Bandung", "AC area tamu", D), (5, "CV Karya Lestari Contoh", "Bandung", "Perawatan tahunan AC", I), (5, "PT Farma Prima Contoh", "Semarang", "Pendingin ruang bersih", Y),
    (4, "Gudang Beku Contoh", "Surabaya", "Unit pendingin tambahan", D), (3, "PT Media Cetak Contoh", "Jakarta", "AC ruang cetak", G), (2, "Klinik Gigi Contoh", "Depok", "AC ruang praktik", D), (1, "PT Agro Makmur Contoh", "Lampung", "Pendingin gudang benih", D),
    (1, "Perpustakaan Kota Contoh", "Bogor", "AC ruang baca", T), (0, "PT Digital Karya Contoh", "Jakarta", "AC ruang server", D),
]


def masuk():
    kontak, Usulan = {}, env["clickerp.allocation.decision"].sudo()
    aturan.sudo().write({"shadow_since": f"{hari - timedelta(days=15)} 00:00:00"})
    for n, (lalu, nama, kota, butuh, orang) in enumerate(MASUK):
        if ada(f"g_masuk_{n}"):
            continue
        saat = min(datetime(hari.year, hari.month, hari.day, 2) - timedelta(days=lalu) + timedelta(minutes=37 * (n % 7)), datetime.now() - timedelta(minutes=2))
        pelanggan = kontak.get(nama)
        if not pelanggan:
            pelanggan = kontak[nama] = env["res.partner"].create({"name": nama, "is_company": True, "city": kota, "country_id": env.ref("base.id").id})
            env.flush_all()
            env.cr.execute("UPDATE res_partner SET create_date = %s WHERE id = %s", [saat, pelanggan.id])
        tanya = env["pi.inquiry"].create({"origin": "customer", "partner_id": pelanggan.id, "owner_id": orang.id, "company_id": kantor.id, "line_ids": [(0, 0, {"name": butuh, "qty": 1})]})
        tanya.lead_id.user_id = orang
        env.flush_all()
        env.cr.execute("UPDATE pi_inquiry SET create_date = %s WHERE id = %s", [saat, tanya.id])
        env.cr.execute("UPDATE crm_lead SET create_date = %s WHERE id = %s", [saat, tanya.lead_id.id])
        env.cr.execute("DELETE FROM clickerp_ownership_history WHERE (res_model = 'crm.lead' AND res_id = %s) OR (res_model = 'res.partner' AND res_id = %s AND changed_at > now() - interval '1 hour')", [tanya.lead_id.id, pelanggan.id])
        env.invalidate_all()
        tandai(f"g_masuk_{n}", tanya)
        usul = Usulan._decide(tanya, aturan.sudo())
        tandai(f"g_usul_{n}", usul)
        print("USUL", n, butuh, "| nyata", orang.name.split()[0], "| sistem", usul.outcome, (usul.picked_id.name or "-").split()[0], "|", usul.reason)


for kerja in (masuk,):
    try:
        with env.cr.savepoint():
            kerja()
    except Exception as galat:
        print("LEWAT", kerja.__name__, type(galat).__name__, str(galat)[:300])
env.cr.commit()
for u in env["clickerp.allocation.decision"].sudo().search([], order="id desc"):
    if u.outcome == "picked" and not u.same and {"away", "full", "rule"} & set(u.candidate_ids.mapped("why")):
        print("CONTOH", u.id, u.inquiry_id.name, [(c.user_id.name.split()[0], c.why, round(c.share)) for c in u.candidate_ids])
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = ada(kunci)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

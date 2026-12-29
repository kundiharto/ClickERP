"""Keadaan layar untuk gambar Pusat Panduan: SDM, absensi, dan penggajian. Aman diulang.
Dijalankan sesudah 73_panduan_kantor.py, pada salinan titik simpan yang sama. Semua nama dan nomor rekaan."""
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo.tools.binary import BinaryBytes

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tz="Asia/Jakarta", tracking_disable=True, mail_create_nosubscribe=True))
R = lambda kunci: env.ref(f"{M}.{kunci}")
hari = env.company._clickerp_local_day()
awal = hari.replace(day=1)
akhir = awal + relativedelta(months=1, days=-1)
lalu = awal - relativedelta(months=1)
ratna, dimas, bayu, wulan, agus, maya, nina, fajar = (R(f"emp_{n}") for n in ("ratna", "dimas", "bayu", "wulan", "agus", "maya", "nina", "fajar"))
akun = lambda nama: R(f"user_{nama}")
aturan = env["hcm.policy"]._for(env.company)


def ada(kunci):
    return env.ref(f"{M}.{kunci}", raise_if_not_found=False)


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def simpan(kunci, model, nilai):
    return ada(kunci) or tandai(kunci, env[model].create(nilai))


def orang(kunci, nama, **lain):
    return simpan(kunci, "hr.employee", {"name": nama, "parent_id": ratna.id, "department_id": dimas.department_id.id, "work_email": nama.split()[0].lower() + "@sejukkarya.example.com", **lain})


def masuk_kerja():
    baru = orang("g_kar_baru", "Laras Anindya", contract_date_start=hari + timedelta(3), wage=5_500_000, job_title="Staf Penjualan")
    daftar = env["hcm.onboarding"].search([("employee_id", "=", baru.id)], limit=1) or env["hcm.onboarding"].create({"employee_id": baru.id})
    ada("g_masuk_kerja") or tandai("g_masuk_kerja", daftar)


def absensi():
    Hadir = env["hr.attendance"]
    for pegawai in (dimas, bayu, wulan, agus, maya, nina, fajar):
        for n in range(1, 25):
            hari_ = hari - timedelta(n)
            if hari_.weekday() > 4 or hari_ < awal:
                continue
            masuk = datetime(hari_.year, hari_.month, hari_.day, 1, 0)
            if not Hadir.search_count([("employee_id", "=", pegawai.id), ("check_in", ">=", masuk - timedelta(hours=8)), ("check_in", "<", masuk + timedelta(hours=16))]):
                Hadir.create({"employee_id": pegawai.id, "check_in": masuk, "check_out": masuk + timedelta(hours=9)})
    kerja = next(hari - timedelta(n) for n in range(2, 9) if (hari - timedelta(n)).weekday() < 5)
    koreksi = simpan("g_koreksi", "hcm.attendance.correction", {"employee_id": dimas.id, "date": kerja, "hour_in": 8.0, "hour_out": 18.5, "reason": "Lupa absen keluar, masih di tempat pelanggan"})
    if koreksi.state == "draft":
        koreksi.with_user(akun("dimas")).action_submit()


def cuti():
    Jenis = env["hr.work.entry.type"]
    sakit = Jenis.search([("name", "=", "Sakit"), ("country_id.code", "=", "ID")], limit=1)
    hamil = Jenis.search([("name", "=", "Cuti Hamil Ibu"), ("country_id.code", "=", "ID")], limit=1)
    lama_ = ada("g_cuti_panjang")
    if lama_ and lama_.work_entry_type_id != hamil:      # pernah memakai jenis cuti negara lain yang bernama mirip
        env["ir.model.data"].search([("module", "=", M), ("name", "=", "g_cuti_panjang")]).unlink()
        lama_.sudo().write({"state": "refuse"})
    for kunci, pegawai, jenis, mulai, lama in (("g_cuti_sakit", bayu, sakit, 6, 1), ("g_cuti_panjang", wulan, hamil, 20, 89)):
        if not ada(kunci):
            tandai(kunci, env["hr.leave"].create({"employee_id": pegawai.id, "work_entry_type_id": jenis.id, "request_date_from": hari + timedelta(mulai), "request_date_to": hari + timedelta(mulai + lama)}))


def lembur():
    kerja = next(hari - timedelta(n) for n in range(3, 10) if (hari - timedelta(n)).weekday() < 5)
    ajuan = simpan("g_lembur", "hr.overtime.request", {"employee_id": agus.id, "date": kerja, "hour_from": 17, "hour_to": 20, "reason": "Menyelesaikan rakitan untuk klinik"})
    if ajuan.state == "draft":
        ajuan.with_user(akun("agus")).action_submit()


def kasbon():
    aturan.write({"advance_user_ids": [(4, akun("ratna").id)]}) if "advance_user_ids" in aturan._fields else None
    pinjam = simpan("g_kasbon", "hcm.cash.advance", {"employee_id": fajar.id, "amount": 3_000_000, "months": 3, "reason": "Biaya sekolah anak"})
    if pinjam.state == "draft":
        pinjam.with_user(akun("fajar")).action_submit()


def rekening():
    ganti = simpan("g_rekening", "hcm.bank.change", {"employee_id": dimas.id, "bank_name": "Bank Contoh", "account_number": "000111222333", "holder_name": "Dimas Prakoso", "reason": "Rekening lama ditutup"}
                   if {"account_number", "holder_name"} <= set(env["hcm.bank.change"]._fields) else {"employee_id": dimas.id, "bank_name": "Bank Contoh", "reason": "Rekening lama ditutup"})
    print("ISIAN rekening", [f for f in ganti._fields if "number" in f or "holder" in f])
    if ganti.state == "draft":
        ganti.with_user(akun("dimas")).action_submit()


def dokumen():
    jenis = lambda nama: env["hcm.document.type"].search([("name", "=", nama)], limit=1)
    for n, (pegawai, tipe, nomor, lagi) in enumerate(((bayu, "Kontrak Kerja", "PKWT/2026/014", 18), (agus, "Sertifikat Keahlian", "SRT-TU-0091", 27), (fajar, "Kontrak Kerja", "PKWT/2026/020", 160)), 1):
        simpan(f"g_dokumen_{n}", "hcm.document", {"employee_id": pegawai.id, "type_id": jenis(tipe).id, "number": nomor, "date_issue": hari - timedelta(300), "date_expiry": hari + timedelta(lagi)})


def kontrak_habis():
    akhir_kontrak = orang("g_kar_kontrak", "Yoga Saputra", contract_date_start=hari - timedelta(340), contract_date_end=hari + timedelta(24), wage=5_200_000, job_title="Teknisi")
    pkwt = env["hr.employee.type"].search([("name", "ilike", "PKWT")], limit=1)
    if pkwt:
        akhir_kontrak.employee_type_id = pkwt


def keahlian():
    jenis = R("keterampilan_teknis")
    ahli = jenis.skill_level_ids.sorted("level_progress")[-1]
    for skill, pemegang in zip(jenis.skill_ids, ((agus,), (agus, fajar, bayu))):
        skill.hcm_critical = True
        for pegawai in pemegang:
            if not env["hr.employee.skill"].search_count([("employee_id", "=", pegawai.id), ("skill_id", "=", skill.id)]):
                env["hr.employee.skill"].create({"employee_id": pegawai.id, "skill_type_id": jenis.id, "skill_id": skill.id, "skill_level_id": ahli.id})


def catatan():
    simpan("g_peringatan", "hcm.employee.note", {"name": "Terlambat enam kali dalam sebulan", "employee_id": bayu.id, "kind": "warning", "level": "sp1", "date": hari - timedelta(2), "date_to": hari + timedelta(180),
                                                 "note": "Sudah dibicarakan bersama atasan pada 27 Desember. Bayu mengakui dan berjanji memperbaiki."})


def impor_absen():
    isi = "Kode;Waktu\n" + "\n".join(f"{kode};{(hari - timedelta(1)):%d/%m/%Y} {jam}" for kode, jam in (("SK-01", "07:58"), ("SK-01", "17:04"), ("SK-10", "08:01"), ("SK-10", "17:02"), ("SK-99", "08:10")))
    dimas.hcm_code, agus.hcm_code, ratna.hcm_code, R("g_kar_kontrak").hcm_code = "SK-02", "SK-05", "SK-01", "SK-10"
    simpan("g_impor_absen_2", "hcm.attendance.import", {"file": BinaryBytes(isi.encode()), "file_name": "mesin-absen.csv"})


def survei():
    simpan("g_survei", "hcm.pulse", {"name": "Kabar tim Desember"})


def gaji():
    env["hr.rule.parameter.value"].sudo().search([("source_reference", "=", False)]).write({"source_reference": "Contoh latihan", "verified_at": "2026-01-01 00:00:00"})
    aturan.write({"pay_control": True})
    struktur = env["hr.payroll.structure"].search([("name", "ilike", "Indonesia")], limit=1)
    env["hr.version"].search([("employee_id", "!=", False)]).filtered(lambda v: v.contract_date_start and v.wage).write({"structure_type_id": struktur.type_id.id})
    if not ada("g_run"):
        wizard = env["hr.payslip.run.wizard"].create({"date_start": awal, "date_end": akhir, "struct_id": struktur.id})
        wizard.action_create()
        tandai("g_run", env["hr.payslip.run"].search([], order="id desc", limit=1))
    run = R("g_run")
    run.action_find()
    print("RUN", run.name, run.state, len(run.slip_ids), [(f.code, f.state) for f in run.slip_ids.finding_ids][:12])


def komisi():
    skema = simpan("g_skema", "hcm.commission.plan", {"name": "Komisi penjualan 2026", "date_from": lalu.replace(month=1), "employee_ids": [(6, 0, dimas.ids)],
                                                      "tier_ids": [(0, 0, {"amount_from": 0, "rate": 1}), (0, 0, {"amount_from": 50_000_000, "rate": 1.5})]})
    masa = simpan("g_komisi", "hcm.commission.period", {"date_from": awal})
    for nama in ("action_compute", "action_recompute"):
        if hasattr(masa, nama):
            getattr(masa, nama)()
            break


def keluar():
    pergi = orang("g_kar_keluar", "Rizal Hakim", contract_date_start=date(2021, 3, 1), wage=6_000_000, job_title="Staf Gudang")
    tetap = env["hr.employee.type"].search([("name", "ilike", "PKWTT")], limit=1)
    if tetap:
        pergi.employee_type_id = tetap
    proses = simpan("g_keluar", "hcm.offboarding", {"employee_id": pergi.id, "last_day": hari + timedelta(20), "notice_date": hari, "reason_id": env.ref("hr.departure_resigned").id})
    if not ada("g_hak_akhir"):
        lain = orang("g_kar_phk", "Teguh Santika", contract_date_start=date(2019, 4, 1), wage=7_500_000, job_title="Teknisi Senior")
        if tetap:
            lain.employee_type_id = tetap
        usai = simpan("g_keluar_phk", "hcm.offboarding", {"employee_id": lain.id, "last_day": hari + timedelta(12), "notice_date": hari, "reason_id": env.ref("hr.departure_fired").id})
        hak = tandai("g_hak_akhir", env["hcm.severance"].browse(usai.action_severance()["res_id"]))
        alasan = env["hcm.severance.reason"].search([("article", "=", "43 (2)")], limit=1)
        hak.write({"reason_id": alasan.id, "leave_days": 4})


def penilaian():
    nilai = simpan("g_penilaian", "hr.appraisal", {"employee_id": dimas.id, "manager_ids": [(6, 0, ratna.ids)]})
    templat = nilai.template_id
    if not env["hcm.review.indicator"].search_count([("template_id", "=", templat.id)]):
        for nama, asal, bobot in (("Kerja sama dengan tim", "behavior", 40), ("Menjaga janji ke pelanggan", "behavior", 60)):
            env["hcm.review.indicator"].create({"template_id": templat.id, "name": nama, "source": asal, "weight": bobot})
    print("NILAI", nilai.state, [f for f in nilai._fields if "review" in f or "line" in f][:12])


def gaji_lalu():
    """Gaji bulan lalu yang sudah diperiksa dan dikunci, lalu ada cuti yang baru disetujui sesudahnya."""
    struktur = env["hr.payroll.structure"].search([("name", "ilike", "Indonesia")], limit=1)
    aturan.write({"pay_lock": "approve", "pay_user_ids": [(6, 0, (akun("nina") | akun("ratna") | akun("maya")).ids)]})
    if not ada("g_run_lalu"):
        sebelum = env["hr.payslip.run"].search([])
        env["hr.payslip.run.wizard"].create({"date_start": lalu, "date_end": awal - timedelta(1), "struct_id": struktur.id}).action_create()
        tandai("g_run_lalu", env["hr.payslip.run"].search([]) - sebelum)
    run = R("g_run_lalu")
    slips = run.slip_ids
    if slips[:1].state == "draft":
        for temuan in slips.finding_ids.filtered(lambda f: f.state == "open"):
            temuan.sudo().write({"state": "accepted", "reason": "Sudah dicek bersama atasannya"})
        run.with_user(akun("nina")).action_send_review()
        run.with_user(akun("ratna")).action_approve_pay()
    print("LALU", run.name, set(slips.mapped("state")), env["hcm.deposit"].search_count([]))
    if set(slips.mapped("state")) != {"draft"} and not ada("g_cuti_susulan"):
        sakit = env["hr.work.entry.type"].search([("name", "=", "Sakit"), ("country_id.code", "=", "ID")], limit=1)
        kerja = next(lalu + timedelta(n) for n in range(15, 25) if (lalu + timedelta(n)).weekday() == 1)
        cuti_ = tandai("g_cuti_susulan", env["hr.leave"].create({"employee_id": bayu.id, "work_entry_type_id": sakit.id, "request_date_from": kerja, "request_date_to": kerja + timedelta(1)}))
        if cuti_.state != "validate":
            cuti_.action_approve()


def gaji_berubah():
    """Perubahan gaji oleh bagian SDM, supaya Jejak Audit punya contoh yang jelas."""
    ada("g_kebijakan") or tandai("g_kebijakan", aturan)
    for pegawai, baru in ((dimas, 7_250_000), (wulan, 6_000_000), (agus, 7_900_000)):
        if pegawai.wage < baru:      # riwayatnya hanya tercatat bila pelacakan menyala
            env["hr.employee"].with_user(akun("nina")).with_context(tracking_disable=False).browse(pegawai.id).write({"wage": baru})
            env.flush_all()


def keluar_sales():
    simpan("g_keluar_sales", "hcm.offboarding", {"employee_id": dimas.id, "last_day": hari + timedelta(30), "notice_date": hari, "reason_id": env.ref("hr.departure_resigned").id})


BAGIAN = ("masuk_kerja", "absensi", "cuti", "lembur", "kasbon", "rekening", "dokumen", "kontrak_habis", "keahlian", "catatan", "impor_absen", "survei", "gaji", "komisi", "keluar", "penilaian", "gaji_lalu", "gaji_berubah", "keluar_sales")
for nama in BAGIAN:
    try:
        with env.cr.savepoint():
            globals()[nama]()
    except Exception as galat:
        print("LEWAT", nama, type(galat).__name__, str(galat)[:300])
env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = ada(kunci)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

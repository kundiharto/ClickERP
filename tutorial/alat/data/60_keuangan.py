"""Bahan bab keuangan dan perawatan: dua akun analitik, satu bengkel servis, jasa perawatan, dan akun utang PPh.
Aman diulang. Tidak membuat jurnal, jadi angka studi kasus tetap sama."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True))


def pasang(kunci, model, nilai):
    rec = env.ref(f"{M}.{kunci}", raise_if_not_found=False)
    if rec:
        rec.write(nilai)
        return rec
    rec = env[model].create(nilai)
    env["ir.model.data"].create({"module": M, "name": kunci, "model": model, "res_id": rec.id, "noupdate": True})
    return rec


def akun(kode):
    return env["account.account"].search([("code", "=", kode), ("company_ids", "in", env.company.id)], limit=1)


# Fitur analitik sengaja dimatikan: pembaca menyalakannya sendiri di bab anggaran, dan formulir Aset galat selama fitur itu menyala.
if env.ref("analytic.group_analytic_accounting") in env.ref("base.group_user").all_implied_ids:
    env["res.config.settings"].create({"group_analytic_accounting": False}).execute()
bagian = pasang("rencana_bagian", "account.analytic.plan", {"name": "Bagian"})
for kunci, nama in [("analitik_pemasaran", "Pemasaran"), ("analitik_kantor", "Kantor")]:
    pasang(kunci, "account.analytic.account", {"name": nama, "plan_id": bagian.id, "company_id": env.company.id})
# NPWP karangan untuk latihan.
bengkel = pasang("vendor_bengkel", "res.partner", {
    "name": "CV Karya Teknik Mandiri", "is_company": True, "supplier_rank": 1, "email": "servis@karyateknik.example.com",
    "phone": "021 5550 0177", "country_id": env.ref("base.id").id, "vat": "0012345674012000"})
jasa = pasang("jasa_perawatan", "product.template", {
    "name": "Jasa Perawatan Mesin", "default_code": "JS-RAWAT", "type": "service", "sale_ok": False, "purchase_ok": True,
    "standard_price": 1500000, "supplier_taxes_id": [(5, 0, 0)], "property_account_expense_id": akun("65110152").id})
konf = env["clickerp.tax.config"]._get()
konf.write({"withholding_account_id": akun("21210030").id})
# Entri penangguhan butuh jurnal; akunnya sudah terisi dari bagan akun.
umum = env["account.journal"].search([("code", "=", "MISC"), ("company_id", "=", env.company.id)], limit=1)
env.company.write({"deferred_expense_journal_id": umum.id, "deferred_revenue_journal_id": umum.id})
env.cr.commit()
print("Keuangan siap:", bengkel.name, bengkel.vat, bengkel.clickerp_has_npwp, "|", jasa.name, "|", konf.withholding_account_id.display_name,
      "| jurnal:", env["account.move"].search_count([]))

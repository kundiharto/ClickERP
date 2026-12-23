"""Menyalakan Akuntansi Analitik untuk bab anggaran. Simpan hasilnya sebagai titik "analitik", bukan "awal":
formulir Aset galat selama fitur ini menyala (cacat 16), jadi bab aset memakai titik "awal"."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
if env.ref("analytic.group_analytic_accounting") not in env.ref("base.group_user").all_implied_ids:
    env["res.config.settings"].create({"group_analytic_accounting": True}).execute()
env.cr.commit()
print("Akuntansi Analitik menyala.")

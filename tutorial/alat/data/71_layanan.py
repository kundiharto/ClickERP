"""Peran jadwal shift: Fajar sebagai Teknisi, Bayu dan Wulan sebagai Staf Umum. Aman diulang."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
for siapa, peran in (("fajar", "role_technician"), ("bayu", "role_general"), ("wulan", "role_general")):
    env.ref(f"{M}.emp_{siapa}").planning_role_ids = [(4, env.ref(f"clickerp_planning.{peran}").id)]
env.cr.commit()

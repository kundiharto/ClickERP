"""Hak tambahan Nina untuk Perekrutan dan Absensi (belum termasuk paket Manajer SDM), plus jenis keterampilan teknisi. Aman diulang."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
nina = env.ref(f"{M}.user_nina")
nina.write({"group_ids": [(4, env.ref("hr_recruitment.group_hr_recruitment_manager").id), (4, env.ref("hr_attendance.group_hr_attendance_manager").id)]})
if not env.ref(f"{M}.keterampilan_teknis", raise_if_not_found=False):
    jenis = env["hr.skill.type"].create({
        "name": "Teknis",
        "skill_ids": [(0, 0, {"name": n}) for n in ("Pemasangan AC", "Perawatan AC")],
        "skill_level_ids": [(0, 0, {"name": n, "level_progress": p, "default_level": p == 30}) for n, p in (("Dasar", 30), ("Mahir", 70), ("Ahli", 100))],
    })
    env["ir.model.data"].create({"module": M, "name": "keterampilan_teknis", "model": jenis._name, "res_id": jenis.id, "noupdate": True})
env.cr.commit()

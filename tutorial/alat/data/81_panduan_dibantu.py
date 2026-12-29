"""Mode Dibantu untuk gambar pembagian prospek: usulan dari 80_panduan_bagi.py ikut menunggu keputusan. Aman diulang."""
from datetime import timedelta

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
kantor = env.company
aturan = env["clickerp.allocation.policy"]._for(kantor)
aturan.mode = "assist"
aturan.assist_since = f"{kantor._clickerp_local_day() - timedelta(days=15)} 00:00:00"
env.flush_all(), env.invalidate_all()
Usulan = env["clickerp.allocation.decision"].sudo()
print("MENUNGGU", Usulan.search_count([("pending", "=", True)]), "dari", Usulan.search_count([]))
env.cr.commit()
for kunci in env["ir.model.data"].search([("module", "=", M), ("name", "=like", "g\\_%")], order="id").mapped("name"):
    rec = env.ref(f"{M}.{kunci}", raise_if_not_found=False)
    if rec:
        print("GAMBAR", kunci, rec.id, rec.display_name)

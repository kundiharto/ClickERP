"""Persiapan produksi: order kerja diaktifkan dan satu meja rakit. Aman diulang.
Daftar bahan (BoM) dan titik mutu dibuat pembaca lewat layar, jadi tidak ada di sini."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True))
if env.ref("mrp.group_mrp_routings") not in env.ref("base.group_user").implied_ids:
    env["res.config.settings"].create({"group_mrp_routings": True}).execute()
nilai = {"name": "Meja Rakit", "code": "RAKIT", "costs_hour": 0}
meja = env.ref(f"{M}.meja_rakit", raise_if_not_found=False)
if meja:
    meja.write(nilai)
else:
    meja = env["mrp.workcenter"].create(nilai)
    env["ir.model.data"].create({"module": M, "name": "meja_rakit", "model": meja._name, "res_id": meja.id, "noupdate": True})
env.cr.commit()
print("Produksi siap:", meja.name, "| order kerja:", env.ref("mrp.group_mrp_routings") in env.ref("base.group_user").implied_ids)

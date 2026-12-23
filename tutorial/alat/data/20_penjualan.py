"""Penawaran lain milik Dimas, supaya daftar penawaran tidak kosong saat tutorial dimulai.
Penawaran ini tidak pernah dikonfirmasi, jadi tidak mengubah angka studi kasus."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
dimas = env.ref(f"{M}.user_dimas")
if not env.ref(f"{M}.so_kafe", raise_if_not_found=False):
    so = env["sale.order"].with_user(dimas).create({
        "partner_id": env.ref(f"{M}.kafe").id,
        "order_line": [(0, 0, {"product_id": env.ref(f"{M}.sk200").product_variant_id.id, "product_uom_qty": 2})],
    })
    env["ir.model.data"].create({"module": M, "name": "so_kafe", "model": "sale.order", "res_id": so.id, "noupdate": True})
    env.cr.commit()
so = env.ref(f"{M}.so_kafe")
print("Penawaran:", so.name, so.amount_untaxed, so.amount_tax, so.amount_total)

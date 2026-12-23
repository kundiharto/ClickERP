"""Isi gudang untuk bab-bab aplikasi: stok kecil, satu kiriman pemasok yang ditunggu, dan satu pesanan kafe yang siap dikirim.
Aman diulang. Hanya menyentuh stok, tidak membuat jurnal, jadi angka studi kasus tetap sama."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True))


def tandai(kunci, rec):
    env["ir.model.data"].create({"module": M, "name": kunci, "model": rec._name, "res_id": rec.id, "noupdate": True})
    return rec


def produk(kunci):
    return env.ref(f"{M}.{kunci}").product_variant_id


rak = env["stock.warehouse"].search([("company_id", "=", env.company.id)], limit=1).lot_stock_id
if not env.ref(f"{M}.po_gudang", raise_if_not_found=False):
    for kunci, jumlah in [("ac", 3), ("sk200", 4), ("rangka", 20), ("kipas", 20), ("filter", 20), ("panel", 20)]:
        env["stock.quant"].with_context(inventory_mode=True).create(
            {"product_id": produk(kunci).id, "location_id": rak.id, "inventory_quantity": jumlah}).action_apply_inventory()
    po = env["purchase.order"].with_user(env.ref(f"{M}.user_bayu")).create({
        "partner_id": env.ref(f"{M}.pemasok_ac").id,
        "order_line": [(0, 0, {"product_id": produk("ac").id, "product_qty": 5})],
    })
    po.button_confirm()
    tandai("po_gudang", po)
    so = env["sale.order"].with_user(env.ref(f"{M}.user_dimas")).create({
        "partner_id": env.ref(f"{M}.kafe").id,
        "order_line": [(0, 0, {"product_id": produk("ac").id, "product_uom_qty": 1}),
                       (0, 0, {"product_id": produk("sk200").id, "product_uom_qty": 2})],
    })
    so.action_confirm()
    tandai("so_gudang", so)
    env.cr.commit()
po, so = env.ref(f"{M}.po_gudang"), env.ref(f"{M}.so_gudang")
print("Gudang siap:", po.name, po.picking_ids.mapped("name"), so.name, so.picking_ids.mapped(lambda p: (p.name, p.state)))
for k in ("ac", "sk200", "rangka", "kipas", "filter", "panel"):
    print(k, produk(k).qty_available, produk(k).virtual_available)
print("jurnal:", env["account.move"].search_count([]))

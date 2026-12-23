"""Kontrak dan gaji tim, plus produk perawatan berkala untuk langganan. Aman diulang.
Besaran gaji rekaan. Gaji dihitung untuk November 2026 supaya angkanya sama kapan pun orang berlatih."""
from datetime import date

if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
M = "clickerp_tutorial"
env = env(context=dict(env.context, lang="id_ID", tracking_disable=True))
GAJI = {"ratna": (15_000_000, "K/2"), "dimas": (6_500_000, "TK/0"), "bayu": (6_500_000, "K/1"), "wulan": (5_500_000, "TK/0"),
        "agus": (7_500_000, "K/2"), "maya": (8_000_000, "K/0"), "nina": (7_000_000, "TK/0"), "fajar": (6_000_000, "TK/0")}
jenis = env.ref("clickerp_payroll_id.structure_type_id_employee")
for siapa, (upah, ptkp) in GAJI.items():
    env.ref(f"{M}.emp_{siapa}").write({
        "contract_date_start": date(2026, 1, 1), "wage": upah, "structure_type_id": jenis.id,
        "l10n_id_ptkp": ptkp,
        "parent_id": False if siapa == "ratna" else env.ref(f"{M}.emp_ratna").id,  # atasan menyetujui perjalanan dinas
    })
if not env.ref(f"{M}.perawatan", raise_if_not_found=False):
    produk = env["product.template"].create({
        "name": "Perawatan AC Berkala", "default_code": "JS-RAWAT", "categ_id": env.ref(f"{M}.kat_jasa").id, "type": "service",
        "list_price": 600_000, "sale_ok": True, "purchase_ok": False, "invoice_policy": "order",
    })
    env["ir.model.data"].create({"module": M, "name": "perawatan", "model": produk._name, "res_id": produk.id, "noupdate": True})
env.ref(f"{M}.perawatan").clickerp_recurring = True
# Tanpa ini, kolom Pelanggan tidak tampil di tugas lapangan.
env.ref("clickerp_field_service.project_fsm").allow_billable = True
env.cr.commit()
for e in env["hr.employee"].search([]):
    print(e.name, e.wage, e.l10n_id_ptkp, e.contract_date_start)

"""Menjalankan penagihan malam milik Langganan sekali. Di server uji, pekerjaan terjadwal dimatikan. Aman diulang."""
if "tutorial" not in env.cr.dbname:
    raise SystemExit("Hanya untuk database yang namanya memuat 'tutorial'.")
env = env(context=dict(env.context, lang="id_ID"))
gagal = env["sale.order"].search([("sub_exception", "=", True)])  # sisa percobaan yang bentrok dengan server
for order in gagal:
    print("Percobaan sebelumnya:", order.name, order.message_ids[:1].body)
gagal.sub_exception = False
env["sale.order"]._cron_invoice_subscriptions()
env.cr.commit()
langganan = env["sale.order"].search([("plan_id", "!=", False), ("state", "=", "sale")])
print("Faktur langganan ada:", len(langganan.sub_invoice_ids))
for order in langganan:
    print(order.name, order.sub_state, "| tagihan berikutnya", order.sub_next_invoice_date, "| faktur", order.sub_invoice_ids.mapped("name"), "| pengecualian", order.sub_exception)

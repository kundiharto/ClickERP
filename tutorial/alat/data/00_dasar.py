# Sebelum aplikasi dipasang: perusahaan Indonesia supaya bagan akun Indonesia yang terpilih.
idn = env.ref("base.id")
co = env.company
co.write({"name": "PT Sejuk Karya Nusantara", "country_id": idn.id, "currency_id": env.ref("base.IDR").id})
env.ref("base.IDR").active = True
env.ref("base.user_admin").write({"lang": "id_ID", "tz": "Asia/Jakarta"})
env.cr.commit()
print("dasar siap", co.name, co.currency_id.name)

# ClickERP (basis Odoo 20.0 Community)

Rencana & keputusan: [docs/DESAIN.md](docs/DESAIN.md). Inti Odoo dikunci sebagai submodule `./odoo`; merek/tema/fitur ada di `./addons`.

```bash
git submodule update --init --depth 1
cp .env.example .env   # isi POSTGRES_PASSWORD
docker-compose build && docker-compose up -d db
# sekali saja: buat database dan pasang modul
docker-compose run --rm web -d clickerp --db_host=db --db_user=odoo --db_password="$POSTGRES_PASSWORD" \
  -i clickerp_brand,clickerp_theme,contacts,crm,sale_management,purchase,stock,account --load-language=id_ID --without-demo=all --stop-after-init
docker-compose up -d web   # http://127.0.0.1:8069
```
Aset logo dibuat ulang dengan `tools/gen_brand_assets.py` (lihat komentar di berkas).

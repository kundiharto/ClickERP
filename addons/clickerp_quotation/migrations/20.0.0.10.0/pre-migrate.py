"""Stock Status di draf kini dihitung dari stok. Isi lama menjadi isi tetap; di draf, hanya teks ketikan sales yang dipertahankan."""


def migrate(cr, version):
    cr.execute("SELECT 1 FROM information_schema.columns WHERE table_name = 'sale_order_line' AND column_name = 'quote_stock_status'")
    if not cr.fetchone():
        return
    cr.execute("ALTER TABLE sale_order_line RENAME COLUMN quote_stock_status TO quote_stock_saved")
    cr.execute("ALTER TABLE sale_order_line ADD COLUMN quote_stock_manual varchar")
    cr.execute("""UPDATE sale_order_line l SET quote_stock_manual = l.quote_stock_saved FROM sale_order o, product_product p, product_template t
                  WHERE o.id = l.order_id AND p.id = l.product_id AND t.id = p.product_tmpl_id AND o.state = 'draft' AND l.quote_stock_saved <> ''
                    AND (l.quote_stock_saved !~ '^(Ready|Indent( [0-9]+ hari)?)$' OR t.is_storable IS NOT TRUE)""")

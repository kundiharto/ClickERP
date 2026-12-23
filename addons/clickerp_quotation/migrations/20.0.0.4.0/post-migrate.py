"""Penawaran yang sudah terkirim sebelum penahan harga ada dianggap lolos: pelanggan sudah memegang harganya."""


def migrate(cr, version):
    cr.execute("""
        UPDATE sale_order_line l SET quote_cleared_price = l.price_unit * (1 - COALESCE(l.discount, 0) / 100)
          FROM sale_order o WHERE o.id = l.order_id AND o.state = 'sent' AND l.display_type IS NULL AND l.price_unit > 0""")

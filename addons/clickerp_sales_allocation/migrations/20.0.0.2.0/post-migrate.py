def migrate(cr, version):
    """Ketua tim membagi, bukan menerima. Daftar yang sudah ada sebelum kolomnya lahir ikut disesuaikan."""
    cr.execute("""UPDATE clickerp_sales_capacity c SET receives = FALSE
                  WHERE EXISTS (SELECT 1 FROM crm_team t WHERE t.active AND t.user_id = c.user_id AND (t.company_id = c.company_id OR t.company_id IS NULL))""")

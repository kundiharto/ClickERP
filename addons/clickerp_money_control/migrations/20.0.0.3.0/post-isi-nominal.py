def migrate(cr, version):
    """Pengajuan dari versi portal pertama belum punya nominal yang dikembalikan dan nama yang dikenal."""
    cr.execute('UPDATE clickerp_refund_request SET approved_amount = requested_amount WHERE approved_amount IS NULL')
    cr.execute("""UPDATE clickerp_refund_request r SET known_name = c.known_name FROM clickerp_refund_contact c WHERE c.id = r.contact_id AND r.known_name IS NULL""")

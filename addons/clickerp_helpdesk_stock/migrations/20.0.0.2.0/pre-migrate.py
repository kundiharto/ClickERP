def migrate(cr, version):
    """Tiket yang sudah ditutup tidak dihitung ulang: jawabannya sudah disampaikan ke pelanggan."""
    cr.execute("ALTER TABLE clickerp_helpdesk_ticket ADD COLUMN IF NOT EXISTS warranty_start date")
    cr.execute("UPDATE clickerp_helpdesk_ticket SET warranty_start = delivered_on WHERE closed")

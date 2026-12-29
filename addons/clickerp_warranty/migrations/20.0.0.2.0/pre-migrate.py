def migrate(cr, version):
    """Kolom hasil klaim disiapkan lebih dulu, supaya ribuan tiket lama tidak dihitung satu per satu saat modul diperbarui."""
    cr.execute("ALTER TABLE clickerp_helpdesk_ticket ADD COLUMN IF NOT EXISTS claim_result varchar, ADD COLUMN IF NOT EXISTS claim_reject_id integer")

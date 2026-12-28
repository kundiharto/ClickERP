def migrate(cr, version):
    """Modul ini dimuat sebelum `website`, jadi tampilan barunya tersimpan tanpa kolom `visibility` milik website, padahal kolom itu wajib isi
    dan pembaruannya gagal. Beri nilai bawaan yang sama dengan bawaan website di databasenya."""
    cr.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'ir_ui_view' AND column_name = 'visibility'")
    if cr.fetchone():
        cr.execute("ALTER TABLE ir_ui_view ALTER COLUMN visibility SET DEFAULT 'public'")

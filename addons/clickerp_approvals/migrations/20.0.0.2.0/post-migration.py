def migrate(cr, version):
    """Ikon jenis aktivitas tersimpan di data noupdate: ganti nama Font Awesome lama."""
    cr.execute("""
        UPDATE mail_activity_type SET icon = 'check_box'
         WHERE icon = 'fa-check-square-o'
    """)

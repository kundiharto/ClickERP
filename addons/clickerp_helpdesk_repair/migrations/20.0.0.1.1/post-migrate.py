def migrate(cr, version):
    """Ikon aktivitas lama tidak tampil. Yang sudah diganti pengguna dibiarkan."""
    for name, old, new in [('activity_repair_finished', 'fa-wrench', 'build')]:
        cr.execute("""UPDATE mail_activity_type t SET icon = %s FROM ir_model_data d
                       WHERE d.module = 'clickerp_helpdesk_repair' AND d.name = %s AND d.model = 'mail.activity.type' AND d.res_id = t.id AND t.icon = %s""", [new, name, old])

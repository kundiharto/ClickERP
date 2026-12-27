def migrate(cr, version):
    """Ikon aktivitas lama tidak tampil. Yang sudah diganti pengguna dibiarkan."""
    for name, old, new in [('activity_discovery_result', 'fa-search', 'search')]:
        cr.execute("""UPDATE mail_activity_type t SET icon = %s FROM ir_model_data d
                       WHERE d.module = 'clickerp_pi_inquiry' AND d.name = %s AND d.model = 'mail.activity.type' AND d.res_id = t.id AND t.icon = %s""", [new, name, old])

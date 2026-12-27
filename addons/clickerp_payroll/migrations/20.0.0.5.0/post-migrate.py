def migrate(cr, version):
    """Peringatannya sekarang juga mencakup gaji dan penyesuaian. Kalimat yang sudah diubah perusahaan dibiarkan."""
    cr.execute("""
        UPDATE hr_payroll_warning w
           SET description = (SELECT jsonb_object_agg(key, 'Cuti, gaji, atau penyesuaian berubah setelah slip gaji divalidasi.') FROM jsonb_object_keys(w.description) AS key)
          FROM ir_model_data d
         WHERE d.module = 'clickerp_payroll' AND d.name = 'warning_leave_modified' AND d.res_id = w.id
           AND w.description ->> 'en_US' = 'Cuti disetujui setelah slip gaji divalidasi.'""")

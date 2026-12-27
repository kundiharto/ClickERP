def migrate(cr, version):
    """Shift yang sudah terbit dianggap sudah diketahui orangnya; hanya perubahan sesudah ini yang ditandai "Belum Dikabarkan"."""
    cr.execute("""
        UPDATE clickerp_planning_slot
           SET told_employee_id = employee_id, told_role_id = role_id, told_start = start_datetime, told_end = end_datetime, needs_notice = FALSE
         WHERE state = 'published' AND told_start IS NULL""")

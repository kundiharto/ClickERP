"""Tingkat dan tanggal pengingat menjadi per perusahaan. Nilai lama dipindahkan, supaya surat yang sudah terkirim tidak terkirim lagi."""


def _udt(cr, column):
    cr.execute("SELECT udt_name FROM information_schema.columns WHERE table_name = 'res_partner' AND column_name = %s", [column])
    return (cr.fetchone() or [None])[0]


def migrate(cr, version):
    if _udt(cr, 'followup_line_id') != 'int4' or _udt(cr, 'followup_next_action_date') != 'date':
        return
    cr.execute("""
        ALTER TABLE res_partner DROP CONSTRAINT IF EXISTS res_partner_followup_line_id_fkey;
        ALTER TABLE res_partner RENAME COLUMN followup_line_id TO followup_line_old;
        ALTER TABLE res_partner RENAME COLUMN followup_next_action_date TO followup_date_old;
        ALTER TABLE res_partner ADD COLUMN followup_line_id jsonb, ADD COLUMN followup_next_action_date jsonb""")
    # Tanggal tanpa tingkat tidak menyebut perusahaannya, jadi ditahan di semua perusahaan yang bisa melihat pelanggannya: lebih baik menunggu daripada menagih lebih awal.
    cr.execute("""
        UPDATE res_partner p
           SET followup_line_id = CASE WHEN l.id IS NOT NULL THEN jsonb_build_object(l.company_id::text, l.id) END,
               followup_next_action_date = CASE
                    WHEN p.followup_date_old IS NULL THEN NULL
                    WHEN COALESCE(l.company_id, p.company_id) IS NOT NULL THEN jsonb_build_object(COALESCE(l.company_id, p.company_id)::text, p.followup_date_old)
                    ELSE (SELECT jsonb_object_agg(c.id::text, p.followup_date_old) FROM res_company c) END
          FROM res_partner q LEFT JOIN clickerp_followup_line l ON l.id = q.followup_line_old
         WHERE q.id = p.id AND (p.followup_line_old IS NOT NULL OR p.followup_date_old IS NOT NULL)""")
    cr.execute("ALTER TABLE res_partner DROP COLUMN followup_line_old, DROP COLUMN followup_date_old")

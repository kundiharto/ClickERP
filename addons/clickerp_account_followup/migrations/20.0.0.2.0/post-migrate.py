"""Nama perusahaan di surat pengingat mengikuti perusahaan yang menagih. Datanya noupdate, jadi hanya bagian itu yang diganti; sunting lain dari pengguna tetap."""
OLD = 'object.company_id.name or user.company_id.name'
NEW = "ctx.get('followup_company') or " + OLD


def migrate(cr, version):
    cr.execute("""
        UPDATE mail_template t
           SET subject = replace(t.subject::text, %(old)s, %(new)s)::jsonb, body_html = replace(t.body_html::text, %(old)s, %(new)s)::jsonb
          FROM ir_model_data d
         WHERE d.model = 'mail.template' AND d.module = 'clickerp_account_followup' AND d.name = 'mail_template_followup' AND d.res_id = t.id
           AND t.subject::text || t.body_html::text NOT LIKE '%%followup_company%%'""", {'old': OLD, 'new': NEW})

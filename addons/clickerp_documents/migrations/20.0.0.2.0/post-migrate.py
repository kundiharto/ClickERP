from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Salinan lampiran yang sudah ada ikut izin data asalnya, dan sub-folder otomatis tidak lagi milik pengunggah pertamanya."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    # Lampiran yang sudah dihapus tidak lagi tertaut, tetapi salinannya masih ada di Sampah. Data SDM selalu ikut, dari mana pun asalnya.
    cr.execute("""
        UPDATE clickerp_documents_document d SET follow_source = TRUE
         WHERE d.res_model IS NOT NULL AND d.res_id IS NOT NULL
           AND (d.source_attachment_id IS NOT NULL
                OR d.res_model LIKE 'hr.%%' OR d.res_model LIKE 'hcm.%%'
                OR (d.active IS NOT TRUE AND d.res_model IN (SELECT res_model FROM clickerp_documents_central)))
        RETURNING d.id, d.folder_id""")
    rows = cr.fetchall()
    env.invalidate_all()
    docs = env['clickerp.documents.document'].browse([row[0] for row in rows])
    rules = env['clickerp.documents.central'].search([('group_field', '!=', False)])
    folders = env['clickerp.documents.folder'].browse({row[1] for row in rows}).filtered(lambda f: f.parent_id in rules.folder_id)
    for folder in folders:
        folder.write({'auto_created': True, 'owner_id': folder.parent_id.owner_id.id})
    for name in ('viewer_ids', 'editor_ids'):
        env.add_to_compute(docs._fields[name], docs)
    env.flush_all()

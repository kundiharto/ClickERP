def migrate(cr, version):
    """Templat bawaan bersifat noupdate: beri penanda SOP pada templat SOP yang sudah terpasang. Artikel yang sudah dibuat darinya tidak diubah."""
    cr.execute("""
        UPDATE clickerp_knowledge_article a SET sop_template = TRUE
          FROM ir_model_data d
         WHERE d.module = 'clickerp_knowledge' AND d.name = 'template_sop' AND d.model = 'clickerp.knowledge.article' AND d.res_id = a.id
    """)

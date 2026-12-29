"""Tingkat tampilan field (standar ZERO-FRICTION DATA ENTRY): primary selalu terlihat saat membuat; secondary sering terisi otomatis;
advanced jarang disentuh. Wajib saat draf maksimal 5; syarat lain baru berlaku pada tahapnya."""
UI_TIERS = {
    'pi.content': {'primary': ['title', 'type', 'product_ids'], 'secondary': ['website_ids', 'planned_date', 'owner_id', 'keywords'],
                   'advanced': ['asset_ids', 'article_ids', 'due_date', 'company_id']},
    'pi.website': {'primary': ['name', 'base_url'], 'secondary': ['cms_type', 'owner_id', 'check_links'],
                   'advanced': ['article_path', 'language', 'unverified_policy', 'company_id']},
    'pi.product.website': {'primary': ['product_tmpl_id', 'website_id', 'url'], 'secondary': ['intent', 'intent_reason'], 'advanced': ['slug', 'note']},
    'pi.publication': {'primary': ['content_version_id', 'website_id', 'url'], 'secondary': ['planned_date'], 'advanced': []},
}
REQUIRED_AT_DRAFT = {'pi.content': ['title'], 'pi.website': ['name', 'base_url'], 'pi.product.website': ['product_tmpl_id', 'website_id'],
                     'pi.publication': ['content_version_id', 'website_id']}
REQUIRED_ON_STAGE = {
    'pi.content.plan': 'rencana terbit',
    'pi.content.submit': 'isi konten; versi penawaran bila memuat harga; produk disetujui; aset disetujui',
    'pi.content.schedule': 'website tujuan',
    'pi.publication.publish': 'URL pada domain website; sumber masih sah',
}

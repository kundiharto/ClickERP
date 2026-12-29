"""Tingkat tampilan field (ui_tier) — standar ZERO-FRICTION DATA ENTRY.
primary = selalu terlihat saat membuat; secondary = tampil tetapi sering terisi otomatis/bawaan; advanced = jarang disentuh.
`REQUIRED_AT_DRAFT` = field wajib saat Create/Draft (maks 5); syarat lain baru berlaku pada tahap: lihat `REQUIRED_ON_STAGE`."""
UI_TIERS = {
    'pi.creative.request': {
        'primary': ['title', 'type', 'product_ids'],
        'secondary': ['due_date', 'priority', 'assignee_id', 'requester_id', 'sample_available'],
        'advanced': ['dependency_manual', 'color', 'company_id'],
    },
    'pi.creative.brief': {
        'primary': ['audience', 'key_message'],
        'secondary': ['channels', 'format_note', 'includes_price', 'claim_ids', 'source_asset_ids'],
        'advanced': ['prohibitions', 'references'],
    },
    'pi.catalog': {
        'primary': ['title', 'product_ids'],
        'secondary': ['kind', 'layout', 'with_prices', 'asset_id', 'request_id'],
        'advanced': ['company_id'],
    },
}
REQUIRED_AT_DRAFT = {'pi.creative.request': ['title'], 'pi.creative.brief': [], 'pi.catalog': ['title']}
REQUIRED_ON_STAGE = {
    'pi.creative.request.start': 'brief siap + minimal satu produk + syarat komersial (penghalang)',
    'pi.creative.request.review': 'minimal satu aset hasil',
    'pi.creative.brief.ready': 'audiens + pesan utama + produk pada permintaan',
    'pi.catalog.compile': 'minimal satu produk',
    'pi.catalog.release': 'berkas katalog (aset) disetujui',
}

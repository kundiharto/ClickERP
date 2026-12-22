from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_asset_spec_stale', ['clickerp.documents.document'])
def pi_asset_spec_stale(env):
    domain = [('pi_spec_stale', '=', True), ('pi_creative_state', '!=', 'retired')]
    count = env['clickerp.documents.document'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} aset kreatif perlu diperiksa karena spesifikasi produk berubah', 'Buka aset, cocokkan dengan spesifikasi terbaru, lalu unggah versi baru atau tandai sudah diperiksa.',
                   'warning', 'clickerp.documents.document', domain, count)


@rule('pi_asset_retired_unrenewed', ['clickerp.documents.document'])
def pi_asset_retired_unrenewed(env):
    domain = [('pi_creative_state', '=', 'retired'), ('pi_priced', '=', True), ('pi_product_ids.pi_state', '=', 'active')]
    count = env['clickerp.documents.document'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} aset ber-harga dipensiunkan dan produknya masih aktif', 'Perbarui aset dengan harga terbaru: buka aset, klik "Buka Kembali sebagai Draf", unggah versi baru, lalu ajukan.',
                   'info', 'clickerp.documents.document', domain, count)


@rule('pi_asset_claims_unchecked', ['clickerp.documents.document'])
def pi_asset_claims_unchecked(env):
    domain = [('pi_creative_state', '=', 'approved'), ('pi_claims_text', '!=', False), ('pi_claims_checked', '=', False)]
    count = env['clickerp.documents.document'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} aset disetujui memuat klaim yang belum diperiksa', 'Pemeriksaan klaim tidak diwajibkan, tetapi dianjurkan: minta Verifikator Teknis mencocokkan klaim dengan datasheet.',
                   'info', 'clickerp.documents.document', domain, count)


@rule('pi_creative_blocked', ['pi.creative.request'])
def pi_creative_blocked(env):
    domain = [('state', '=', 'brief_ready')]
    requests = env['pi.creative.request'].search(domain)
    waiting = requests.filtered('blocker')
    if not waiting:
        return None
    return _result(f'{len(waiting)} permintaan kreatif siap dimulai tetapi tertahan', 'Buka permintaan dan baca "Penghalang": biasanya menunggu persetujuan teknis atau harga jual.',
                   'info', 'pi.creative.request', [('id', 'in', waiting.ids)], len(waiting))

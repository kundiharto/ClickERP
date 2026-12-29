from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_content_stale', ['pi.content'])
def pi_content_stale(env):
    domain = [('state', '=', 'update_needed')]
    count = env['pi.content'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} konten perlu diperbarui karena sumbernya berubah',
                   'Buka konten, baca "Alasan Perlu Diperbarui", lalu klik "Buat Versi Baru".', 'info', 'pi.content', domain, count)


@rule('pi_publication_broken', ['pi.publication'])
def pi_publication_broken(env):
    domain = [('state', '=', 'broken')]
    count = env['pi.publication'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} publikasi memiliki tautan rusak', 'Buka publikasi, perbaiki URL atau halamannya, lalu klik "Periksa Sekarang".',
                   'warning', 'pi.publication', domain, count)


@rule('pi_product_link_broken', ['pi.product.website'])
def pi_product_link_broken(env):
    domain = [('link_state', '=', 'broken')]
    count = env['pi.product.website'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} halaman produk tidak dapat dibuka', 'Perbaiki URL di Halaman Produk, lalu klik "Periksa Sekarang".',
                   'warning', 'pi.product.website', domain, count)


@rule('pi_presence_missing', ['pi.product.website'])
def pi_presence_missing(env):
    mappings = env['pi.product.website'].search([('intent', '=', 'publish'), ('url', '=', False)])
    missing = mappings.filtered(lambda m: not env['pi.publication'].search_count(
        [('website_id', '=', m.website_id.id), ('content_id.product_ids', 'in', m.product_tmpl_id.id), ('state', 'in', ('published', 'stale', 'broken'))]))
    if not missing:
        return None
    return _result(f'{len(missing)} produk belum tampil di website targetnya', 'Terbitkan halamannya lalu catat URL-nya.',
                   'info', 'pi.product.website', [('id', 'in', missing.ids)], len(missing))


def _excluded_live(env):
    """Halaman yang tayang padahal produknya dilarang di website itu: larangannya ditulis sebelum penahannya ada. Yang baru langsung diminta ditarik."""
    rows = env['pi.product.website'].search([('intent', '=', 'do_not_publish')])
    pairs = {(row.product_tmpl_id.id, row.website_id.id) for row in rows}
    live = env['pi.publication'].search([('state', 'in', ('published', 'stale', 'broken')), ('website_id', 'in', rows.website_id.ids),
                                         ('content_id.product_ids', 'in', rows.product_tmpl_id.ids)]) if rows else env['pi.publication']
    return live.with_context(active_test=False).filtered(lambda p: any((product, p.website_id.id) in pairs for product in p.content_id.product_ids.ids))


@rule('pi_unpublish_pending', ['pi.publication'])
def pi_unpublish_pending(env):
    excluded = _excluded_live(env)
    found = env['pi.publication'].search([('state', '=', 'unpublish_requested')]) | excluded
    if not found:
        return None
    body = 'Hapus atau sembunyikan halamannya, lalu klik "Sudah Ditarik".'
    if excluded:
        body += f' {len(excluded)} di antaranya masih tayang padahal produknya tidak boleh tampil di website itu: klik "Minta Ditarik" dulu.'
    return _result(f'{len(found)} halaman menunggu ditarik dari website', body, 'warning', 'pi.publication', [('id', 'in', found.ids)], len(found))

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_dossier_incomplete', ['product.template', 'pi.product.spec'])
def pi_dossier_incomplete(env):
    domain = [('pi_state', '=', 'active'), ('sale_ok', '=', True), ('pi_dossier_score', '<', 50)]
    count = env['product.template'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} produk aktif punya dossier kurang dari 50% lengkap', 'Lengkapi spesifikasi inti, dokumen, dan aplikasi/FAQ supaya mudah dicocokkan dan ditawarkan.',
                   'info', 'product.template', domain, count)


@rule('pi_spec_impact_open', ['pi.spec.impact'])
def pi_spec_impact_open(env):
    domain = [('state', '=', 'open')]
    count = env['pi.spec.impact'].search_count(domain)
    if not count:
        return None
    return _result(f'{count} penawaran terbuka perlu diperiksa karena spesifikasi produk berubah', 'Buka daftar dampak, periksa isi penawaran, lalu tandai sudah diperiksa.',
                   'warning', 'pi.spec.impact', domain, count)

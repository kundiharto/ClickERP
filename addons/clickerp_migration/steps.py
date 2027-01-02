"""Langkah di Pemandu Persiapan."""
from odoo.addons.clickerp_setup.registry import DONE, MISSING, OFF, REVIEW, step


@step('connections.migration', 'connections', 'Pindah dari sistem lama', why='Pelanggan, vendor, dan riwayatnya bisa diambil sendiri dari Odoo 15.', who='Administrator', groups=['base.group_system'],
      needs=['clickerp.migration'], open='clickerp_migration.action_start')
def _migration(env, company):
    mine = env['clickerp.migration'].search([('company_id', '=', company.id)], limit=1)
    if not mine or mine.state in ('open', 'linked'):
        return OFF if env['clickerp.migration']._used_already() else (MISSING, env._('Belum dimulai. Lewati bila mulai dari kosong.') if not mine else env._('Sudah tersambung, datanya belum diambil.'))
    if mine.state == 'done':
        return DONE
    waiting = env['clickerp.migration.question'].search_count([('migration_id', '=', mine.id), ('state', '=', 'open')])
    return REVIEW, env._('%s pertanyaan di Meja Konfirmasi belum dijawab.', waiting) if waiting else env._('Datanya sudah diambil dan menunggu disahkan.')

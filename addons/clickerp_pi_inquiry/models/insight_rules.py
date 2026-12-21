from datetime import timedelta

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_inquiry_unprocessed', ['pi.inquiry'])
def pi_inquiry_unprocessed(env):
    domain = [('state', '=', 'new'), ('create_date', '<', env.cr.now() - timedelta(days=1)),
              '|', ('owner_id', '=', env.uid), ('requester_id', '=', env.uid)]
    records = env['pi.inquiry'].search(domain)
    if not records:
        return None
    return _result(f'{len(records)} inquiry belum dicocokkan lebih dari 24 jam', 'Buka lalu klik "Cocokkan Produk".', 'warning',
                   'pi.inquiry', [('id', 'in', records.ids)], len(records))


@rule('pi_unmatched_demand', ['pi.inquiry.line'])
def pi_unmatched_demand(env):
    domain = [('match_status', '=', 'unmatched'), ('discovery_task_id', '=', False),
              ('inquiry_id.state', 'not in', ('lost', 'cancelled', 'won'))]
    lines = env['pi.inquiry.line'].search(domain)
    if not lines:
        return None
    return _result(f'{len(lines)} permintaan produk belum ada barangnya dan belum dicari',
                   'Buka "Permintaan Tak Terpenuhi" lalu klik "Minta Discovery".', 'warning', 'pi.inquiry.line', domain, len(lines))

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('currency_feed_problem', ['clickerp.currency.feed'])
def currency_feed_problem(env):
    domain = [('state', '=', 'problem')]
    feeds = env['clickerp.currency.feed'].search(domain)
    if not feeds:
        return None
    return _result('Kurs otomatis perlu diperiksa', feeds[0].message or 'Buka Kurs Otomatis untuk melihat sebabnya.', 'warning',
                   'clickerp.currency.feed', domain, len(feeds))

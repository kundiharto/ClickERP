from odoo import fields, models, tools


class AllocationCompare(models.Model):
    """Tiap Inquiry yang diusulkan muncul dua kali: menurut kenyataannya, dan menurut usulan sistem."""
    _name = 'clickerp.allocation.compare'
    _description = 'Perbandingan Pembagian'
    _auto = False
    _order = 'asked_on desc, id'
    _depends = {'clickerp.allocation.decision': ['inquiry_id', 'company_id', 'asked_at', 'outcome', 'picked_id', 'handler_id'], 'pi.inquiry': ['state']}

    decision_id = fields.Many2one('clickerp.allocation.decision', 'Usulan', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)
    asked_on = fields.Datetime('Masuk', readonly=True)
    side = fields.Selection([('actual', 'Kenyataan'), ('proposed', 'Usulan Sistem')], 'Menurut', readonly=True)
    user_id = fields.Many2one('res.users', 'Sales', readonly=True)
    outcome = fields.Selection([('picked', 'Dibagi'), ('owned', 'Tetap ke PJ-nya'), ('project', 'Ke PJ Proyek'), ('nobody', 'Belum Ada yang Bisa')], 'Hasil', readonly=True)
    count = fields.Integer('Jumlah', readonly=True)
    won = fields.Integer('Menang', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""CREATE VIEW clickerp_allocation_compare AS
            SELECT d.id * 2 AS id, d.id AS decision_id, d.company_id, d.asked_at AS asked_on, 'actual' AS side, d.handler_id AS user_id, d.outcome, 1 AS count, CASE WHEN i.state = 'won' THEN 1 ELSE 0 END AS won
              FROM clickerp_allocation_decision d JOIN pi_inquiry i ON i.id = d.inquiry_id WHERE d.outcome != 'error'
            UNION ALL
            SELECT d.id * 2 + 1, d.id, d.company_id, d.asked_at, 'proposed', d.picked_id, d.outcome, 1, 0 FROM clickerp_allocation_decision d WHERE d.outcome != 'error'""")

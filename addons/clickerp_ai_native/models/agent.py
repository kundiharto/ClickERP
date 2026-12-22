"""Agen: paket tindakan (satu persetujuan untuk banyak langkah) dan otonomi terbatas per kebijakan.

Aturan keselamatan (jangan dilonggarkan tanpa keputusan pemilik):
- otonomi mati secara bawaan: parameter global `clickerp_agent.auto_enabled` + mode `auto` per kebijakan;
- langkah selalu dijalankan dengan hak PENGGUNA (pengguna layanan non-administrator), tanpa sudo; aturan persetujuan/gerbang tetap berlaku;
- hanya metode pada daftar putih AI; ada batas nominal, jumlah per eksekusi, dan batas harian;
- semua jejak tercatat (usulan paket + log audit); langkah yang dapat dibalik punya tombol Batalkan.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import (
    METHOD_LABELS, METHOD_WHITELIST, ToolError, _blocked, _check_values, _get_model, _propose, register_tool)

_logger = logging.getLogger(__name__)

MAX_STEPS = 20
UNDO_METHODS = {('sale.order', 'action_confirm'): 'action_cancel', ('account.move', 'action_post'): 'button_draft'}


# ---------------------------------------------------------------------- eksekusi satu langkah
def execute_step(env, step):
    """Jalankan satu langkah dengan env pemanggil (hak akses berlaku). Melempar galat bila gagal atau tidak tuntas."""
    kind, model = step.get('kind'), step.get('model')
    if model not in env or _blocked(model):
        raise UserError(env._('Model tidak diizinkan.'))
    Model = env[model]
    if kind == 'create':
        rec = Model.with_context(partner_dedupe_enforce=True).create(step.get('values') or {})
        return env._('Dibuat: %s', rec.display_name)
    ids = step.get('res_ids') or []
    recs = Model.browse(ids).exists()
    if not ids or len(recs) != len(ids):
        raise UserError(env._('Sebagian rekaman sudah tidak ada.'))
    if kind == 'write':
        recs.write(step.get('values') or {})
        return env._('Diubah: %s', ', '.join(recs.mapped('display_name')[:3]))
    if kind == 'method':
        if step.get('method') not in METHOD_WHITELIST.get(model, ()):
            raise UserError(env._('Metode tidak diizinkan.'))
        getattr(recs, step['method'])()
        expect = step.get('expect')
        if expect:
            recs.invalidate_recordset([expect['field']])
            if any(r[expect['field']] not in expect['in'] for r in recs):
                raise UserError(env._('Langkah %(m)s pada %(r)s tidak tuntas.', m=step['method'], r=', '.join(recs.mapped('display_name')[:3])))
        return env._('%(m)s: %(r)s', m=step['method'], r=', '.join(recs.mapped('display_name')[:3]))
    raise UserError(env._('Jenis langkah tidak dikenal.'))


# ---------------------------------------------------------------------- alat: usulkan paket
def tool_propose_plan(env, args, ctx):
    steps = args.get('steps')
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ToolError(f'steps harus berisi 1–{MAX_STEPS} langkah.')
    clean = []
    for i, s in enumerate(steps, 1):
        kind, model = s.get('kind'), s.get('model')
        if kind == 'create':
            Model = _get_model(env, model, 'create')
            _check_values(Model, s.get('values'))
            clean.append({'kind': 'create', 'model': model, 'values': s['values'], 'reason': s.get('reason') or ''})
            continue
        if kind not in ('write', 'method'):
            raise ToolError(f'Langkah {i}: kind harus create, write, atau method.')
        Model = _get_model(env, model, 'write')
        ids = [int(x) for x in (s.get('ids') or [])][:50]
        recs = Model.browse(ids).exists()
        if not ids or len(recs) != len(ids):
            raise ToolError(f'Langkah {i}: ids kosong, tidak ada, atau tidak boleh Anda ubah.')
        recs.check_access('write')
        if kind == 'write':
            _check_values(Model, s.get('values'))
            clean.append({'kind': 'write', 'model': model, 'res_ids': ids, 'values': s['values'], 'reason': s.get('reason') or ''})
        else:
            if s.get('method') not in METHOD_WHITELIST.get(model, ()):
                raise ToolError(f"Langkah {i}: metode '{s.get('method')}' tidak ada di daftar putih untuk {model}.")
            clean.append({'kind': 'method', 'model': model, 'res_ids': ids, 'method': s['method'], 'reason': s.get('reason') or ''})
    title = (args.get('title') or 'Paket tindakan')[:120]
    return _propose(env, ctx, 'plan', 'paket', f"Paket “{title}” ({len(clean)} langkah): {args.get('reason') or ''}", steps=clean)


register_tool('propose_plan', tool_propose_plan,
              'USULKAN paket beberapa langkah sekaligus (maks 20; create/write/method pada daftar putih) agar pengguna cukup menyetujui satu kali. '
              'Dijalankan berurutan dalam satu transaksi: bila satu langkah gagal, semuanya dibatalkan.',
              {'type': 'object', 'properties': {
                  'title': {'type': 'string'}, 'reason': {'type': 'string'},
                  'steps': {'type': 'array', 'items': {'type': 'object', 'properties': {
                      'kind': {'type': 'string'}, 'model': {'type': 'string'}, 'ids': {'type': 'array', 'items': {'type': 'integer'}},
                      'values': {'type': 'object'}, 'method': {'type': 'string'}, 'reason': {'type': 'string'}}}}},
               'required': ['title', 'reason', 'steps']}, proposes=True)


class AiAction(models.Model):
    _inherit = 'clickerp.ai.action'

    kind = fields.Selection(selection_add=[('plan', 'Paket tindakan')], ondelete={'plan': 'cascade'})
    steps = fields.Json('Langkah')
    policy_id = fields.Many2one('clickerp.agent.policy', string='Kebijakan agen', ondelete='set null', index=True)
    auto_run = fields.Boolean('Dijalankan otomatis oleh agen', readonly=True)
    undone = fields.Boolean('Sudah dibatalkan', readonly=True)

    @api.depends('steps')
    def _compute_detail_html(self):
        super()._compute_detail_html()

    def _detail_html(self):
        from markupsafe import Markup, escape
        if self.kind != 'plan':
            return super()._detail_html()
        rows = Markup('')
        for i, s in enumerate(self.steps or [], 1):
            names = ''
            if s.get('model') in self.env and s.get('res_ids'):
                names = ', '.join(self.env[s['model']].browse(s['res_ids']).exists().mapped('display_name')[:5])
            what = {'method': METHOD_LABELS.get(s.get('method'), 'Jalankan %s' % s.get('method')), 'write': 'Ubah data', 'create': 'Buat data baru'}.get(s.get('kind'), '?')
            rows += Markup('<tr><td>%s</td><td><b>%s</b> pada <code>%s</code> %s</td><td>%s</td></tr>') % (
                i, what, s.get('model'), names, s.get('reason') or '')
        return Markup('<p>Semua langkah dijalankan <b>berurutan dalam satu transaksi</b>: jika satu gagal, tidak ada yang berubah.</p>'
                      '<table class="table table-sm"><thead><tr><th>#</th><th>Tindakan</th><th>Alasan</th></tr></thead><tbody>%s</tbody></table>') % rows

    def _ui(self):
        res = super()._ui()
        if self.kind == 'plan':
            import json
            res['detail'] = json.dumps({'langkah': self.steps or []}, ensure_ascii=False, default=str)
        return res

    def _execute(self):
        if self.kind == 'plan':
            return self._execute_plan()
        return super()._execute()

    def _execute_plan(self):
        """Semua langkah dalam satu transaksi (dibungkus savepoint oleh action_approve): satu gagal → semua batal."""
        steps = self.steps or []
        if not steps:
            raise UserError(self.env._('Paket kosong.'))
        done = [execute_step(self.env, s) for s in steps]
        return f'{len(done)} langkah terlaksana: ' + '; '.join(done)[:380]

    def action_undo_plan(self):
        """Batalkan paket yang sudah terlaksana untuk langkah yang punya padanan pembalik (konfirmasi→batal, posting→draf)."""
        self.ensure_one()
        if self.kind != 'plan' or self.state != 'done' or self.undone:
            raise UserError(self.env._('Hanya paket terlaksana yang belum dibatalkan yang dapat dibatalkan.'))
        if self.user_id != self.env.user and not self.env.user.has_group('clickerp_ai_native.group_agent_manager'):
            raise AccessError(self.env._('Hanya pemilik paket atau pengelola agen yang dapat membatalkan.'))
        undone = 0
        with self.env.cr.savepoint():
            for s in reversed(self.steps or []):
                back = UNDO_METHODS.get((s.get('model'), s.get('method')))
                if s.get('kind') == 'method' and back:
                    getattr(self.env[s['model']].browse(s['res_ids']).exists(), back)()
                    undone += 1
        self.sudo().write({'undone': True, 'result': (self.result or '')[:400] + f' | dibatalkan {undone} langkah'})
        self.env['clickerp.ai.log']._record(self.conversation_id, 'action_approved', 'undo_plan', {'id': self.id}, f'dibatalkan {undone} langkah')
        return True


class AiLog(models.Model):
    _inherit = 'clickerp.ai.log'

    kind = fields.Selection(selection_add=[('agent_auto', 'Agen berjalan otomatis')], ondelete={'agent_auto': 'cascade'})


class AiConversation(models.Model):
    _inherit = 'clickerp.ai.conversation'

    def _system_prompt(self):
        return super()._system_prompt() + (
            '\n\nKemampuan analitik: gunakan forecast_series (penjualan/pembelian/dll per bulan), forecast_cashflow (arus kas mingguan), '
            'stock_cover (risiko kehabisan stok), payment_profile (kebiasaan bayar pelanggan), dan list_anomalies (kejanggalan). '
            'Sebut metode dan tingkat keyakinan hasil prakiraan, jangan menyatakannya pasti. '
            'Untuk beberapa langkah yang saling terkait gunakan propose_plan (satu persetujuan, satu transaksi) alih-alih banyak usulan terpisah.')


# ---------------------------------------------------------------------- kebijakan agen
def _company_amount(rec, field='amount_total'):
    cur = rec.currency_id
    company = rec.company_id
    return cur._convert(rec[field], company.currency_id, company, fields.Date.context_today(rec)) if cur else rec[field]


def _pb_confirm_small_quotations(env, policy):
    today = fields.Date.context_today(env['sale.order'])
    orders = env['sale.order'].search([('state', 'in', ('draft', 'sent')), ('company_id', '=', policy.company_id.id),
                                       '|', ('validity_date', '=', False), ('validity_date', '>=', today)], order='amount_total', limit=200)
    orders = orders.filtered(lambda o: o.order_line and _company_amount(o) <= policy.max_amount)
    partners = orders.partner_id.commercial_partner_id.ids
    overdue = set()
    if partners:
        rows = env['account.move']._read_group([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
                                                ('invoice_date_due', '<', today), ('commercial_partner_id', 'in', partners)], ['commercial_partner_id'], ['__count'])
        overdue = {p.id for p, _c in rows}
    return [{'kind': 'method', 'model': 'sale.order', 'res_ids': [o.id], 'method': 'action_confirm', 'amount': _company_amount(o),
             'expect': {'field': 'state', 'in': ['sale', 'done']}, 'reason': f'Penawaran kecil {o.name} dari pelanggan tanpa tunggakan'}
            for o in orders if o.partner_id.commercial_partner_id.id not in overdue]


def _pb_post_clean_vendor_bills(env, policy):
    Move = env['account.move']
    bills = Move.search([('move_type', '=', 'in_invoice'), ('state', '=', 'draft'), ('company_id', '=', policy.company_id.id),
                         ('partner_id', '!=', False), ('invoice_date', '!=', False)], order='amount_total', limit=200)
    out = []
    for b in bills:
        if not b.invoice_line_ids or _company_amount(b) > policy.max_amount:
            continue
        dup = Move.search_count([('id', '!=', b.id), ('move_type', '=', 'in_invoice'), ('state', '!=', 'cancel'), ('partner_id', '=', b.partner_id.id),
                                 ('amount_total', '=', b.amount_total), ('invoice_date', '>=', b.invoice_date - timedelta(days=7)),
                                 ('invoice_date', '<=', b.invoice_date + timedelta(days=7))])
        flagged = env['clickerp.anomaly'].sudo().search_count([('res_model', '=', 'account.move'), ('res_id', '=', b.id), ('state', '=', 'open')]) \
            if 'clickerp.anomaly' in env else 0
        if dup or flagged:
            continue
        out.append({'kind': 'method', 'model': 'account.move', 'res_ids': [b.id], 'method': 'action_post', 'amount': _company_amount(b),
                    'expect': {'field': 'state', 'in': ['posted']}, 'reason': f'Tagihan {b.partner_id.display_name} bersih (tanpa duplikat/anomali)'})
    return out


def _pb_approve_small_rfq(env, policy):
    pos = env['purchase.order'].search([('state', '=', 'to approve'), ('company_id', '=', policy.company_id.id)], order='amount_total', limit=200)
    return [{'kind': 'method', 'model': 'purchase.order', 'res_ids': [p.id], 'method': 'button_approve', 'amount': _company_amount(p),
             'expect': {'field': 'state', 'in': ['purchase', 'done']}, 'reason': f'Pembelian kecil {p.name}'}
            for p in pos if _company_amount(p) <= policy.max_amount]


def _pb_validate_ready_pickings(env, policy):
    picks = env['stock.picking'].search([('state', '=', 'assigned'), ('picking_type_code', 'in', ('incoming', 'outgoing')),
                                         ('company_id', '=', policy.company_id.id)], limit=200)
    return [{'kind': 'method', 'model': 'stock.picking', 'res_ids': [p.id], 'method': 'button_validate', 'amount': 0.0,
             'expect': {'field': 'state', 'in': ['done']}, 'reason': f'{p.name} siap dan terpenuhi penuh'}
            for p in picks if p.move_ids and all(m.quantity >= m.product_uom_qty for m in p.move_ids)]


PLAYBOOKS = {
    'confirm_small_quotations': ('Konfirmasi penawaran kecil (pelanggan tanpa tunggakan)', _pb_confirm_small_quotations),
    'post_clean_vendor_bills': ('Posting tagihan vendor bersih (tanpa duplikat/anomali)', _pb_post_clean_vendor_bills),
    'approve_small_rfq': ('Setujui pembelian kecil', _pb_approve_small_rfq),
    'validate_ready_pickings': ('Validasi pengiriman/penerimaan yang terpenuhi penuh', _pb_validate_ready_pickings),
}


class AgentPolicy(models.Model):
    _name = 'clickerp.agent.policy'
    _description = 'Kebijakan agen'
    _order = 'name'

    name = fields.Char('Nama', required=True)
    active = fields.Boolean('Aktif', default=True)
    code = fields.Selection([(k, v[0]) for k, v in PLAYBOOKS.items()], 'Skenario', required=True)
    mode = fields.Selection([('off', 'Mati'), ('propose', 'Usulkan paket (disetujui pemilik)'), ('auto', 'Otomatis (terbatas)')],
                            default='off', required=True)
    owner_id = fields.Many2one('res.users', 'Pemilik/Penyetuju', required=True, default=lambda s: s.env.user)
    service_user_id = fields.Many2one('res.users', 'Pengguna layanan', help='Akun non-administrator yang haknya dipakai agen saat mode otomatis.')
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    max_amount = fields.Float('Batas nominal per rekaman', default=5_000_000.0)
    max_records = fields.Integer('Maks rekaman per eksekusi', default=10)
    daily_cap = fields.Integer('Batas langkah per hari', default=20)
    last_run = fields.Datetime('Terakhir Berjalan', readonly=True)
    last_result = fields.Char('Hasil Terakhir', readonly=True)

    @api.constrains('mode', 'service_user_id')
    def _check_auto(self):
        for p in self:
            if p.mode != 'auto':
                continue
            u = p.service_user_id
            if not u:
                raise ValidationError(self.env._('Mode otomatis memerlukan pengguna layanan.'))
            if u.share or u.id == 1 or u.has_group('base.group_system'):
                raise ValidationError(self.env._('Pengguna layanan harus pengguna internal non-administrator.'))
            if u.has_group('clickerp_ai_native.group_agent_manager'):
                raise ValidationError(self.env._('Pengguna layanan tidak boleh sekaligus Pengelola Agen.'))

    @api.constrains('max_amount', 'max_records', 'daily_cap')
    def _check_limits(self):
        for p in self:
            if p.max_amount < 0 or p.max_records < 1 or p.daily_cap < 1:
                raise ValidationError(self.env._('Batas harus positif.'))

    # ---- eksekusi
    def _candidates(self, env, limit):
        return PLAYBOOKS[self.code][1](env, self)[:limit]

    def _env_for(self, user):
        return self.env(user=user.id, context=dict(self.env.context, allowed_company_ids=[self.company_id.id]))

    def action_preview(self):
        """Tampilkan kandidat tanpa mengubah apa pun."""
        self.ensure_one()
        env = self._env_for(self.service_user_id if self.mode == 'auto' and self.service_user_id else self.owner_id)
        cands = self._candidates(env, self.max_records)
        msg = self.env._('%(n)s kandidat. ', n=len(cands)) + '; '.join(c['reason'] for c in cands[:5])
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': self.name, 'message': msg, 'sticky': False}}

    def action_run_now(self):
        for p in self:
            p.run()
        return True

    @api.model
    def _cron_run(self):
        for p in self.search([('mode', '!=', 'off')]):
            try:
                with self.env.cr.savepoint():
                    p.run()
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Kebijakan agen %s gagal', p.id)

    def _agent_conversation(self):
        Conv = self.env['clickerp.ai.conversation'].sudo()
        conv = Conv.search([('user_id', '=', self.owner_id.id), ('name', '=', 'Agen ClickERP')], limit=1)
        return conv or Conv.create({'name': 'Agen ClickERP', 'user_id': self.owner_id.id})

    def run(self):
        self.ensure_one()
        icp = self.env['ir.config_parameter'].sudo()
        if not self.active or self.mode == 'off':
            return self._note('Kebijakan mati.')
        if self.mode == 'auto':
            if not icp.get_bool('clickerp_agent.auto_enabled', False):
                return self._note('Otonomi dimatikan secara global (clickerp_agent.auto_enabled).')
            return self._run_auto()
        return self._run_propose()

    def _note(self, text):
        self.sudo().write({'last_run': fields.Datetime.now(), 'last_result': text[:250]})
        return text

    def _run_propose(self):
        env = self._env_for(self.owner_id)
        pending = self.env['clickerp.ai.action'].sudo().search_count([('policy_id', '=', self.id), ('state', '=', 'pending')])
        if pending:
            return self._note('Masih ada paket yang menunggu persetujuan.')
        try:
            cands = self._candidates(env, self.max_records)
        except AccessError:
            return self._note('Pemilik tidak punya hak membaca data skenario ini.')
        if not cands:
            return self._note('Tidak ada kandidat.')
        steps = [{k: v for k, v in c.items() if k != 'amount'} for c in cands]
        total = sum(c.get('amount', 0) for c in cands)
        self.env['clickerp.ai.action'].sudo().create({
            'conversation_id': self._agent_conversation().id, 'user_id': self.owner_id.id, 'kind': 'plan', 'model': 'paket',
            'steps': steps, 'policy_id': self.id,
            'summary': f'Agen “{self.name}”: {len(steps)} langkah (total {total:,.0f})'[:500]})
        return self._note(f'Paket {len(steps)} langkah diusulkan.')

    def _run_auto(self):
        today_start = fields.Datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        used = sum(len(a.steps or []) for a in self.env['clickerp.ai.action'].sudo().search(
            [('policy_id', '=', self.id), ('auto_run', '=', True), ('create_date', '>=', today_start)]))
        room = min(self.max_records, self.daily_cap - used)
        if room <= 0:
            return self._note('Batas harian tercapai.')
        env = self._env_for(self.service_user_id)
        try:
            cands = self._candidates(env, room)
        except AccessError:
            return self._note('Pengguna layanan tidak punya hak membaca data skenario ini.')
        done, failed, results = [], 0, []
        for c in cands:
            step = {k: v for k, v in c.items() if k != 'amount'}
            try:
                with self.env.cr.savepoint():
                    results.append(execute_step(env, step))
                done.append(step)
            except Exception as exc:  # pylint: disable=broad-except
                failed += 1
                _logger.info('Langkah agen gagal (%s): %s', self.name, exc)
        if not cands:
            return self._note('Tidak ada kandidat.')
        conv = self._agent_conversation()
        self.env['clickerp.ai.action'].sudo().create({
            'conversation_id': conv.id, 'user_id': self.owner_id.id, 'kind': 'plan', 'model': 'paket', 'steps': done, 'policy_id': self.id,
            'auto_run': True, 'state': 'done' if done else 'failed', 'executed_at': fields.Datetime.now(),
            'summary': f'Agen otomatis “{self.name}”: {len(done)} langkah terlaksana, {failed} dilewati'[:500],
            'result': ('; '.join(results))[:480]})
        self.env['clickerp.ai.log'].with_context(log_user_id=self.service_user_id.id)._record(
            conv, 'agent_auto', self.code, {'policy': self.id, 'steps': len(done), 'failed': failed}, '; '.join(results)[:300])
        return self._note(f'{len(done)} langkah terlaksana, {failed} dilewati.')

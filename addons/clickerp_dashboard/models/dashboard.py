"""Layanan dashboard utama. BACA-SAJA: menyusun tampilan menurut hak pengguna dan menjalankan widget yang terdaftar.
Yang disimpan hanya susunan kartu milik pengguna sendiri. Angka bisnis tidak pernah dibaca dengan sudo."""
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, ConcurrencyError, UserError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from .period import PERIODS, Period
from .registry import WIDGETS, can_read, usable
from .widgets_chart import SERIES, SPLITS

_logger = logging.getLogger(__name__)

# Sudut pandang: grup yang membukanya, KPI menurut prioritas, seri grafik, pembagian komposisi, daftar, dan daftar perhatian.
# `charts` = urutan kartu sesudah KPI; daftar yang tidak disebut di situ menyusul di belakangnya. Pengguna boleh mengubah urutannya sendiri.
SALES, FINANCE = 'sales_team.group_sale_salesman', ('account.group_account_invoice', 'account.group_account_readonly')
VIEWS = [
    {'id': 'company', 'label': 'Perusahaan', 'groups': None,
     'kpis': ['kpi_revenue', 'kpi_new_customers', 'kpi_sales_orders', 'kpi_operations', 'kpi_tasks', 'kpi_purchase_value', 'kpi_employees'],
     'series': ['revenue', 'sales', 'purchase', 'payment'], 'splits': ['revenue_category', 'team', 'category', 'source'],
     'lists': ['top_products', 'top_customers', 'top_vendors'], 'focus': ['attention', 'deadlines', 'approvals', 'low_stock'],
     'charts': ['forecast', 'sales_target', 'split', 'funnel', 'provinces', 'order_calendar', 'order_hours', 'goods_flow', 'team_scores', 'attention', 'trend', 'activity']},
    {'id': 'sales', 'label': 'Penjualan', 'groups': [SALES],
     'kpis': ['kpi_sales_value', 'kpi_sales_orders', 'kpi_pipeline', 'kpi_new_customers', 'kpi_tasks'],
     'series': ['sales', 'revenue'], 'splits': ['category', 'team', 'source'],
     'lists': ['top_products', 'top_customers'], 'focus': ['attention', 'deadlines', 'approvals'],
     'charts': ['funnel', 'provinces', 'trend', 'sales_target', 'forecast', 'split', 'attention', 'order_calendar', 'order_hours', 'activity']},
    {'id': 'finance', 'label': 'Keuangan', 'groups': FINANCE,
     'kpis': ['kpi_revenue', 'kpi_receivable', 'kpi_payable', 'kpi_net_payment', 'kpi_tasks'],
     'series': ['revenue', 'payment', 'purchase'], 'splits': ['revenue_category', 'purchase_category'],
     'lists': ['debtors', 'creditors'], 'focus': ['attention', 'deadlines', 'approvals'],
     'charts': ['forecast', 'sales_target', 'split', 'trend', 'attention', 'activity']},
    {'id': 'purchase', 'label': 'Pembelian', 'groups': ['purchase.group_purchase_user'],
     'kpis': ['kpi_purchase_value', 'kpi_purchase_orders', 'kpi_rfq_open', 'kpi_low_stock', 'kpi_tasks', 'kpi_operations_late'],
     'series': ['purchase'], 'splits': ['purchase_category'],
     'lists': ['top_vendors', 'top_purchased'], 'focus': ['attention', 'low_stock', 'deadlines'],
     'charts': ['trend', 'split', 'goods_flow', 'attention', 'activity']},
    {'id': 'warehouse', 'label': 'Gudang', 'groups': ['stock.group_stock_user'],
     'kpis': ['kpi_operations', 'kpi_operations_done', 'kpi_operations_late', 'kpi_low_stock', 'kpi_tasks'],
     'series': ['transfer'], 'splits': ['operation_type'],
     'lists': ['late_transfers', 'low_stock'], 'focus': ['attention', 'deadlines', 'approvals'],
     'charts': ['provinces', 'goods_flow', 'trend', 'split', 'attention', 'activity']},
    {'id': 'hr', 'label': 'SDM', 'groups': ['hr.group_hr_user'],
     'kpis': ['kpi_employees', 'kpi_leave_today', 'kpi_leave_requests', 'kpi_attendance_issues', 'kpi_overtime', 'kpi_approvals', 'kpi_tasks'],
     'series': ['leave'], 'splits': ['department'],
     'lists': ['hr_expiring', 'hr_moves', 'leave_requests', 'upcoming_leaves'], 'focus': ['attention', 'leave_requests', 'hr_assets', 'deadlines', 'approvals'],
     'charts': ['trend', 'split', 'team_scores', 'attention', 'activity']},
    {'id': 'people', 'label': 'Pimpinan SDM', 'groups': ['hr.group_hr_manager'], 'focus_count': 6,
     'kpis': ['kpi_employees', 'kpi_turnover', 'kpi_people_cost', 'kpi_overtime', 'kpi_attendance_issues'],
     'series': ['leave'], 'splits': ['department'],
     'lists': ['hr_brief', 'hr_expiring'], 'focus': ['hr_load', 'hr_skill_risk', 'hr_pipeline', 'hr_scores', 'hr_training', 'hr_pulse'],
     'charts': ['team_scores', 'split', 'trend', 'activity']},
    {'id': 'me', 'label': 'Ruang Kerja Saya', 'groups': ['base.group_user'],
     'kpis': ['kpi_tasks', 'kpi_project_tasks', 'kpi_approvals', 'kpi_my_leaves'],
     'series': ['activity'], 'splits': ['activity_type', 'project'],
     'lists': ['project_tasks', 'approvals'], 'focus': ['deadlines', 'attention'],
     'charts': ['trend', 'activity', 'split', 'attention']},
]
KPI_COUNT, LIST_COUNT, FOCUS_COUNT = 5, 2, 3
MAX_WIDGETS = 20

# Pencarian global: (model, ikon, label jenis)
SEARCH_MODELS = [
    ('res.partner', 'contact', 'Kontak'), ('product.template', 'package', 'Produk'), ('sale.order', 'shopping-bag', 'Penjualan'),
    ('purchase.order', 'shopping-cart', 'Pembelian'), ('account.move', 'receipt', 'Faktur'), ('crm.lead', 'target', 'Peluang'),
    ('project.task', 'folder-kanban', 'Tugas'), ('stock.picking', 'boxes', 'Transfer'), ('hr.employee', 'users', 'Karyawan'),
    ('clickerp.helpdesk.ticket', 'life-buoy', 'Tiket'), ('clickerp.document', 'folder-open', 'Dokumen'),
]


class Dashboard(models.AbstractModel):
    _name = 'clickerp.dashboard'
    _description = 'Dashboard utama ClickERP (baca-saja)'

    # ------------------------------------------------------------------ sudut pandang
    def _has(self, groups):
        return any(self.env.user.has_group(g) for g in groups)

    def _views(self):
        """Sudut pandang yang boleh dibuka. "Perusahaan" hanya bagi yang melihat seluruh penjualan DAN keuangan,
        supaya angka dokumen sendiri tidak disangka angka perusahaan."""
        out = []
        for view in VIEWS:
            if view['id'] == 'company':
                allowed = self._has(['sales_team.group_sale_salesman_all_leads']) and self._has(FINANCE)
            else:
                allowed = self._has(view['groups'])
            if allowed and any(usable(self.env, k) for k in view['kpis']):
                out.append(view)
        return out

    def _check_user(self):
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Dashboard hanya untuk pengguna internal.'))

    @api.model
    def get_layout(self, view=None):
        """Susunan dashboard untuk pengguna ini. Hanya memuat widget yang modelnya terpasang dan boleh dibaca."""
        self._check_user()
        env = self.env
        views = self._views()
        chosen = next((v for v in views if v['id'] == view), views[0])
        pick = lambda codes, n: [c for c in codes if usable(env, c)][:n]  # noqa: E731
        series = [{'id': s, 'label': SERIES[s][0]} for s in chosen['series'] if can_read(env, SERIES[s][1])]
        splits = [{'id': s, 'label': SPLITS[s][0]} for s in chosen['splits'] if can_read(env, SPLITS[s][1])]
        lists = pick(chosen['lists'], LIST_COUNT)
        focus = pick([c for c in chosen['focus'] if c not in lists], chosen.get('focus_count', FOCUS_COUNT))
        kpis = pick(chosen['kpis'], KPI_COUNT)
        ready = {'trend': bool(series), 'split': bool(splits)}
        charts = [c for c in chosen['charts'] if ready.get(c, usable(env, c)) and (c not in chosen['focus'] or c in focus)]
        codes = list(dict.fromkeys([*kpis, *charts, *lists, *focus]))
        cards, hidden = self._arrange(chosen['id'], codes)
        currency = env.company.currency_id
        partial = chosen['id'] == 'sales' and not self._has(['sales_team.group_sale_salesman_all_leads'])
        return {
            'views': [{'id': v['id'], 'label': v['label']} for v in views], 'view': chosen['id'],
            'periods': [{'id': k, 'label': label} for k, label in PERIODS],
            'cards': cards, 'hidden': hidden, 'arranged': chosen['id'] in self._arrangements(), 'kpis': kpis, 'series': series, 'splits': splits, 'lists': lists, 'focus': focus,
            'widgets': {c: {k: WIDGETS[c].get(k) for k in ('label', 'source', 'icon', 'color', 'fixed')} for c in codes},
            'currency': {'symbol': currency.symbol, 'position': currency.position, 'decimals': currency.decimal_places},
            'scope': 'Hanya dokumen yang Anda tangani' if partial else ', '.join(env.companies.mapped('name')) if len(env.companies) > 1 else '',
        }

    # ------------------------------------------------------------------ susunan milik pengguna
    def _arrangements(self):
        return self.env.user.sudo().res_users_settings_ids.dashboard_cards or {}

    def _arrange(self, view, codes):
        """(kartu tampil, kartu disembunyikan). Kartu baru yang belum ada di susunan tersimpan muncul di belakang, bukan hilang diam-diam."""
        saved = self._arrangements().get(view) or {}
        hidden = [c for c in saved.get('hidden', []) if c in codes]
        order = [c for c in saved.get('order', []) if c in codes and c not in hidden]
        return [*order, *(c for c in codes if c not in order and c not in hidden)], hidden

    @api.model
    def save_arrangement(self, view, order=None, hidden=None):
        """Simpan urutan dan kartu tersembunyi untuk pengguna ini saja. Tanpa `order`: kembali ke susunan bawaan."""
        self._check_user()
        if view not in {v['id'] for v in self._views()}:
            raise UserError(self.env._('Sudut pandang tidak dikenal.'))
        saved = dict(self._arrangements())
        saved.pop(view, None)
        if order is not None:
            known = lambda codes: list(dict.fromkeys(c for c in codes or [] if c in WIDGETS))  # noqa: E731
            saved[view] = {'order': known(order), 'hidden': known(hidden)}
        self.env['res.users.settings']._find_or_create_for_user(self.env.user).sudo().dashboard_cards = saved
        return True

    # ------------------------------------------------------------------ data
    @api.model
    def get_data(self, widgets, period='month', date_from=None, date_to=None):
        """widgets: [{'code': ..., 'options': {...}}]. Satu widget gagal tidak menjatuhkan yang lain.
        status: ok | empty (belum ada data) | unavailable (modul tidak ada / tidak berhak) | error."""
        self._check_user()
        ctx = Period(self.env, period, date_from, date_to)
        out = {}
        for req in widgets[:MAX_WIDGETS]:
            code, options = req.get('code'), req.get('options') or {}
            if not usable(self.env, code):
                out[code] = {'status': 'unavailable'}
                continue
            allowed = {'trend': ('series',), 'split': ('by',), 'activity': ('limit',)}.get(code, ())
            try:
                with self.env.cr.savepoint():
                    data = WIDGETS[code]['fn'](self.env, ctx, **{k: v for k, v in options.items() if k in allowed})
                out[code] = {'status': 'ok', **data} if data else {'status': 'empty'}
            except AccessError:
                out[code] = {'status': 'unavailable'}
            except (*PG_CONCURRENCY_EXCEPTIONS_TO_RETRY, ConcurrencyError):
                raise  # bentrok penulisan serentak: Odoo mengulang permintaan ini sendiri
            except Exception:  # noqa: BLE001 — satu widget rusak tidak boleh mengosongkan dashboard
                _logger.exception('Widget dashboard %s gagal untuk pengguna %s', code, self.env.uid)
                out[code] = {'status': 'error'}
        return {'period': ctx.describe(), 'widgets': out, 'at': fields.Datetime.to_string(fields.Datetime.now())}

    # ------------------------------------------------------------------ sidebar & pencarian
    @api.model
    def get_badges(self):
        """Jumlah yang perlu ditangani, per menu utama (xmlid). Hanya yang lebih dari nol."""
        self._check_user()
        env, uid, out = self.env, self.env.uid, {}
        today = fields.Date.to_string(fields.Date.context_today(env.user))
        inbox = env['mail.notification'].sudo().search_count(
            [('res_partner_id', '=', env.user.partner_id.id), ('is_read', '=', False), ('notification_type', '=', 'inbox')])
        members = env['discuss.channel.member'].sudo().search([('partner_id', '=', env.user.partner_id.id)])
        out['mail.menu_root_discuss'] = inbox + sum(1 for m in members if m.message_unread_counter)
        if can_read(env, 'clickerp.approval.request'):
            out['clickerp_approvals.menu_approval_root'] = env['clickerp.approval.request'].search_count(
                [('state', '=', 'pending'), ('approver_ids', 'any', [('user_id', '=', uid), ('status', '=', 'pending')])])
        out['clickerp_dashboard.menu_root'] = env['mail.activity'].search_count([('user_id', '=', uid), ('date_deadline', '<=', today)])
        return {k: v for k, v in out.items() if v}

    @api.model
    def search_records(self, term, limit=4):
        """Pencarian lintas modul dengan hak pengguna (memakai name_search milik tiap model)."""
        self._check_user()
        term = (term or '').strip()
        if len(term) < 2:
            return []
        out = []
        for model, icon, label in SEARCH_MODELS:
            if not can_read(self.env, model):
                continue
            try:
                with self.env.cr.savepoint():
                    domain = [('move_type', '!=', 'entry')] if model == 'account.move' else []
                    found = self.env[model].name_search(term, domain, limit=min(int(limit), 10))
            except (AccessError, UserError):
                continue
            out += [{'model': model, 'id': rid, 'name': name, 'icon': icon, 'kind': label} for rid, name in found]
        return out

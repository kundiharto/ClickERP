"""API kinerja, dengan kunci API pengguna. Setiap permintaan memakai hak pengguna sendiri; tidak ada jalan pintas sudo ke data orang lain."""
import json
import logging

from odoo import fields, http
from odoo.exceptions import AccessDenied, AccessError, MissingError, UserError
from odoo.http import request
from psycopg2 import IntegrityError

_logger = logging.getLogger(__name__)
PER_MINUTE = 120
MAX_BODY = 64 * 1024
MAX_LIMIT = 200

# sumber: (model, field yang dibaca, field yang boleh ditulis, saringan tetap)
RESOURCES = {
    'calendars': ('resource.calendar', ('name', 'work_tz', 'company_id', 'calendar_type', 'hours_per_week'), ('name', 'work_tz', 'company_id', 'calendar_type'), []),
    'holidays': ('resource.calendar.leaves', ('name', 'date_from', 'date_to', 'calendar_id', 'company_id'), ('name', 'date_from', 'date_to', 'calendar_id', 'company_id'), [('resource_id', '=', False)]),
    'absences': ('hr.leave', ('employee_id', 'work_entry_type_id', 'request_date_from', 'request_date_to', 'state'), ('employee_id', 'work_entry_type_id', 'request_date_from', 'request_date_to', 'name'), []),
    'policies': ('clickerp.sla.policy', ('name', 'process_id', 'department_id', 'company_id', 'active', 'current_version_id'), ('name', 'process_id', 'department_id', 'company_id', 'active'), []),
    'policy-versions': ('clickerp.sla.policy.version', ('policy_id', 'version', 'state', 'effective_from', 'effective_to', 'response_seconds', 'resolution_seconds', 'effort_seconds', 'external_cap_seconds',
                                                        'reopen_window_seconds', 'warning_percent', 'escalation_percent', 'reopen_late_action', 'stalled_action', 'note'),
                        ('policy_id', 'response_seconds', 'resolution_seconds', 'effort_seconds', 'external_cap_seconds', 'reopen_window_seconds', 'warning_percent', 'escalation_percent', 'reopen_late_action',
                         'stalled_action', 'note'), []),
    'profiles': ('clickerp.kpi.profile', ('name', 'code', 'active', 'company_id', 'description', 'current_version_id'), ('name', 'active', 'company_id', 'description'), []),
    'profile-versions': ('clickerp.kpi.profile.version', ('profile_id', 'version', 'state', 'date_from', 'date_to', 'speed_weight', 'throughput_weight', 'quality_weight', 'speed_target', 'utilization_target', 'min_sample',
                                                          'overload_threshold', 'waiting_threshold', 'missing_rule', 'classification_order', 'note'),
                         ('profile_id', 'speed_weight', 'throughput_weight', 'quality_weight', 'speed_target', 'utilization_target', 'min_sample', 'overload_threshold', 'waiting_threshold', 'missing_rule',
                          'classification_order', 'note'), []),
    'targets': ('clickerp.kpi.target', ('metric', 'value', 'employee_id', 'job_id', 'department_id', 'date_from', 'date_to', 'state', 'reason'),
                ('metric', 'value', 'employee_id', 'job_id', 'department_id', 'date_from', 'reason'), []),
    'capacity': ('clickerp.work.capacity', ('employee_id', 'department_id', 'allocation_percent', 'overhead_percent', 'date_from', 'date_to', 'note'),
                 ('employee_id', 'department_id', 'allocation_percent', 'overhead_percent', 'date_from', 'date_to', 'note'), []),
    'complexity': ('clickerp.work.complexity', ('name', 'process_id', 'domain', 'weight', 'target_factor', 'active'), ('name', 'process_id', 'domain', 'weight', 'target_factor', 'active'), []),
    'reviews': ('hr.appraisal', ('employee_id', 'date_close', 'state', 'kpi_snapshot_id', 'kpi_summary'), ('employee_id', 'date_close', 'kpi_snapshot_id'), []),
    'coaching-notes': ('clickerp.coaching.note', ('name', 'employee_id', 'date', 'note', 'shared', 'followup_date', 'state', 'snapshot_id'), ('name', 'employee_id', 'date', 'note', 'shared', 'followup_date', 'state', 'snapshot_id'), []),
}
SNAPSHOT = ('period_id', 'employee_id', 'department_id', 'scope', 'status', 'revision', 'sample', 'done_count', 'late_count', 'median_seconds', 'p90_seconds', 'output_seconds', 'capacity_seconds', 'primary_classification',
            'secondary_signals', 'classification_reason', 'classification_policy_version', 'wpi_status')


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def reply(data, status=200, headers=()):
    return request.make_json_response(data, headers=[('Cache-Control', 'no-store'), *headers], status=status)


def endpoint(function):
    """Batas laju, isi JSON, dan galat yang seragam."""
    def wrapper(self, *args, **params):
        try:
            self._limit()
            data = function(self, *args, **params)
            request.env.flush_all()     # pelanggaran batasan database muncul di sini, bukan setelah jawaban dikirim
            return reply({'data': data})
        except ApiError as exc:
            request.env.cr.rollback()
            return reply({'error': {'code': exc.code, 'message': exc.message}}, exc.status, [('Retry-After', '60')] if exc.status == 429 else ())
        except (AccessError, AccessDenied, MissingError):   # tidak membedakan "tidak ada" dari "bukan hak Anda"
            request.env.cr.rollback()
            return reply({'error': {'code': 'forbidden', 'message': 'Data tidak ditemukan atau Anda tidak berhak.'}}, 403)
        except UserError as exc:
            request.env.cr.rollback()
            return reply({'error': {'code': 'invalid', 'message': str(exc.args[0] if exc.args else exc)}}, 422)
        except IntegrityError as exc:
            request.env.cr.rollback()
            _logger.info('API kinerja: batasan %s', exc.diag.constraint_name)
            return reply({'error': {'code': 'invalid', 'message': 'Data bertentangan dengan aturan yang ada. Periksa isinya.'}}, 422)
        except (TypeError, ValueError) as exc:
            request.env.cr.rollback()
            _logger.info('API kinerja: masukan tidak sah (%s)', type(exc).__name__)
            return reply({'error': {'code': 'invalid', 'message': 'Masukan tidak sah.'}}, 422)
    wrapper.__name__ = function.__name__
    return wrapper


def kpi_route(url, methods):
    return http.route(url, type='http', auth='bearer', bearer_scope='rpc', methods=methods, csrf=False, save_session=False, sitemap=False, max_content_length=MAX_BODY, readonly=False)


class KpiApi(http.Controller):

    def _limit(self):
        if not request.env.user._is_internal():
            raise ApiError(403, 'forbidden', 'Hanya untuk pengguna internal.')
        if request.env['clickerp.kpi.api.usage'].sudo()._touch(request.env.uid) > PER_MINUTE:
            raise ApiError(429, 'rate_limited', 'Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.')

    def _body(self):
        if request.httprequest.mimetype != 'application/json':      # sekaligus menolak kiriman form dari situs lain
            raise ApiError(415, 'unsupported', 'Content-Type harus application/json.')
        try:
            body = json.loads(request.httprequest.get_data() or b'{}')
        except ValueError:
            raise ApiError(400, 'invalid_json', 'Isi JSON tidak terbaca.') from None
        if not isinstance(body, dict):
            raise ApiError(400, 'invalid_json', 'Isi harus berupa objek JSON.')
        return body

    @staticmethod
    def _plain(record, names):
        out = {'id': record.id}
        for name in names:
            field, value = record._fields[name], record[name]
            if field.type == 'many2one':
                out[name] = {'id': value.id, 'name': value.sudo().display_name} if value else None
            elif field.type in ('date', 'datetime'):
                out[name] = field.to_string(value) if value else None
            else:
                out[name] = value if value is not False or field.type == 'boolean' else None
        return out

    def _snapshot(self, snapshot):
        if not snapshot:
            return None
        scores = {name: snapshot._value(name) for name in ('speed', 'throughput', 'quality', 'composite')}
        data = self._plain(snapshot, SNAPSHOT)
        if not snapshot.has_percentiles:
            data.update(median_seconds=None, p90_seconds=None)
        return {**data, 'scores': scores, 'wpi': snapshot.wpi if snapshot.wpi_status == 'ok' else None, 'waiting': (snapshot.raw or {}).get('waiting')}

    def _dashboard(self):
        return request.env['clickerp.work.dashboard']

    def _period(self, params):
        return self._dashboard()._period(int(params['period_id']) if params.get('period_id') else None)

    # ------------------------------------------------------------------ hasil
    @kpi_route('/api/kpi/self', ['GET'])
    @endpoint
    def self_scorecard(self, **params):
        """Selalu milik pengguna yang masuk. Parameter user_id atau employee_id sengaja tidak dibaca."""
        period = self._period(params)
        snapshot = request.env['clickerp.kpi.snapshot']._latest([('period_id', '=', period.id), ('scope', '=', 'employee'), ('user_id', '=', request.env.uid)])[:1]
        return {'period': {'id': period.id, 'name': period.name, 'state': period.state}, 'scorecard': self._snapshot(snapshot)}

    @kpi_route('/api/kpi/team', ['GET'])
    @endpoint
    def team_scorecard(self, **params):
        period, employees = self._period(params), self._dashboard()._employees()
        rows = request.env['clickerp.kpi.snapshot']._latest([('period_id', '=', period.id), ('scope', '=', 'employee'), ('employee_id', 'in', employees.ids)])
        return {'period': {'id': period.id, 'name': period.name, 'state': period.state}, 'members': [self._snapshot(s) for s in rows.sorted(lambda s: s.employee_id.sudo().name)]}

    @kpi_route('/api/kpi/org/radar', ['GET'])
    @endpoint
    def org_radar(self, **params):
        self._dashboard()._require_org()
        return self._dashboard().get_page('radar', {'period_id': self._period(params).id})

    @kpi_route('/api/kpi/analytics/<string:page>', ['GET'])
    @endpoint
    def analytics(self, page, **params):
        return self._dashboard().get_page(page, {k: int(v) for k, v in params.items() if k in ('period_id', 'employee_id', 'instance_id')})

    @kpi_route('/api/kpi/sla/<int:instance_id>', ['GET'])
    @endpoint
    def sla_audit(self, instance_id, **_params):
        instance = request.env['clickerp.sla.instance'].browse(instance_id).exists()
        if not instance:
            raise MissingError('')
        instance.check_access('read')
        names = ('process_id', 'policy_version_id', 'calendar_id', 'res_model', 'res_id', 'res_name', 'phase', 'owner_id', 'credited_user_id', 'approver_id', 'started_at', 'first_response_at', 'done_at', 'due_at', 'target_seconds',
                 'elapsed_seconds', 'active_seconds', 'external_seconds', 'approval_seconds', 'waiting_seconds', 'adjusted_seconds', 'breached', 'process_late', 'delay_cause', 'reopen_count', 'rework_count', 'rejection_count', 'cycle', 'validation')
        return {**self._plain(instance, names),
                'intervals': [self._plain(i, ('kind', 'user_id', 'started_at', 'ended_at', 'business_seconds', 'active_seconds')) for i in instance.interval_ids],
                'events': [self._plain(e, ('kind', 'occurred_at', 'actor_id', 'detail')) for e in instance.event_ids]}

    @kpi_route('/api/kpi/recompute', ['POST'])
    @endpoint
    def recompute(self, **_params):
        body = self._body()
        period = self._period(body)
        period.with_env(request.env).action_recompute()
        return {'period_id': period.id, 'computed_at': fields.Datetime.to_string(period.aggregated_at)}

    @kpi_route('/api/kpi/periods/<int:period_id>/lock', ['POST'])
    @endpoint
    def lock(self, period_id, **_params):
        body, period = self._body(), self._period({'period_id': period_id}).with_env(request.env)
        if not request.env.user.has_group('clickerp_performance.group_kpi_policies'):
            raise AccessError('')
        if body.get('confirm') is not True:
            raise ApiError(409, 'confirmation_required', json.dumps(period._readiness(), ensure_ascii=False))
        period._lock()
        return {'period_id': period.id, 'state': period.state}

    # ------------------------------------------------------------------ koreksi
    @kpi_route('/api/kpi/adjustments', ['GET', 'POST'])
    @endpoint
    def adjustments(self, **params):
        Adjustment = request.env['clickerp.work.adjustment']
        names = ('instance_id', 'snapshot_id', 'kind', 'excluded_hours', 'component', 'new_value', 'reason', 'state', 'requester_id', 'subject_id', 'decided_by_id', 'decided_at', 'before', 'after')
        if request.httprequest.method == 'GET':
            return [self._plain(a, names) for a in Adjustment.search([], limit=min(int(params.get('limit') or 80), MAX_LIMIT))]
        vals = self._writable(self._body(), ('instance_id', 'snapshot_id', 'kind', 'excluded_hours', 'component', 'new_value', 'reason'))
        if not str(vals.get('reason') or '').strip():
            raise ApiError(422, 'invalid', 'Alasan wajib diisi.')
        return self._plain(Adjustment.create(vals), names)

    @kpi_route('/api/kpi/adjustments/<int:adjustment_id>/<string:decision>', ['POST'])
    @endpoint
    def decide(self, adjustment_id, decision, **_params):
        if decision not in ('approve', 'reject'):
            raise ApiError(404, 'not_found', 'Alamat tidak dikenal.')
        body = self._body()
        adjustment = request.env['clickerp.work.adjustment'].browse(adjustment_id).exists()
        if not adjustment:
            raise MissingError('')
        adjustment.check_access('read')
        if body.get('note'):
            adjustment.write({'decision_note': str(body['note'])[:250]})
        getattr(adjustment, f'action_{decision}')()
        return {'id': adjustment.id, 'state': adjustment.state, 'before': adjustment.before, 'after': adjustment.after}

    # ------------------------------------------------------------------ sumber pengaturan
    @staticmethod
    def _writable(body, allowed):
        unknown = set(body) - set(allowed)
        if unknown:
            raise ApiError(422, 'invalid', f'Kolom tidak dikenal atau tidak boleh diisi: {", ".join(sorted(unknown))[:200]}')
        if any(isinstance(value, (list, dict)) for value in body.values()):
            raise ApiError(422, 'invalid', 'Nilai kolom harus sederhana, bukan daftar atau objek.')
        return body

    def _resource(self, name):
        if name not in RESOURCES:
            raise ApiError(404, 'not_found', 'Sumber tidak dikenal.')
        model, readable, writable, domain = RESOURCES[name]
        return request.env[model], readable, writable, domain

    @kpi_route('/api/kpi/<string:resource>', ['GET', 'POST'])
    @endpoint
    def collection(self, resource, **params):
        Model, readable, writable, domain = self._resource(resource)
        if request.httprequest.method == 'POST':
            return self._plain(Model.create(self._writable(self._body(), writable)), readable)
        limit, offset = min(max(int(params.get('limit') or 80), 1), MAX_LIMIT), max(int(params.get('offset') or 0), 0)
        return [self._plain(r, readable) for r in Model.search(domain, limit=limit, offset=offset)]

    @kpi_route('/api/kpi/<string:resource>/<int:record_id>', ['GET', 'PATCH', 'DELETE'])
    @endpoint
    def item(self, resource, record_id, **_params):
        Model, readable, writable, domain = self._resource(resource)
        record = Model.search([*domain, ('id', '=', record_id)])
        if not record:
            raise MissingError('')
        method = request.httprequest.method
        if method == 'DELETE':
            record.unlink()
            return {'id': record_id, 'deleted': True}
        if method == 'PATCH':
            record.write(self._writable(self._body(), writable))
        return self._plain(record, readable)

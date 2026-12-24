"""Dokumen uji untuk mesin Insights: kontak dipinjam sebagai dokumen berproses, sehingga modul ini bisa diuji tanpa modul bisnis."""
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_insights.lib.registry import Relation, Stage

MODEL = 'res.partner'
MARK = 'insight-uji'


def register():
    registry.add_subject(MODEL, label='Berkas Uji', domain='service', base=[('comment', 'ilike', MARK)], amount='score', people={'owner': lambda r: r.user_id, 'approver': lambda r: r.parent_id.user_id})
    registry.add_fact(MODEL, 'score', 'Nilai', 'number', path='color')
    registry.add_fact(MODEL, 'town', 'Kota', 'text', path='city')
    registry.add_fact(MODEL, 'due', 'Tenggat', 'date', compute=lambda rs: {r.id: r.zip or None for r in rs})
    registry.add_fact(MODEL, 'secret', 'Data rahasia', 'number', compute=lambda rs: {r.id: 7 for r in rs}, reads=(lambda r: r.env['ir.cron'].sudo().search([], limit=1),))
    registry.add_fact(MODEL, 'chance', 'Peluang', 'percent', kind='prediction', compute=lambda rs: {r.id: 70 for r in rs}, detail=lambda r: '14 dari 20 berkas serupa')
    registry.add_process('uji', name='Proses Uji', model=MODEL, domain='service', stage='ref', stages={
        'baru': Stage('Baru', ('proses', 'batal'), 2, 'Lengkapi berkas', 'Petugas', (lambda r: False if r.phone else 'nomor telepon',)),
        'proses': Stage('Diproses', ('selesai', 'batal'), 3, 'Selesaikan', 'Petugas'), 'selesai': Stage('Selesai', end=True), 'batal': Stage('Batal', end=True, fail=True)})
    registry.add_relations(MODEL, Relation('Berkas induk', path='parent_id', blocks=True), Relation('Berkas turunan', path='child_ids'))
    registry.add_event('uji.berubah', 'Berkas berubah', 'domain')
    registry.add_workflow(MODEL, 'action_archive', 'Arsipkan', ready=lambda r: False if r.city != 'Terkunci' else 'Berkasnya terkunci.')
    registry.add_workflow(MODEL, 'unlink', 'Hapus', sensitive=True)


class InsightCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'mail_notrack': True})
        for name in ('SUBJECTS', 'FACTS', 'PROCESSES', 'RELATED', 'EVENTS', 'WORKFLOWS'):
            patcher = patch.dict(getattr(registry, name))
            patcher.start()
            cls.addClassCleanup(patcher.stop)
        for name in ('FACTS', 'RELATED'):
            getattr(registry, name).pop(MODEL, None)
        for process in [k for k, p in registry.PROCESSES.items() if p.model == MODEL]:
            del registry.PROCESSES[process]
        register()
        # Aturan nyata di database tidak ikut dihitung.
        cls.env.cr.execute("UPDATE clickerp_insight_rule SET state = 'paused' WHERE state = 'active' AND kind = 'custom'")
        cls.env.invalidate_all()
        cls.company = cls.env.company
        cls.sari, cls.budi, cls.admin_rule, cls.admin_all = (cls._user(*a) for a in (
            ('Sari Uji', 'sari.insight', []), ('Budi Uji', 'budi.insight', []), ('Rina Pengelola', 'rina.insight', ['clickerp_insights.group_insight_rule']), ('Dewi Admin', 'dewi.insight', ['clickerp_insights.group_insight_admin'])))
        cls.Engine, cls.Insight = cls.env['clickerp.insight.engine'], cls.env['clickerp.insight'].sudo().with_context(active_test=False)
        cls.boss = cls._doc('Berkas Induk', ref='proses', user_id=cls.budi.id, color=0)

    @classmethod
    def _user(cls, name, login, groups):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': name, 'login': login, 'email': f'{login}@contoh.test', 'group_ids': [(6, 0, [cls.env.ref(g).id for g in ['base.group_user', *groups]])]})

    @classmethod
    def _doc(cls, name='Berkas A', **vals):
        return cls.env[MODEL].create({'name': name, 'comment': MARK, 'ref': 'baru', 'color': 5, 'user_id': cls.sari.id, **vals})

    @classmethod
    def _when(cls, *items):
        return {'match': 'all', 'groups': [{'match': 'all', 'negate': False, 'items': [dict(zip(('fact', 'op', 'value'), i)) for i in items]}]}

    @classmethod
    def _action(cls, code):
        return cls.env['clickerp.insight.action'].search([('code', '=', code)])

    @classmethod
    def _line(cls, kind='owner', action='activity', others=('open',), **vals):
        return (0, 0, {'kind': kind, 'guidance': 'Periksa {name}', 'action_id': cls._action(action).id, 'alternative_ids': [(6, 0, [cls._action(o).id for o in others])], **vals})

    @classmethod
    def _rule(cls, activate=True, user=None, conditions=None, tests=None, audience=None, **vals):
        rule = cls.env['clickerp.insight.rule'].with_user(user or cls.admin_all).create({
            'name': 'Nilai terlalu tinggi', 'subject': MODEL, 'conditions': conditions or cls._when(('score', '>=', 5)), 'title': '{name} bernilai {score}', 'impact': 'Pekerjaan tertahan', 'cooldown_hours': 0,
            'audience_ids': audience or [cls._line()],
            'test_ids': [(0, 0, {'name': 'ya', 'given': {'score': 9}, 'expected': True}), (0, 0, {'name': 'tidak', 'given': {'score': 1}, 'expected': False})] if tests is None else tests, **vals})
        if activate:
            rule.action_activate()
        return rule

    def _rows(self, record=None, user=None, live=True):
        domain = [('res_model', '=', MODEL), ('rule_id', '!=', False)]
        domain += [('res_id', '=', record.id)] if record else []
        domain += [('user_id', '=', user.id)] if user else []
        self.env.flush_all()
        return self.Insight.search([*domain, *([('active', '=', True)] if live else [])])

    @contextmanager
    def _later(self, **delta):
        """Jalankan seolah beberapa waktu kemudian."""
        moment, day = fields.Datetime.now() + timedelta(**delta), fields.Date.today() + timedelta(**delta)
        with patch.object(fields.Datetime, 'now', lambda *a, **k: moment), patch.object(fields.Date, 'today', lambda *a, **k: day):
            yield

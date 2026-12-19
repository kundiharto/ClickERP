import json
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError

from .automation_engine import (
    MAX_ACTIVE_PER_USER, MAX_PER_RUN, SCHEDULES, _domain, apply_action, clean_automation, describe)

_logger = logging.getLogger(__name__)
MAX_FAILS = 5


class StudioAutomation(models.Model):
    _name = 'clickerp.studio.automation'
    _description = 'Otomasi Studio'
    _order = 'id desc'

    name = fields.Char('Nama', required=True)
    user_id = fields.Many2one('res.users', string='Pemilik', required=True, index=True, ondelete='cascade', readonly=True)
    definition = fields.Json(required=True)
    definition_text = fields.Text(compute='_compute_texts', string='Definisi')
    summary = fields.Text(compute='_compute_texts', string='Ringkasan')
    state = fields.Selection([('active', 'Aktif'), ('paused', 'Dijeda'), ('failed', 'Dihentikan (gagal berulang)')],
                             default='active', required=True, index=True, string='Status')
    last_run = fields.Datetime('Terakhir dijalankan', readonly=True)
    fail_count = fields.Integer('Gagal berturut-turut', readonly=True)
    run_ids = fields.One2many('clickerp.studio.run', 'automation_id', string='Riwayat')

    @api.depends('definition')
    def _compute_texts(self):
        for r in self:
            r.definition_text = json.dumps(r.definition or {}, ensure_ascii=False, indent=2)
            try:
                r.summary = describe(r.definition)
            except Exception:  # pylint: disable=broad-except
                r.summary = ''

    # ---- pembuatan: hanya lewat persetujuan manusia (clickerp.ai.action) -----------------------
    @api.model
    def _create_active(self, definition):
        """Dipanggil dari eksekusi usulan yang SUDAH disetujui pemilik. Pemilik = pengguna yang memanggil."""
        clean = clean_automation(self.env, definition)  # divalidasi ulang dengan hak pengguna
        user = self.env.user
        if self.sudo().search_count([('user_id', '=', user.id), ('state', '=', 'active')]) >= MAX_ACTIVE_PER_USER:
            raise UserError(f'Batas {MAX_ACTIVE_PER_USER} otomasi aktif per pengguna tercapai.')
        # sudo hanya untuk menulis pembukuan; pemilik dikunci ke pengguna yang menyetujui
        return self.sudo().create({'name': clean['name'], 'user_id': user.id, 'definition': clean})

    def _apply_update(self, definition):
        """Dipanggil dari usulan yang SUDAH disetujui pemilik; definisi divalidasi ulang dengan hak pemilik."""
        self.ensure_one()
        self._check_owner()
        clean = clean_automation(self.env, definition)
        self.sudo().write({'name': clean['name'], 'definition': clean, 'fail_count': 0,
                           'state': 'active' if self.state == 'failed' else self.state})

    # ---- kontrol pemilik --------------------------------------------------------------------
    def _check_owner(self):
        for r in self:
            if r.user_id != self.env.user:
                raise AccessError('Otomasi ini milik pengguna lain.')

    def action_pause(self):
        self._check_owner()
        self.sudo().write({'state': 'paused'})

    def action_resume(self):
        self._check_owner()
        self.sudo().write({'state': 'active', 'fail_count': 0})

    def action_run_now(self):
        self._check_owner()
        for r in self:
            r.sudo()._run(force=True)

    # ---- eksekusi -----------------------------------------------------------------------------
    def _env_for_owner(self):
        owner = self.user_id
        return self.env(user=owner, context={**self.env.context, 'allowed_company_ids': owner.company_ids.ids})

    def _is_due(self, now):
        if not self.last_run:
            return True
        return now - self.last_run >= timedelta(minutes=SCHEDULES[self.definition.get('schedule', 'hourly')] - 1)

    def _run(self, force=False):
        """Satu putaran: cari rekaman yang cocok dan terapkan aksi dengan hak PEMILIK."""
        self.ensure_one()
        now = fields.Datetime.now()
        if self.state != 'active' and not force:
            return
        if not force and not self._is_due(now):
            return
        Run = self.env['clickerp.studio.run'].sudo()
        owner = self.user_id
        values = {'automation_id': self.id, 'matched': 0, 'processed': 0, 'errors': 0, 'message': ''}
        if not owner.active or owner.share:
            self.write({'state': 'paused', 'last_run': now})
            Run.create({**values, 'message': 'Pemilik nonaktif; otomasi dijeda.'})
            return
        env_u = self._env_for_owner()
        try:
            clean = clean_automation(env_u, self.definition)  # ACL bisa berubah sejak disetujui
            Model = env_u[clean['model']]
            recs = Model.search(_domain(clean), limit=MAX_PER_RUN * 5)
            if clean['mode'] == 'once_per_record':
                done = set(self.env['clickerp.studio.processed'].sudo().search(
                    [('automation_id', '=', self.id), ('res_id', 'in', recs.ids)]).mapped('res_id'))
                recs = recs.filtered(lambda r: r.id not in done)
            recs = recs[:MAX_PER_RUN]
            values['matched'] = len(recs)
            errors = []
            for rec in recs:
                try:
                    with self.env.cr.savepoint():
                        for action in clean['actions']:
                            apply_action(env_u, owner, rec, action, clean['name'])
                    values['processed'] += 1
                    if clean['mode'] == 'once_per_record':
                        self.env['clickerp.studio.processed'].sudo().create({'automation_id': self.id, 'res_id': rec.id})
                except Exception as exc:  # pylint: disable=broad-except
                    values['errors'] += 1
                    errors.append(f'{rec.display_name}: {type(exc).__name__}: {exc}')
            values['message'] = '; '.join(errors)[:500]
            failed_run = bool(recs) and values['errors'] == len(recs)
        except (ToolError, AccessError, UserError) as exc:
            values.update(errors=1, message=f'Definisi/izin tidak lagi valid: {exc}'[:500])
            failed_run = True
        fail_count = self.fail_count + 1 if failed_run else 0
        self.write({'last_run': now, 'fail_count': fail_count,
                    'state': 'failed' if fail_count >= MAX_FAILS else self.state})
        Run.create(values)
        self.env['clickerp.ai.log'].sudo().create({
            'user_id': owner.id, 'kind': 'automation_run', 'tool': self.name,
            'args': json.dumps({'automation_id': self.id}), 'result': f"cocok={values['matched']} berhasil={values['processed']} galat={values['errors']}"})

    @api.model
    def _cron_run_due(self):
        for auto in self.sudo().search([('state', '=', 'active')]):
            try:
                with self.env.cr.savepoint():
                    auto._run()
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Otomasi %s gagal total', auto.id)


class StudioRun(models.Model):
    _name = 'clickerp.studio.run'
    _description = 'Riwayat eksekusi otomasi'
    _order = 'id desc'

    automation_id = fields.Many2one('clickerp.studio.automation', required=True, ondelete='cascade', index=True)
    matched = fields.Integer('Cocok')
    processed = fields.Integer('Berhasil')
    errors = fields.Integer('Galat')
    message = fields.Char('Catatan')


class StudioProcessed(models.Model):
    _name = 'clickerp.studio.processed'
    _description = 'Rekaman yang sudah diproses otomasi (sekali per rekaman)'

    automation_id = fields.Many2one('clickerp.studio.automation', required=True, ondelete='cascade', index=True)
    res_id = fields.Integer(required=True, index=True)

    _automation_res_unique = models.Constraint('unique(automation_id, res_id)', 'Rekaman sudah diproses.')

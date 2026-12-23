from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .activity import add_interval


class MarketingParticipant(models.Model):
    _name = 'marketing.participant'
    _description = 'Peserta Kampanye'
    _order = 'id desc'

    campaign_id = fields.Many2one('marketing.campaign', required=True, ondelete='cascade', index=True)
    model_name = fields.Char(related='campaign_id.model_name', store=True)
    res_id = fields.Many2oneReference('Record', model_field='model_name', required=True, index=True)
    name = fields.Char('Nama', compute='_compute_name', store=True)
    state = fields.Selection([
        ('running', 'Berjalan'), ('completed', 'Selesai'), ('rejected', 'Ditolak'),
        ('unsubscribed', 'Berhenti Berlangganan'), ('test', 'Uji'),
    ], 'Status', default='running', required=True, index=True)
    is_test = fields.Boolean('Peserta Uji', default=False, index=True)
    trace_ids = fields.One2many('marketing.trace', 'participant_id', 'Jejak')
    company_id = fields.Many2one(related='campaign_id.company_id', store=True)

    @api.depends('res_id', 'model_name')
    def _compute_name(self):
        for p in self:
            rec = self.env[p.model_name].browse(p.res_id).exists() if p.model_name and p.res_id else False
            p.name = rec.display_name if rec else self.env._('(record dihapus)')

    def _get_record(self):
        self.ensure_one()
        return self.env[self.model_name].browse(self.res_id).exists()

    def _schedule_roots(self):
        """Buat jejak untuk aktivitas tingkat atas (jalur paralel) pada saat pendaftaran."""
        Trace = self.env['marketing.trace']
        now = fields.Datetime.now()
        for p in self:
            for act in p.campaign_id.activity_ids.filtered(lambda a: not a.parent_id).sorted('sequence'):
                Trace._schedule_for(p, act, now)

    def action_reset(self):
        """Kembalikan peserta: batalkan jejak lama dan mulai dari awal."""
        for p in self:
            p.trace_ids.filtered(lambda t: t.state == 'scheduled').write({'state': 'canceled', 'state_msg': 'Peserta di-reset'})
            p.trace_ids.unlink()
            p.state = 'test' if p.is_test else 'running'
            p._schedule_roots()
        return True

    def _check_completion(self):
        for p in self:
            if p.state in ('running',) and not p.trace_ids.filtered(lambda t: t.state == 'scheduled'):
                p.state = 'completed'


class MarketingTrace(models.Model):
    _name = 'marketing.trace'
    _description = 'Jejak Aktivitas Peserta'
    _order = 'schedule_date desc, id desc'

    activity_id = fields.Many2one('marketing.activity', 'Aktivitas', required=True, ondelete='cascade', index=True)
    campaign_id = fields.Many2one(related='activity_id.campaign_id', store=True, index=True)
    participant_id = fields.Many2one('marketing.participant', 'Peserta', required=True, ondelete='cascade', index=True)
    model_name = fields.Char(related='participant_id.model_name')
    res_id = fields.Many2oneReference('Record', model_field='model_name', related='participant_id.res_id')
    is_test = fields.Boolean(related='participant_id.is_test', store=True)
    schedule_date = fields.Datetime('Dijadwalkan', required=True, index=True)
    deadline = fields.Datetime('Batas Waktu')
    done_date = fields.Datetime('Dijalankan', readonly=True)
    state = fields.Selection([
        ('scheduled', 'Terjadwal'), ('processed', 'Sukses'), ('rejected', 'Ditolak'),
        ('canceled', 'Dibatalkan'), ('error', 'Galat'),
    ], 'Status', default='scheduled', required=True, index=True)
    state_msg = fields.Char('Pesan')
    parent_id = fields.Many2one('marketing.trace', 'Jejak Induk', ondelete='set null')
    mailing_trace_ids = fields.One2many('mailing.trace', 'marketing_trace_id', 'Jejak Mailing')

    @api.model
    def _schedule_for(self, participant, activity, base_date, parent=None):
        """Buat jejak terjadwal untuk satu aktivitas; Jeda menggeser waktunya."""
        date = base_date
        if activity.activity_type == 'wait':
            date = add_interval(base_date, activity.interval_number, activity.interval_type)
        deadline = False
        if activity.activity_type == 'wait_condition' and activity.timeout_number:
            deadline = add_interval(base_date, activity.timeout_number, activity.timeout_type)
        date = activity.campaign_id._next_work_time(date)
        return self.create({
            'activity_id': activity.id, 'participant_id': participant.id, 'schedule_date': date,
            'deadline': deadline, 'parent_id': parent.id if parent else False})

    # ---------- eksekusi ----------
    def action_execute(self):
        """Jalankan sekarang (tombol "Jalankan" pada uji, atau paksa)."""
        self._process(force=True)
        return True

    @api.model
    def _cron_execute(self, limit=500):
        traces = self.search([
            ('state', '=', 'scheduled'), ('schedule_date', '<=', fields.Datetime.now()),
            ('is_test', '=', False), ('campaign_id.state', '=', 'running')], order='schedule_date, id', limit=limit)
        traces._process()
        # jejak yang menunggu syarat: cek ulang tiap siklus, tetap terjadwal
        return len(traces)

    def _process(self, force=False):
        now = fields.Datetime.now()
        for trace in self:
            if trace.state != 'scheduled':
                continue
            if not force and trace.schedule_date > now:
                continue
            trace._execute_one()

    def _execute_one(self):
        self.ensure_one()
        activity, participant = self.activity_id, self.participant_id
        record = participant._get_record()
        if not record:
            self.write({'state': 'rejected', 'state_msg': self.env._('Record sudah dihapus.'), 'done_date': fields.Datetime.now()})
            participant._check_completion()
            return
        try:
            with self.env.cr.savepoint():
                state, msg, branch = activity._run(self, record)
        except Exception as exc:  # satu peserta gagal tidak boleh menghentikan yang lain
            state, msg, branch = 'error', str(exc)[:240], 'default'
        if state == 'wait':
            # syarat belum terpenuhi: cek lagi nanti
            self.schedule_date = (msg if isinstance(msg, datetime) else fields.Datetime.now() + timedelta(hours=1)).replace(microsecond=0)
            return
        now = fields.Datetime.now()
        self.write({'state': state, 'state_msg': msg or False, 'done_date': now})
        if state == 'processed':
            self._schedule_children(branch, now)
        participant._check_completion()

    def _schedule_children(self, branch, now):
        for child in self.activity_id.child_ids.filtered(lambda a: a.branch == branch).sorted('sequence'):
            self._schedule_for(self.participant_id, child, now, parent=self)

    def action_open_record(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self.model_name, 'res_id': self.res_id,
                'view_mode': 'form', 'target': 'current'}

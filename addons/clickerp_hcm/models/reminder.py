from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import SQL

from .policy import day_list

PASSED = 100000     # ambang "sudah lewat"


class HcmReminder(models.Model):
    """Catatan pengingat yang sudah dikirim. Kuncinya unik, jadi penjadwal boleh diulang berapa kali pun."""
    _name = 'hcm.reminder'
    _description = 'Pengingat SDM Terkirim'
    _order = 'id desc'

    key = fields.Char(required=True, index=True)
    employee_id = fields.Many2one('hr.employee', ondelete='cascade', index=True)

    _key_unique = models.Constraint('unique(key)', 'Pengingat ini sudah dikirim.')

    @api.model
    def _once(self, key, employee):
        """True hanya untuk pemanggil pertama, juga bila dua penjadwal berjalan bersamaan."""
        return bool(self.env.execute_query(SQL(
            "INSERT INTO hcm_reminder (key, employee_id, create_date, write_date, create_uid, write_uid) "
            "VALUES (%(key)s, %(employee)s, now() at time zone 'UTC', now() at time zone 'UTC', %(uid)s, %(uid)s) ON CONFLICT (key) DO NOTHING RETURNING id",
            key=key, employee=employee.id or None, uid=self.env.uid)))

    @api.model
    def _receiver(self, employee, policy):
        """Orang pertama yang benar-benar bisa membacanya. Akun yang tidak aktif dilewati, jadi pengingatnya tidak hilang."""
        for user in (policy.reminder_user_id, employee.sudo().hr_responsible_id):
            if policy._can_be_told(user):
                return user
        return policy._hr_managers()[:1]

    @api.model
    def _threshold(self, days_left, thresholds):
        """Ambang terdekat yang sudah terlewati; None bila belum waktunya."""
        if days_left < 0:
            return PASSED
        return min((t for t in thresholds if days_left <= t), default=None)

    @api.model
    def _remind(self, record, employee, user, key, summary, deadline, usage):
        """Satu kegiatan terbuka per hal. Ambang berikutnya memperbarui kegiatan itu, bukan menambah baris baru."""
        if not user or not self._once(key, employee):
            return False
        open_one = record.sudo().activity_ids.filtered(lambda a: a.technical_usage == usage)[:1]
        if open_one:
            vals = {'summary': summary, 'date_deadline': deadline}
            if not self.env['hcm.policy']._can_be_told(open_one.user_id):
                vals['user_id'] = user.id       # pengingat bawaan bisa terbit atas nama akun sistem
            open_one.write(vals)
        else:
            record.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=summary, date_deadline=deadline, technical_usage=usage)
        return True

    @api.model
    def _cron_radar(self):
        for policy in self.env['hcm.policy'].sudo().search([]):
            company = self.with_company(policy.company_id)
            for step in company._radar_steps():
                step(policy)

    @api.model
    def _radar_steps(self):
        return [self._radar_contracts, self._radar_probation, self._radar_documents, self._radar_assets]

    @api.model
    def _today(self, company):
        return fields.Date.context_today(self.with_context(tz=company.tz or company.partner_id.tz or 'Asia/Jakarta'))

    def _radar_contracts(self, policy):
        today, days = self._today(policy.company_id), day_list(policy.reminder_days)
        for employee in self.env['hr.employee'].sudo().search([('company_id', '=', policy.company_id.id), ('contract_date_end', '!=', False), ('departure_id', '=', False),
                                                               ('contract_date_end', '>=', today), ('contract_date_end', '<=', today + timedelta(days=days[0]))]):
            end = employee.contract_date_end
            threshold = self._threshold((end - today).days, days)
            self._remind(employee, employee, self._receiver(employee, policy), f'contract:{employee.id}:{end}:{threshold}',
                         self.env._('Kontrak %(name)s berakhir %(days)s hari lagi. Perpanjang atau akhiri.', name=employee.name, days=(end - today).days), end, 'hr_expiring_contract')

    def _radar_probation(self, policy):
        today, days = self._today(policy.company_id), sorted(day_list(policy.probation_days))
        for employee in self.env['hr.employee'].sudo().search([('company_id', '=', policy.company_id.id), ('trial_date_end', '>=', today), ('contract_date_start', '<=', today)]):
            worked = (today - employee.contract_date_start).days
            reached = [d for d in days if worked >= d]
            if not reached:
                continue
            user = employee.parent_id.user_id or self._receiver(employee, policy)
            self._remind(employee, employee, user, f'probation:{employee.id}:{employee.contract_date_start}:{reached[-1]}',
                         self.env._('Tinjau masa percobaan %(name)s (hari ke-%(day)s). Berakhir %(end)s.', name=employee.name, day=worked, end=employee.trial_date_end.strftime('%d/%m/%Y')),
                         min(today + timedelta(days=7), employee.trial_date_end), 'hcm_probation')

    def _radar_documents(self, policy):
        today = self._today(policy.company_id)
        documents = self.env['hcm.document'].sudo().search([('company_id', '=', policy.company_id.id), ('is_latest', '=', True), ('date_expiry', '!=', False), ('employee_id.active', '=', True)])
        documents._compute_state()
        for document in documents:
            days = day_list(document.type_id.reminder_days or policy.reminder_days)
            threshold = self._threshold((document.date_expiry - today).days, days)
            if threshold is not None:
                employee = document.employee_id
                text = self.env._('%(doc)s sudah habis masa berlakunya.', doc=document.display_name) if threshold == PASSED else self.env._(
                    '%(doc)s habis %(days)s hari lagi.', doc=document.display_name, days=(document.date_expiry - today).days)
                self._remind(document, employee, self._receiver(employee, policy), f'document:{document.id}:{document.date_expiry}:{threshold}', text, document.date_expiry, 'hcm_document')

    def _radar_assets(self, policy):
        today = self._today(policy.company_id)
        for handover in self.env['hcm.asset.handover'].sudo().search([('company_id', '=', policy.company_id.id), ('state', '=', 'held'), ('date_due', '<', today)]):
            self._remind(handover, handover.employee_id, self._receiver(handover.employee_id, policy), f'asset:{handover.id}:{handover.date_due}',
                         self.env._('%(asset)s belum dikembalikan %(name)s.', asset=handover.equipment_id.name, name=handover.employee_id.name), today, 'hcm_asset')

    @api.autovacuum
    def _gc_old(self):
        self.sudo().search([('create_date', '<', fields.Datetime.now() - relativedelta(years=2))], limit=5000).unlink()

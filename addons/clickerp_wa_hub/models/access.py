"""WaAccessEvaluator: satu-satunya penentu siapa boleh mengirim dokumen apa dari nomor mana (K14).

    izin = (1) akses dokumen ClickERP  ∩  (2) izin pengguna atas nomor  ∩  (3) cakupan nomor

Semuanya aturan pasti. Setiap penolakan menyebut sumbunya supaya layar bisa menjelaskan apa yang harus diperbaiki."""
from odoo import api, models
from odoo.exceptions import UserError

from .inbox import CATEGORIES

DOCUMENT, INBOX, SCOPE = 'document', 'inbox', 'scope'
AXIS_LABELS = {DOCUMENT: 'Dokumen', INBOX: 'Izin nomor', SCOPE: 'Cakupan nomor'}
# Nomor departemen yang didahulukan bila tidak ada nomor sendiri.
DEPARTMENTS = {'account.move': ['finance'], 'hr.applicant': ['hr']}
DEFAULT_DEPARTMENTS = ['cs_shared']


class WaAccess(models.AbstractModel):
    _name = 'clickerp.wa.access'
    _description = 'Penentu Izin Kirim WhatsApp'

    # ------------------------------------------------------------------ API untuk layar dan modul lain (selalu atas nama pemanggil)
    @api.model
    def evaluate(self, res_model, res_id, inbox_id, category='transactional'):
        record, inbox = self._target(res_model, res_id), self.env['clickerp.wa.inbox'].sudo().browse(int(inbox_id)).exists()
        result = self._evaluate(self.env.user, record, inbox, category)
        return self._public(result)

    @api.model
    def resolve(self, res_model, res_id, category=None):
        return self._public(self._resolve(self.env.user, self._target(res_model, res_id), category))

    def _target(self, res_model, res_id):
        if res_model not in self.env or self.env[res_model]._abstract or self.env[res_model]._transient:
            raise UserError(self.env._('Jenis dokumen tidak dikenal.'))
        return self.env[res_model].browse(int(res_id))

    @api.model
    def _public(self, result):
        return {k: (v.id if isinstance(v, models.BaseModel) and len(v) < 2 else v.ids if isinstance(v, models.BaseModel) else v) for k, v in result.items()}

    # ------------------------------------------------------------------ sumbu 1: dokumen
    @api.model
    def _document(self, user, record):
        """→ dict(ok, authority, owner, binding, reasons). authority: own | free | delegate."""
        env = self.env
        binding = env['clickerp.wa.model.binding']._for_model(record._name)
        out = {'ok': False, 'authority': '', 'owner': env['res.users'], 'binding': binding, 'reasons': []}

        def deny(code, message):
            out['reasons'].append({'axis': DOCUMENT, 'code': code, 'message': message})
            return out

        if not binding or binding.dispatch_mode == 'disabled':
            return deny('module_disabled', env._('Kirim WhatsApp dimatikan untuk jenis dokumen ini.'))
        target = record.with_user(user)
        if not target.exists() or not target.has_access('read'):
            return deny('document_access', env._('Anda tidak punya akses ke dokumen ini.'))
        owner = record.sudo()[binding.owner_field] if binding.owner_field and binding.owner_field in record._fields else env['res.users']
        out['owner'] = owner
        if not owner or owner == user:
            out['authority'] = 'own'
        elif binding.free_group_ids & user.all_group_ids or self._in_charge(user, record):
            out['authority'] = 'free'
        elif self._delegations(user, owner):
            out['authority'] = 'delegate'
        else:
            return deny('document_owner', env._('Dokumen ini milik %s. Minta delegasi aktif kepada Manajer Penjualan atau Pengelola WhatsApp.', owner.name))
        out['ok'] = True
        return out

    @api.model
    def _in_charge(self, user, record):
        """Petugas yang sedang mengerjakan dokumen ini walau bukan penanggung jawabnya. Bawaannya tidak ada; modul lain melengkapi."""
        return False

    @api.model
    def _departments(self, user, record):
        """Jenis nomor departemen yang didahulukan bila pengguna tidak punya nomor sendiri."""
        return DEPARTMENTS.get(record._name, DEFAULT_DEPARTMENTS)

    @api.model
    def _delegations(self, user, owner):
        return self.env['clickerp.wa.inbox.permission']._current(user, [
            ('can_act_as_backup', '=', True), ('can_send_from_erp', '=', True), ('inbox_id.inbox_type', '=', 'sales_user'), ('inbox_id.owner_user_id', '=', owner.id)])

    # ------------------------------------------------------------------ sumbu 2 dan 3: nomor
    @api.model
    def _evaluate(self, user, record, inbox, category, document=None, bulk=False, approved=False):
        env = self.env
        document = document or self._document(user, record)
        reasons, binding, owner = list(document['reasons']), document['binding'], document['owner']

        def deny(axis, code, message):
            reasons.append({'axis': axis, 'code': code, 'message': message})

        name = inbox.name or '-'
        if not env['clickerp.wa.user.mapping']._for_user(user):
            deny(INBOX, 'user_unmapped', env._('Akun Anda belum dipasangkan dengan OmniCRM. Hubungi Pengelola WhatsApp.'))
        if not inbox or not inbox.is_active:
            deny(INBOX, 'inbox_inactive', env._('Nomor “%s” tidak aktif.', name))
        rows = env['clickerp.wa.inbox.permission']._current(user, [('inbox_id', '=', inbox.id)])
        usable = rows.filtered('can_send_from_erp')
        backup = False
        if inbox and not usable:
            deny(INBOX, 'inbox_permission', env._('Anda tidak punya izin yang berlaku untuk mengirim dari “%s”.', name))
        elif inbox.inbox_type == 'sales_user' and inbox.owner_user_id != user:
            usable, backup = usable.filtered('can_act_as_backup'), True
            if not usable or owner != inbox.owner_user_id:
                deny(INBOX, 'inbox_not_delegated', env._('“%(inbox)s” dipegang %(owner)s dan hanya dapat dipakai penggantinya untuk dokumen %(owner)s.',
                                                       inbox=name, owner=inbox.owner_user_id.name))
        if bulk and not any(usable.mapped('can_send_bulk')):
            deny(INBOX, 'bulk_permission', env._('Anda tidak punya izin kirim massal dari “%s”.', name))
        if bulk and category == 'marketing' and not approved:
            deny(SCOPE, 'bulk_approval', env._('Promosi massal memerlukan persetujuan lebih dulu.'))
        if inbox:
            if binding and binding not in inbox.binding_ids:
                deny(SCOPE, 'scope_document', env._('“%(inbox)s” tidak boleh dipakai untuk %(doc)s.', inbox=name, doc=binding.name))
            if not inbox[f'allow_{category}']:
                deny(SCOPE, 'scope_category', env._('“%(inbox)s” tidak boleh dipakai untuk pesan %(kind)s.', inbox=name, kind=dict(CATEGORIES)[category].lower()))
            if usable and binding and not any(not r.allowed_binding_ids or binding in r.allowed_binding_ids for r in usable):
                deny(SCOPE, 'permission_document', env._('Izin Anda pada “%(inbox)s” tidak mencakup %(doc)s.', inbox=name, doc=binding.name))
            company = record.sudo().company_id if 'company_id' in record._fields and record.sudo().exists() else False
            if inbox.company_id and company and inbox.company_id != company:
                deny(SCOPE, 'scope_company', env._('“%s” milik perusahaan lain.', name))
        behalf = env['res.users']
        if owner and owner != user and (document['authority'] == 'delegate' or backup or inbox.inbox_type == 'sales_user'):
            behalf = owner
        return {'allowed': not reasons, 'reasons': reasons, 'inbox': inbox, 'backup': backup, 'authority': document['authority'],
                'on_behalf_of': behalf, 'default': any(rows.mapped('is_default_for_user')), 'fallback_warning': False, 'tier': 0}

    # ------------------------------------------------------------------ pilih nomor otomatis, tiga tingkat
    @api.model
    def _resolve(self, user, record, category=None, **limits):
        """Tingkat 1: nomor sendiri. Tingkat 2: nomor penanggung jawab lewat delegasi. Tingkat 3: nomor departemen (ditandai kuning)."""
        env = self.env
        document = self._document(user, record)
        category = category or document['binding'].default_category or 'transactional'
        Permission = env['clickerp.wa.inbox.permission']
        inboxes = Permission._current(user).inbox_id
        wanted = self._departments(user, record)
        options, denied = [], []
        for inbox in inboxes:
            result = self._evaluate(user, record, inbox, category, document=document, **limits)
            if not result['allowed']:
                denied.append(result)
                continue
            own = result['default'] or inbox.owner_user_id == user
            result['tier'] = 1 if own else 2 if result['backup'] else 3
            result['fallback_warning'] = result['tier'] == 3
            order = (result['tier'], not result['default'], inbox.inbox_type not in wanted, inbox.id)
            options.append((order, result))
        options = [r for _order, r in sorted(options, key=lambda o: o[0])]
        candidates = env['clickerp.wa.inbox'].sudo().browse([r['inbox'].id for r in options])
        if options:
            return {**options[0], 'candidates': candidates, 'category': category}
        reasons = list(document['reasons'])
        if not denied:
            result = self._evaluate(user, record, env['clickerp.wa.inbox'].sudo(), category, document=document)
            reasons += [r for r in result['reasons'] if r['code'] == 'user_unmapped']
            reasons.append({'axis': INBOX, 'code': 'no_inbox', 'message': env._('Belum ada nomor WhatsApp yang boleh Anda pakai. Hubungi Pengelola WhatsApp.')})
        for result in denied:
            reasons += [r for r in result['reasons'] if r not in reasons]
        return {'allowed': False, 'reasons': reasons, 'inbox': env['clickerp.wa.inbox'].sudo(), 'candidates': candidates, 'backup': False, 'tier': 0,
                'authority': document['authority'], 'on_behalf_of': env['res.users'], 'default': False, 'fallback_warning': False, 'category': category}

    @api.model
    def _explain(self, reasons):
        return '\n'.join(f"{AXIS_LABELS[r['axis']]}: {r['message']}" for r in reasons)

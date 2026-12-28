"""Catatan perubahan: hanya bertambah. Database menolak perubahan dan penghapusannya, juga yang dikirim langsung lewat SQL.

Catatan baru tidak menunggu satu sama lain, jadi impor besar tidak menahan orang lain. Penyegelannya dikerjakan berkala di `seal.py`."""
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request

ACTIONS = [('create', 'Dibuat'), ('write', 'Diubah'), ('delete', 'Dihapus'), ('export', 'Diekspor'), ('key', 'Kunci API'), ('restart', 'Salinan dimulai lagi')]
ORIGINS = [('screen', 'Layar'), ('import', 'Impor'), ('api', 'Program lain'), ('ai', 'Asisten AI'), ('portal', 'Situs atau portal'), ('system', 'Otomatis')]
WRITER = object()        # dikenali dari objeknya, jadi catatan tidak bisa dibuat dari luar modul ini
CORE = ('date', 'user_ref', 'user_name', 'action', 'origin', 'address', 'res_model', 'res_id', 'document', 'summary', 'details', 'company_ref')


class ChangeLog(models.Model):
    _name = 'clickerp.change.log'
    _description = 'Log Perubahan'
    _order = 'id desc'
    _rec_name = 'document'
    _log_access = False

    date = fields.Datetime('Waktu', required=True, readonly=True, index=True)
    user_ref = fields.Integer('ID Pelaku', readonly=True, index=True)      # bukan tautan: catatannya tetap ada walau orangnya dihapus
    user_name = fields.Char('Pelaku', readonly=True)
    action = fields.Selection(ACTIONS, 'Kejadian', required=True, readonly=True)
    origin = fields.Selection(ORIGINS, 'Lewat', readonly=True)
    address = fields.Char('Alamat IP', readonly=True)
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('ID Data', model_field='res_model', readonly=True)
    model_name = fields.Char('Jenis Data', compute='_compute_model_name')
    document = fields.Char('Data', readonly=True)
    summary = fields.Char('Perubahan', readonly=True)
    details = fields.Text('Rincian Tersimpan', readonly=True)
    detail_html = fields.Html('Rincian', compute='_compute_detail_html', sanitize=False)
    company_ref = fields.Integer('ID Perusahaan', readonly=True)
    company_name = fields.Char('Perusahaan', compute='_compute_company_name')
    seal_id = fields.Many2one('clickerp.change.seal', 'Segel', readonly=True, index='btree_not_null', ondelete='restrict')

    _document_idx = models.Index('(res_model, res_id)')

    def init(self):
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION clickerp_change_log_guard() RETURNS trigger AS $$
            BEGIN
                IF TG_OP = 'UPDATE' THEN
                    IF OLD.seal_id IS NULL AND NEW.seal_id IS NOT NULL AND to_jsonb(OLD) - 'seal_id' = to_jsonb(NEW) - 'seal_id' THEN RETURN NEW; END IF;
                END IF;
                RAISE EXCEPTION 'Log perubahan hanya bertambah' USING ERRCODE = 'check_violation';
            END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_change_log_append_only ON clickerp_change_log;
            CREATE TRIGGER clickerp_change_log_append_only BEFORE UPDATE OR DELETE ON clickerp_change_log FOR EACH ROW EXECUTE FUNCTION clickerp_change_log_guard();
            DROP TRIGGER IF EXISTS clickerp_change_log_no_truncate ON clickerp_change_log;
            CREATE TRIGGER clickerp_change_log_no_truncate BEFORE TRUNCATE ON clickerp_change_log FOR EACH STATEMENT EXECUTE FUNCTION clickerp_change_log_guard()""")

    # ------------------------------------------------------------------ hanya sistem yang menulis
    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('change_log_writer') is not WRITER:
            raise AccessError(self.env._('Log perubahan hanya ditulis oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Log perubahan tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Log perubahan tidak dapat dihapus.'))

    @api.model
    def _record(self, action, model, rows):
        """`rows`: [{'res_id', 'document', 'summary', 'details', 'company'}]. Pelakunya pengguna yang sedang bekerja, juga di balik sudo."""
        user, base = self.env.user or self.env.ref('base.user_root').sudo(), {'date': fields.Datetime.now(), 'action': action, 'res_model': model, 'origin': self._origin_of(), 'address': request.httprequest.remote_addr if request else False}
        return self.sudo().with_context(change_log_writer=WRITER).create([{**base, 'user_ref': user.id, 'user_name': user.sudo().name, 'res_id': row.get('res_id') or 0, 'document': (row.get('document') or '')[:250],
                                    'summary': (row.get('summary') or '')[:500], 'details': json.dumps(row.get('details') or [], ensure_ascii=False, default=str),
                                    'company_ref': row.get('company') or self.env.company.id} for row in rows])

    @api.model
    def _origin_of(self):
        if not request:
            return 'system'
        path, model = request.httprequest.path, str((request.params or {}).get('model') or '')
        if path.startswith(('/json/', '/jsonrpc', '/xmlrpc')):
            return 'api'
        if model.startswith('clickerp.ai') or '/mcp' in path or '/ai/' in path:
            return 'ai'
        if model == 'base_import.import':
            return 'import'
        return 'portal' if not self.env.user or self.env.user.share or self.env.user._is_public() else 'screen'

    # ------------------------------------------------------------------ menampilkan
    @api.depends('res_model')
    def _compute_model_name(self):
        names = {model.model: model.name for model in self.env['ir.model'].sudo().search([('model', 'in', list(set(self.mapped('res_model'))))])}
        for log in self:
            log.model_name = names.get(log.res_model) or log.res_model

    @api.depends('company_ref')
    def _compute_company_name(self):
        for log in self:
            log.company_name = self.env['res.company'].sudo().browse(log.company_ref).exists().name or '-'

    @api.depends('details')
    def _compute_detail_html(self):
        for log in self:
            log.detail_html = self.env['ir.qweb']._render('clickerp_change_log.details', {'rows': json.loads(log.details or '[]')}) if log.details else False

    def action_open_document(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id).exists() if self.res_model in self.env and self.res_id else None
        if not record:
            raise UserError(self.env._('Datanya sudah tidak ada. Isinya saat itu tersimpan di catatan ini.'))
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def action_same_document(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_change_log.action_change_log'), 'domain': [('res_model', '=', self.res_model), ('res_id', '=', self.res_id)], 'context': {}}

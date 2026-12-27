"""Pemeriksaan mutu dari layar pindai. Aturannya milik modul Mutu; di sini hanya disajikan dan dijalankan dari layar yang sama."""
from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext

FAIL_WIZARD = 'clickerp.quality.fail.wizard'


class BarcodeService(models.AbstractModel):
    _inherit = 'clickerp.barcode.service'

    # ---------- menyajikan ----------
    @api.model
    def _quality_checks(self, doc):
        """Pemeriksaan pada dokumen yang sedang dibuka, menurut urutan pembuatannya."""
        pickings = self._pickings(doc)
        return (doc.quality_check_ids if doc._name == 'mrp.production' else pickings.quality_check_ids).sorted('id')

    @api.model
    def _quality_pending(self, checks):
        waiting = checks.filtered(lambda c: c.required and c.quality_state == 'none' and c.workorder_id.state != 'cancel')
        return waiting._due_now()

    @api.model
    def _ser_check(self, check):
        return {
            'id': check.id, 'title': check.title, 'product': check.product_id.display_name or '', 'serial': check.serial or '',
            'place': check.workorder_id.name or check.picking_id.name or '', 'type': check.test_type, 'required': check.required,
            'state': check.quality_state, 'limits': check.limits or '', 'unit': check.unit or '',
            'measure': check.measure if check.measured else None, 'picture': bool(check.picture),
            'hint': html2plaintext(check.point_id.note or '').strip(), 'by': check.user_id.name or '' if check.quality_state != 'none' else '',
            'action': check.fail_action or '',
        }

    @api.model
    def _data(self, doc):
        data = super()._data(doc)
        checks = self._quality_checks(doc)
        pending = self._quality_pending(checks)
        return {**data, 'checks': [self._ser_check(c) for c in checks], 'checks_pending': len(pending),
                'checks_failed': len(checks.filtered(lambda c: c.quality_state == 'fail' and not c.fail_action))}

    # ---------- memvalidasi ----------
    @api.model
    def _quality_prepare(self, doc):
        """Pemeriksaan per nomor seri baru dibuat setelah nomornya dipindai."""
        if doc._name != 'mrp.production':
            self._pickings(doc)._create_quality_checks()

    @api.model
    def validate(self, model, res_id, backorder=None):
        self._check_access()
        doc = self._container(model, res_id)
        if self._editable(doc):
            self._quality_prepare(doc)
            pending = self._quality_pending(self._quality_checks(doc))
            if pending:
                return self._res('warning', self.env._('Isi pemeriksaan mutunya dulu: %s.', pending._titles()), quality='pending', data=self._data(doc))
        return super().validate(model, res_id, backorder)

    @api.model
    def _after_validate(self, doc, picks, res):
        if isinstance(res, dict) and res.get('res_model') == FAIL_WIZARD:
            wizard = self.env[FAIL_WIZARD].browse(res['res_id'])
            return self._res('warning', self.env._('Ada barang yang gagal pemeriksaan.'), data=self._data(doc), quality='failed', failed={
                'id': wizard.id, 'titles': wizard.check_ids._titles(), 'can_quarantine': wizard.can_quarantine, 'can_release': wizard.can_release,
                'lines': [{'id': line.id, 'product': line.product_id.display_name, 'lot': line.lot_label or '', 'uom': line.uom_id.name,
                           'max': line.qty_done, 'qty': line.qty} for line in wizard.line_ids]})
        return super()._after_validate(doc, picks, res)

    # ---------- mengisi ----------
    @api.model
    def quality_open(self, model, res_id):
        self._check_access()
        doc = self._container(model, res_id)
        if self._editable(doc):
            self._quality_prepare(doc)
        return self._data(doc)

    @api.model
    def quality_fill(self, model, res_id, check_id, result, value=None, picture=None):
        """`result`: 'pass', 'fail', 'measure' (lulus atau gagal menurut batasnya), atau 'reset'."""
        self._check_access()
        doc = self._container(model, res_id)
        if not self._editable(doc):
            raise UserError(self.env._('Dokumen ini sudah selesai, jadi pemeriksaannya tidak bisa diubah dari sini.'))
        check = self._quality_checks(doc).filtered(lambda c: c.id == int(check_id))
        if not check:
            raise UserError(self.env._('Pemeriksaan ini bukan milik dokumen yang sedang dibuka.'))
        if result == 'reset':
            check.do_reset()
            return self._res('ok', self.env._('Silakan periksa ulang.'), data=self._data(doc))
        if check.quality_state != 'none':
            raise UserError(self.env._('“%s” sudah diisi. Klik “Periksa Ulang” bila hasilnya berubah.', check.title))
        if picture:
            check.picture = picture
        if result == 'measure':
            if check.test_type != 'measure' or not isinstance(value, (int, float)) or isinstance(value, bool):
                raise UserError(self.env._('Isi hasil ukurnya dengan angka.'))
            check.do_measure(value)
        elif result == 'pass':
            if check.test_type == 'measure' and not check.measured:
                raise UserError(self.env._('Isi hasil ukurnya dengan angka.'))
            check.do_pass()
        elif result == 'fail':
            check.do_fail()
        else:
            raise UserError(self.env._('Pilihan hasil tidak dikenal.'))
        good = check.quality_state == 'pass'
        return self._res('ok' if good else 'warning', f"{check.title}: {self.env._('Lulus') if good else self.env._('Gagal')}", data=self._data(doc))

    @api.model
    def quality_settle(self, model, res_id, wizard_id, action, lines=None, reason='', backorder=None):
        """Putuskan barang gagal lalu lanjutkan validasi yang tadi berhenti. `action`: 'quarantine' atau 'release'."""
        self._check_access()
        doc = self._container(model, res_id)
        picks = self._pickings(doc).filtered(lambda p: p.state not in ('done', 'cancel'))
        wizard = self.env[FAIL_WIZARD].browse(int(wizard_id)).exists()
        if not wizard or wizard.create_uid != self.env.user or wizard.alert_id or wizard.check_ids - self._quality_checks(doc) or not self._editable(doc):
            raise UserError(self.env._('Daftar barang gagalnya sudah berubah. Klik Validasi lagi.'))
        ctx = {'button_validate_picking_ids': picks.ids} if picks else {}
        if backorder in ('create', 'no'):
            ctx['skip_backorder'] = True
        if backorder == 'no':
            ctx['picking_ids_not_to_backorder'] = picks.ids
        wizard = wizard.with_context(**ctx)
        amounts = {int(line['id']): float(line['qty'] or 0) for line in lines or []}
        for line in wizard.line_ids:
            line.qty = amounts.get(line.id, line.qty)
        if action == 'release':
            wizard.reason = reason
            result = wizard.action_release()
        elif action == 'quarantine':
            result = wizard.action_quarantine()
        else:
            raise UserError(self.env._('Pilihan hasil tidak dikenal.'))
        return self._after_validate(doc, picks, result)

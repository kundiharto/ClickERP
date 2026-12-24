import json

from odoo import models
from odoo.exceptions import UserError


class Base(models.AbstractModel):
    _inherit = 'base'

    def web_save(self, vals, specification, next_id=None):
        """Klien memberi kunci pada tiap data baru. Bila simpanan yang sama datang lagi (jawaban pertama hilang karena koneksi putus, lalu dikirim
        ulang), yang dikembalikan data yang sudah tersimpan, bukan data kembar."""
        save_key = self.env.context.get('clickerp_save_key')
        if self or not save_key or self._transient:
            return super().web_save(vals, specification, next_id=next_id)
        self = self.with_context({k: v for k, v in self.env.context.items() if k != 'clickerp_save_key'})  # noqa: PLW0642
        Key = self.env['clickerp.duplicate.key'].sudo()
        receipt = Key._touch(f'simpan|{self.env.uid}|{self._name}|{save_key}')
        content = Key._digest(json.dumps(vals, sort_keys=True, default=str))
        saved = self.browse(receipt.res_id or ()).exists()
        if saved and receipt.content != content:
            raise UserError(self.env._('Data ini sudah tersimpan sebelum koneksi terputus: %s. Buka data itu, lalu lengkapi perubahan terakhir Anda di sana.',
                                       saved.display_name))
        if not saved:
            rows = super(Base, self).web_save(vals, {})
            saved = self.browse(rows[0]['id'])
            receipt.write({'res_model': self._name, 'res_id': saved.id, 'content': content})
        return self.browse(next_id or saved.id).web_read(specification)

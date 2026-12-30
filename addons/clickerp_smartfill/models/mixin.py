import json

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error, guide_toast

STAGE_LABELS = {'submit': 'Ajukan', 'approve': 'Setujui', 'publish': 'Terbitkan', 'confirm': 'Konfirmasi', 'done': 'Selesai'}


class SmartFillMixin(models.AbstractModel):
    """Penanda Zero-Friction untuk modul lain. Memasang mixin TIDAK mengubah perilaku yang ada:
    - `_zf_ui_tier`           {field: 'primary'|'secondary'|'advanced'} — hanya penanda (dibaca audit & dokumentasi).
    - `_zf_required_on_stage` {stage: [field, ...]} — daftar kelengkapan yang dituntut baru pada tahap itu; ditegakkan hanya bila model
      memanggil `zf_check_stage(stage)` di tombolnya (opt-in), sehingga draf tetap bebas.
    - `_zf_derived`           {field: 'sumber'} — isian yang diturunkan/dibawa dari induk, relasi, atau histori (dokumentasi + audit).
    - `_zf_preset_fields`     [field, ...] — satu-satunya field yang boleh diisi preset.
    - `_zf_draft_required`    [field, ...] atau {'jalur': [field, ...]} — kewajiban saat draf yang ditegakkan KODE (create/constrains),
      bukan atribut `required` field, supaya audit anggaran-gesekan ikut menghitungnya. Dokumentasi saja; tidak menegakkan apa pun.
    Isian otomatis dicatat di `zf_meta` {field: {source, confidence}} dan dibersihkan begitu pengguna mengubah field itu secara manual.
    """
    _name = 'clickerp.smartfill.mixin'
    _description = 'Penanda Zero-Friction dan Catatan Isian Otomatis'

    _zf_ui_tier = {}
    _zf_required_on_stage = {}
    _zf_derived = {}
    _zf_preset_fields = []
    _zf_draft_required = []

    zf_meta = fields.Text('Catatan isian otomatis', copy=False, readonly=True,
                          help='Teknis: field mana yang diisi otomatis, dari sumber apa, dan seberapa yakin. Dipakai untuk menyorot isian yang perlu dicek.')
    zf_low_count = fields.Integer('Isian perlu dicek', compute='_compute_zf_low_count')

    @api.depends('zf_meta')
    def _compute_zf_low_count(self):
        for rec in self:
            rec.zf_low_count = sum(1 for m in rec._zf_meta().values() if m.get('confidence') == 'low')

    # ------------------------------------------------------------------ meta
    def _zf_meta(self):
        self.ensure_one()
        try:
            data = json.loads(self.zf_meta or '{}')
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _zf_set_meta(self, meta):
        super(SmartFillMixin, self.with_context(zf_auto=True)).write({'zf_meta': json.dumps(meta, ensure_ascii=False) if meta else False})

    def write(self, vals):
        """Mengubah field secara manual menghapus tanda "otomatis"-nya (tidak ada sorotan basi)."""
        if not self.env.context.get('zf_auto') and 'zf_meta' not in vals and self and any(k for k in vals):
            res = super().write(vals)
            for rec in self:
                meta = rec._zf_meta()
                kept = {k: v for k, v in meta.items() if k not in vals}
                if kept != meta:
                    rec._zf_set_meta(kept)
            return res
        return super().write(vals)

    # ------------------------------------------------------------------ manifest & kelengkapan per tahap
    @api.model
    def zf_manifest(self):
        """Ringkasan standar untuk model ini: tier tiap field, kelengkapan per tahap, isian turunan."""
        return {'model': self._name, 'ui_tier': dict(self._zf_ui_tier), 'required_on_stage': {k: list(v) for k, v in self._zf_required_on_stage.items()},
                'derived': dict(self._zf_derived), 'preset_fields': list(self._zf_preset_fields)}

    def zf_missing(self, stage):
        """Daftar label field yang belum terisi untuk `stage`."""
        self.ensure_one()
        missing = []
        for name in self._zf_required_on_stage.get(stage, []):
            if not self[name]:
                missing.append(self._fields[name]._description_string(self.env))
        return missing

    def zf_check_stage(self, stage):
        """Panggil di awal tombol Submit/Approve/Publish. Gagal dengan pesan yang menyebut apa yang harus dilengkapi."""
        for rec in self:
            missing = rec.zf_missing(stage)
            if missing:
                raise UserError(self.env._('Lengkapi dulu sebelum "%(stage)s": %(fields)s.',
                                           stage=self.env._(STAGE_LABELS.get(stage, stage)), fields=', '.join(missing)))
        return True

    # ------------------------------------------------------------------ menerapkan hasil SmartFill
    def zf_apply_results(self, results, overwrite=()):
        """Terapkan {field: hasil} ke rekaman. ATURAN: tidak pernah menimpa isian yang sudah ada kecuali field itu disebut eksplisit di
        `overwrite` (pilihan sadar pengguna). Mengembalikan {'applied': [...], 'conflicts': [{field, current, suggested}]}."""
        self.ensure_one()
        applied, conflicts, vals = [], [], {}
        meta = self._zf_meta()
        for name, res in results.items():
            if name not in self._fields or (self._fields[name].readonly and not self._fields[name].store):
                continue
            current = self[name]
            empty = self._zf_is_empty(name)
            suggested = res['value']
            if not empty and name not in overwrite:
                same = (current.id == suggested) if self._fields[name].type == 'many2one' else current == suggested
                if not same:
                    conflicts.append({'field': name, 'label': self._fields[name]._description_string(self.env),
                                      'current': self._zf_display(name), 'suggested': res.get('display') or res['value']})
                continue
            vals[name] = suggested
            meta[name] = {'source': res['source'], 'confidence': res['confidence']}
            applied.append(name)
        if vals:
            self.with_context(zf_auto=True).write(vals)
            self._zf_set_meta(meta)
        return {'applied': applied, 'conflicts': conflicts}

    def _zf_is_empty(self, name):
        """Kosong = belum diisi. Nilai yang sama dengan bawaan field (mis. prioritas '0') dianggap belum dipilih pengguna."""
        value = self[name]
        if not value:
            return True
        field = self._fields[name]
        if field.type in ('selection', 'char', 'integer', 'float', 'monetary'):
            default = self.default_get([name]).get(name)
            return default is not None and value == default
        return False

    def _zf_store_meta(self, applied_meta):
        """Catat field yang diisi UI (sudah ditulis klien) beserta sumber & keyakinannya. Klien tak dipercaya: kontrak diperiksa."""
        self.ensure_one()
        meta = self._zf_meta()
        for name, entry in (applied_meta or {}).items():
            if name in self._fields and isinstance(entry, dict) and entry.get('source') in ('rule', 'lookup', 'ai') \
                    and entry.get('confidence') in ('high', 'medium', 'low'):
                meta[name] = {'source': entry['source'], 'confidence': entry['confidence']}
        self._zf_set_meta(meta)

    def _zf_display(self, name):
        value = self[name]
        field = self._fields[name]
        if field.type == 'many2one':
            return value.display_name
        if field.type == 'selection':
            return dict(field._description_selection(self.env)).get(value, value)
        return value

    # ------------------------------------------------------------------ titik masuk dari UI (PasteOrDropZone)
    def smartfill_apply(self, profile, payload):
        """Dipanggil widget setelah pengguna menekan "Terapkan". `payload` = {fields, overwrite, rows, source_text, attachments}.
        Penerapan khusus diserahkan ke `_smartfill_apply_<profil>` (titik tambat modul); bawaannya hanya mengisi `fields`."""
        self.ensure_one()
        self.check_access('write')
        payload = payload or {}
        if payload.get('applied_meta'):
            self._zf_store_meta(payload['applied_meta'])
        handler = getattr(self, '_smartfill_apply_' + profile.replace('.', '_'), None)
        if handler:
            return handler(payload)
        out = self.zf_apply_results((payload or {}).get('fields') or {}, overwrite=(payload or {}).get('overwrite') or ())
        return {'applied': out['applied'], 'conflicts': out['conflicts'], 'created': 0}

    def _zf_attach_files(self, files):
        """Lampirkan berkas hasil drop ke rekaman ini. Batas 5 MB per berkas dan 10 berkas; yang lebih besar dilewati dengan pesan jelas."""
        self.ensure_one()
        import base64  # noqa: PLC0415
        Att = self.env['ir.attachment']
        made = Att
        skipped = []
        for f in (files or [])[:10]:
            try:
                raw = base64.b64decode(f.get('data') or '', validate=False)
            except (ValueError, TypeError):
                skipped.append(f.get('name') or '?')
                continue
            if not raw or len(raw) > 5 * 1024 * 1024:
                skipped.append(f.get('name') or '?')
                continue
            made |= Att.create({'name': str(f.get('name') or 'berkas')[:200], 'raw': raw, 'res_model': self._name, 'res_id': self.id})
        if skipped:
            raise UserError(self.env._('Berkas tidak dapat dilampirkan (kosong atau lebih dari 5 MB): %s.', ', '.join(skipped)))
        return made

    def _zf_post_source(self, text):
        """Simpan teks asli yang ditempel di chatter (jejak; tidak ada data hilang)."""
        self.ensure_one()
        if text and hasattr(self, 'message_post'):
            from markupsafe import escape  # noqa: PLC0415
            from markupsafe import Markup  # noqa: PLC0415
            self.message_post(body=Markup('<p>%s</p><pre>%s</pre>') % (self.env._('Teks asli yang ditempel (Isian Cepat):'), escape(text[:5000])))

    # ------------------------------------------------------------------ preset
    def _zf_preset_scope(self):
        """Modul menimpa untuk memberi konteks: {'partner_id': id, 'category': 'x'}."""
        return {}

    def action_zf_apply_preset(self):
        self.ensure_one()
        self.check_access('write')
        found = self.env['clickerp.smartfill.preset'].resolve(self._name, self._zf_preset_scope())
        found = {k: v for k, v in found.items() if k in self._zf_preset_fields}
        if not found:
            raise guide_error(self.env, self.env._('Belum ada preset untuk dokumen ini. Isi sekali lalu klik "Simpan sebagai Preset", '
                                       'atau buat di Pengaturan ▸ ClickERP ▸ Preset Isian.'),
                              'clickerp_smartfill.action_smartfill_preset', self.env._('Buka Preset Isian'), operation='create')
        out = self.zf_apply_results(found)
        labels = [self._fields[f]._description_string(self.env) for f in out['applied']]
        kept = [c['label'] for c in out['conflicts']]
        msg = self.env._('Terisi dari preset: %s.', ', '.join(labels)) if labels else self.env._('Tidak ada isian kosong yang perlu diisi preset.')
        if kept:
            msg += ' ' + self.env._('Tidak diubah (sudah Anda isi): %s.', ', '.join(kept))
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Preset diterapkan'), 'message': msg, 'type': 'success', 'sticky': False,
                           'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_zf_save_preset(self):
        self.ensure_one()
        data = {}
        for name in self._zf_preset_fields:
            value = self[name]
            if not value:
                continue
            data[name] = value.id if self._fields[name].type == 'many2one' else value
        if not data:
            raise UserError(self.env._('Isi dulu minimal satu field (mis. kanal atau prioritas) sebelum menyimpan preset.'))
        scope = self._zf_preset_scope()
        preset = self.env['clickerp.smartfill.preset'].create({
            'name': self.env._('Preset dari %s', self.display_name), 'res_model': self._name,
            'scope_kind': 'partner' if scope.get('partner_id') else 'global', 'partner_id': scope.get('partner_id') or False,
            'values_json': json.dumps(data, ensure_ascii=False)})
        return guide_toast(self.env, self.env._('"%(n)s" berisi: %(v)s. Bisa diubah di Pengaturan ▸ ClickERP ▸ Preset Isian.', n=preset.name, v=preset.values_summary),
                           'clickerp_smartfill.action_smartfill_preset', self.env._('Buka Preset Isian'), title=self.env._('Preset tersimpan'))

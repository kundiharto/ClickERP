"""Berkas pengajuan. Isinya bersandi sejak disimpan, dibuka hanya dengan alasan yang tercatat, dan hilang setelah masa simpannya lewat."""
import hashlib
import io
import re
import zlib
from contextlib import suppress

from PIL import Image, ImageOps

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import NO_ACCESS
from odoo.tools.binary import BinaryBytes
from odoo.tools.mimetypes import guess_mimetype
from odoo.tools.pdf import PdfReader

from odoo.addons.clickerp_guide.navigation import guide_error

from .crypt import box
from .statement_line import FINANCE

VERIFIER = 'clickerp_money_control.group_money_verifier'
KINDS = [('transfer', 'Bukti transfer'), ('account', 'Bukti pemilik rekening'), ('identity', 'Identitas (KTP, SIM, atau NPWP)'), ('other', 'Berkas pendukung'), ('payment', 'Bukti bayar')]
REQUEST_KINDS = [row for row in KINDS if row[0] != 'payment']        # bukti bayar hanya dari pelaksananya, tidak pernah dari pelanggan
PDF_BYTES, PHOTO_BYTES = 5 * 1024 * 1024, 15 * 1024 * 1024      # foto ponsel diperkecil sebelum disimpan
PIXELS, SIDE, NODES, FILES = 50_000_000, 2400, 20_000, 12
SWOLLEN = 200 * 1024 * 1024       # jumlah semua aliran setelah dibuka; pindaian berwarna satu halaman sekitar 25 MB
ACTIVE_PDF = {'/JavaScript', '/JS', '/Launch', '/EmbeddedFile', '/EmbeddedFiles', '/SubmitForm', '/ImportData', '/RichMedia', '/XFA'}


def _swells(content):
    """Benar bila aliran yang dimampatkan di PDF ini mengembang tidak wajar. Diperiksa sebelum pembaca PDF membukanya ke memori tanpa batas."""
    left = SWOLLEN
    for match in re.finditer(rb'stream\r?\n(?=[\x08-\x78])', content):
        unpack = zlib.decompressobj()
        with suppress(zlib.error):
            left -= len(unpack.decompress(memoryview(content)[match.end():], left + 1))
        if left < 0:
            return True
    return False


def _plain_pdf(content):
    """Benar bila PDF-nya terbaca sampai tuntas dan tidak memuat skrip, program, atau lampiran. Nama yang disamarkan (#4A) sudah diurai pembacanya."""
    if _swells(content):
        return False
    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
        if reader.is_encrypted or not len(reader.pages):
            return False
        stack, seen, count = [reader.trailer], set(), 0
        while stack:
            node, count = stack.pop(), count + 1
            if count > NODES:
                return False
            if hasattr(node, 'idnum'):
                if (node.idnum, node.generation) in seen:
                    continue
                seen.add((node.idnum, node.generation))
                node = node.get_object()
            if isinstance(node, dict):
                if ACTIVE_PDF & {str(name) for name in node} or str(node.get('/S', '')) in ACTIVE_PDF:
                    return False
                stack += [node.raw_get(name) for name in node]
            elif isinstance(node, list):
                stack += list.__iter__(node)
    except Exception:  # noqa: BLE001  pembaca PDF melempar bermacam galat untuk berkas rusak; semuanya berarti "tidak diterima"
        return False
    return True


def _clean_photo(content, kind):
    """Gambar ditulis ulang: lokasi pengambilan foto dan apa pun yang menempel di belakangnya ikut hilang."""
    with suppress(Exception):
        photo = Image.open(io.BytesIO(content), formats=[kind])
        if photo.width * photo.height > PIXELS:
            return None
        photo = ImageOps.exif_transpose(photo).convert('RGB')
        photo.thumbnail((SIDE, SIDE))
        clean, out = Image.new('RGB', photo.size), io.BytesIO()
        clean.paste(photo)
        clean.save(out, kind, **({'quality': 88} if kind == 'JPEG' else {'optimize': True}))
        return out.getvalue()
    return None


class RefundEvidence(models.Model):
    _name = 'clickerp.refund.evidence'
    _description = 'Berkas Pengajuan'
    _order = 'id'

    request_id = fields.Many2one('clickerp.refund.request', 'Pengajuan', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True, index=True)
    kind = fields.Selection(KINDS, 'Jenis', required=True, readonly=True)
    name = fields.Char('Nama Berkas', required=True, readonly=True)
    mimetype = fields.Char('Format', readonly=True)
    sha256 = fields.Char('Sidik Berkas', readonly=True)
    sealed = fields.Binary('Isi Bersandi', attachment=True, readonly=True, groups=NO_ACCESS)
    state = fields.Selection([('new', 'Belum Diperiksa'), ('accepted', 'Diterima'), ('refused', 'Ditolak')], 'Pemeriksaan', default='new', required=True, readonly=True)
    checked_by_id = fields.Many2one('res.users', 'Diperiksa Oleh', readonly=True)
    purged_at = fields.Datetime('Isinya Dihapus Pada', readonly=True)

    shared = fields.Boolean(readonly=True, help='Bukti satu berkas bank untuk beberapa pengembalian.')

    _payment_once = models.UniqueIndex("(company_id, sha256) WHERE kind = 'payment' AND state <> 'refused' AND NOT shared", 'Bukti bayar ini sudah dipakai pembayaran lain.')
    _transfer_once = models.UniqueIndex("(company_id, sha256) WHERE kind = 'transfer' AND state <> 'refused'", 'Bukti transfer ini sudah dipakai di pengajuan lain.')

    # ------------------------------------------------------------------ menyimpan
    @api.model
    def _inspect(self, content):
        """→ (isi yang disimpan, jenis berkas), atau galat untuk pelanggan."""
        wrong = UserError(self.env._('Berkasnya harus PDF, JPG, atau PNG yang bisa dibuka. PDF paling besar 5 MB dan tidak bersandi; foto paling besar 15 MB.'))
        kind = guess_mimetype(content or b'')
        if kind == 'application/pdf':
            if len(content) > PDF_BYTES or not _plain_pdf(content):
                raise wrong
            return content, kind
        photo = {'image/png': 'PNG', 'image/jpeg': 'JPEG'}.get(kind)
        clean = _clean_photo(content, photo) if photo and len(content) <= PHOTO_BYTES else None
        if not clean:
            raise wrong
        return clean, kind

    def _purpose(self):
        return f'evidence:{self.sudo().request_id.token}:{self.kind}'

    @api.model
    def _store(self, request, kind, name, content, siblings=None, shared=False):
        if kind not in dict(KINDS):
            raise UserError(self.env._('Pilih jenis berkasnya.'))
        if not box.ready():
            raise UserError(self.env._('Berkas belum bisa diterima. Hubungi kami.'))
        kept, mimetype = self._inspect(content)
        digest = hashlib.sha256(content).hexdigest()
        old = request.evidence_ids.filtered(lambda e: e.kind == kind and e.kind != 'other')
        if request.state == 'draft' or request.staff_id:
            old.filtered(lambda e: e.state == 'new').unlink()
        if kind == 'payment':
            used = self.search([('company_id', '=', request.company_id.id), ('kind', '=', 'payment'), ('sha256', '=', digest), ('state', '!=', 'refused'), ('request_id', 'not in', (siblings or request).ids)], limit=1)
            if used:
                raise UserError(self.env._('Bukti ini sudah dipakai untuk %s. Setiap pembayaran punya buktinya sendiri.', used.request_id.name))
        elif len(request.evidence_ids) >= FILES:
            raise UserError(self.env._('Berkasnya sudah terlalu banyak. Hubungi kami bila masih ada yang perlu dikirim.'))
        if kind == 'transfer' and self.search_count([('company_id', '=', request.company_id.id), ('kind', '=', 'transfer'), ('sha256', '=', digest), ('state', '!=', 'refused')], limit=1):
            raise UserError(self.env._('Bukti transfer ini sudah pernah dipakai. Unggah bukti untuk transfer yang Anda ajukan sekarang.'))
        evidence = self.create({'request_id': request.id, 'kind': kind, 'name': (name or '').replace('\\', '/').rsplit('/', 1)[-1].strip()[-120:] or 'berkas', 'mimetype': mimetype, 'sha256': digest, 'shared': shared,
                                **({'state': 'accepted', 'checked_by_id': self.env.uid} if kind == 'payment' else {})})
        evidence.sealed = BinaryBytes(box.encrypt_bytes(kept, evidence._purpose()))
        return evidence

    def _open(self):
        self.ensure_one()
        sealed = self.sudo().sealed
        if not sealed:
            raise UserError(self.env._('Isi berkas ini sudah dihapus setelah masa simpannya lewat. Sidik dan catatan pemeriksaannya tetap ada.'))
        return box.decrypt_bytes(sealed.content, self._purpose())

    def _purge(self):
        for evidence in self.sudo().filtered(lambda e: e.sealed and e.kind != 'payment'):      # bukti bayar bagian dari pembukuan
            evidence.write({'sealed': False, 'name': self.env._('(dihapus)'), 'purged_at': fields.Datetime.now()})
            evidence.request_id._event('evidence_purged', evidence._label())

    def _label(self):
        """Untuk jejak kejadian, yang tidak bisa dihapus: tanpa nama berkas, karena namanya sering memuat NIK atau nama orang."""
        return dict(KINDS)[self.kind]

    # ------------------------------------------------------------------ petugas
    def _need_finance(self):
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Berkas pelanggan hanya dibuka Keuangan.'))
        self.check_access('read')

    def action_open(self):
        """Dicatat dulu, baru dibuka. Izinnya sekali pakai dan tersimpan di sesi orang ini saja."""
        self.ensure_one()
        self._need_finance()
        from odoo.http import request as http
        if self.purged_at:
            self._open()
        self.request_id._event('evidence_opened', self._label(), sha256=self.sha256)
        if http:
            http.session['money_file'] = [self.id, fields.Datetime.to_string(fields.Datetime.now())]
        return {'type': 'ir.actions.act_url', 'url': f'/uang-masuk/berkas/{self.id}', 'target': 'download'}

    def _judge(self, state, action):
        self._need_finance()
        for request, files in self.grouped('request_id').items():
            request._lock('submitted', 'review', 'revise')
            files.sudo().write({'state': state, 'checked_by_id': self.env.uid})
            for evidence in files:
                request._event(action, evidence._label(), sha256=evidence.sha256)
            request._advance()
        return True

    def action_accept(self):
        """Menerima bukti rekening berarti membenarkan rekening tujuannya, jadi hanya untuk orang yang ditunjuk."""
        if any(evidence.kind == 'account' for evidence in self) and not self.env.user.has_group(VERIFIER):
            raise guide_error(self.env, self.env._('Bukti rekening diperiksa Pemeriksa Rekening. Orangnya ditunjuk di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'), record=self[:1], kind=AccessError)
        if self.env.user in self.sudo().request_id.staff_id:
            raise UserError(self.env._('Anda yang membuatkan pengajuan ini, jadi berkasnya diperiksa rekan lain.'))
        return self._judge('accepted', 'evidence_accepted')

    def action_refuse(self):
        return self._judge('refused', 'evidence_refused')

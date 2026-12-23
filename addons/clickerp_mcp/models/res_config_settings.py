from urllib.parse import urlsplit

from odoo import api, fields, models
from odoo.exceptions import UserError

from .client import LOOPBACK
from .connection import DEFAULT_PER_DAY, DEFAULT_PER_MINUTE


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_mcp_enabled = fields.Boolean('Nyalakan sambungan aplikasi AI', config_parameter='clickerp_mcp.enabled',
                                          help='Mematikannya langsung menghentikan semua aplikasi yang tersambung; koneksinya tidak dihapus.')
    clickerp_mcp_public_url = fields.Char('Alamat ClickERP', config_parameter='clickerp_mcp.public_url',
                                          help='Alamat yang dibuka aplikasi AI, mis. https://erp.perusahaan.com. Kosong = alamat server yang tercatat.')
    clickerp_mcp_per_minute = fields.Integer('Batas per menit', config_parameter='clickerp_mcp.per_minute', default=DEFAULT_PER_MINUTE,
                                             help='Jumlah permintaan per menit untuk tiap koneksi. Selalu berlaku; tidak bisa dimatikan.')
    clickerp_mcp_per_day = fields.Integer('Batas per hari', config_parameter='clickerp_mcp.per_day', default=DEFAULT_PER_DAY,
                                          help='Jumlah permintaan per hari untuk tiap koneksi.')
    clickerp_mcp_oauth_enabled = fields.Boolean('Izinkan masuk lewat peramban', config_parameter='clickerp_mcp.oauth_enabled',
                                                help='Diperlukan aplikasi AI berbasis web. Pengguna masuk ke ClickERP lalu memilih sendiri data yang dibuka.')
    clickerp_mcp_allow_documents = fields.Boolean('Kenali aplikasi otomatis', config_parameter='clickerp_mcp.allow_documents', default=True,
                                                  help='Aplikasi dikenali dari dokumen identitas di situs resminya. Matikan bila hanya aplikasi yang Anda daftarkan yang boleh masuk.')
    clickerp_mcp_allow_dynamic = fields.Boolean('Izinkan aplikasi mendaftar sendiri', config_parameter='clickerp_mcp.allow_dynamic',
                                                help='Cara lama dan paling longgar: siapa pun dapat mendaftarkan aplikasi. Nyalakan hanya bila aplikasi Anda memintanya.')
    clickerp_mcp_allowed_origins = fields.Char('Alamat situs tambahan', config_parameter='clickerp_mcp.allowed_origins',
                                               help='Situs lain yang boleh memanggil ClickERP langsung dari peramban, dipisah koma. Biasanya kosong.')
    clickerp_mcp_endpoint = fields.Char('Alamat sambungan', compute='_compute_clickerp_mcp_endpoint')
    clickerp_mcp_local = fields.Boolean(compute='_compute_clickerp_mcp_endpoint')

    @api.depends('clickerp_mcp_public_url')
    def _compute_clickerp_mcp_endpoint(self):
        fallback = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            base = (rec.clickerp_mcp_public_url or fallback).strip().rstrip('/')
            rec.clickerp_mcp_endpoint = base + '/mcp'
            rec.clickerp_mcp_local = urlsplit(base).hostname in LOOPBACK

    def set_values(self):
        for rec in self:
            rec.clickerp_mcp_public_url = (rec.clickerp_mcp_public_url or '').strip().rstrip('/')
            if rec.clickerp_mcp_enabled:
                parts = urlsplit(rec.clickerp_mcp_endpoint)
                if not parts.hostname or parts.scheme not in ('http', 'https'):
                    raise UserError('Alamat ClickERP harus lengkap, mis. https://erp.perusahaan.com.')
                if parts.scheme == 'http' and parts.hostname not in LOOPBACK:
                    raise UserError('Aplikasi AI hanya boleh tersambung lewat HTTPS, agar kunci dan data tidak terbaca di jaringan. '
                                    'Isi “Alamat ClickERP” dengan alamat https://, atau http://localhost untuk pemakaian di komputer ini saja.')
                # Disimpan tetap: alamat tercatat server bisa berubah sendiri saat Administrator masuk dari alamat lain.
                rec.clickerp_mcp_public_url = rec.clickerp_mcp_endpoint.removesuffix('/mcp')
        return super().set_values()

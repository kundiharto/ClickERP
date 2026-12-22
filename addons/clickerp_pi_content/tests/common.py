"""Dasar tes Konten. Tidak ada satu tes pun yang membuat permintaan jaringan: `_resolve`/`_fetch` pemeriksa tautan diganti,
dan `socket.create_connection` dibuat menggagalkan tes bila sempat dipanggil."""
import socket
from unittest.mock import patch

from odoo.addons.clickerp_pi_creative.tests.common import CreativeCommon

PUBLIC_IP = '93.184.216.34'


class ContentCommon(CreativeCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users']

        def user(login, *groups):
            return Users.create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                 'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        cls.writer = user('pk_writer', 'clickerp_pi_core.group_pi_content')
        cls.editor = user('pk_editor', 'clickerp_pi_content.group_pi_content_manager')
        cls.editor2 = user('pk_editor2', 'clickerp_pi_content.group_pi_content_manager')
        cls.site = cls.env['pi.website'].with_user(cls.editor).create({'name': 'Situs Uji', 'base_url': 'https://www.contoh-uji.co.id'})
        cls.site2 = cls.env['pi.website'].with_user(cls.editor).create({'name': 'Toko Uji', 'base_url': 'https://toko-uji.co.id'})

    def setUp(self):
        super().setUp()
        self.dns = {}                # host -> daftar alamat
        self.responses = {}          # url -> (status, location) | Exception
        self.requests = []           # (metode, url, alamat)
        checker = self.env.registry['pi.link.checker']

        def resolve(_self, host, port):
            value = self.dns.get(host, [PUBLIC_IP])
            if isinstance(value, Exception):
                raise value
            return value

        def fetch(_self, method, scheme, host, port, address, target):
            url = f'{scheme}://{host}{target}'
            self.requests.append((method, url, address))
            value = self.responses.get((method, url), self.responses.get(url, (200, None)))
            if isinstance(value, Exception):
                raise value
            return value

        def forbidden(*_a, **_k):
            raise AssertionError('Tes tidak boleh membuat sambungan jaringan sungguhan')
        for patcher in (patch.object(checker, '_resolve', resolve), patch.object(checker, '_fetch', fetch),
                        patch.object(socket, 'getaddrinfo', forbidden)):
            patcher.start()
            self.addCleanup(patcher.stop)

    # --- pembantu
    def content(self, products, title='Cara kerja anemometer', user=None, **vals):
        return self.env['pi.content'].with_user(user or self.writer).create(
            {'title': title, 'product_ids': [(6, 0, products.ids)], 'website_ids': [(6, 0, self.site.ids)], **vals})

    def approve(self, content, body='<p>Isi artikel tanpa harga.</p>', offers=None, approver=None):
        content = content.with_user(self.writer)
        if content.state in ('idea', 'planned'):
            content.action_start()
        version = content.current_version_id
        vals = {'body': body}
        if offers is not None:
            vals['offer_version_ids'] = [(6, 0, offers.ids)]
        version.write(vals)
        version.action_submit()
        version.approval_request_id.with_user(approver or self.editor).action_approve()
        return version

    def publish(self, content, url='https://www.contoh-uji.co.id/artikel/anemometer', **approve):
        version = self.approve(content, **approve)
        content.with_user(self.writer).action_schedule()
        publication = content.publication_ids.filtered(lambda p: p.state == 'scheduled')
        publication.with_user(self.writer).write({'url': url})
        publication.with_user(self.writer).action_publish()
        return version, publication

    def tasks(self, record, code):
        return self.env['project.task'].search([('pi_origin_model', '=', record._name), ('pi_origin_id', '=', record.id),
                                                ('pi_task_code', '=like', code + '%')])

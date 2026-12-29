import re
from unittest.mock import patch

from psycopg2.errors import SerializationFailure

from odoo import fields, sql_db
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

T = 'clickerp.helpdesk.ticket'


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        agent = cls.env.ref('clickerp_helpdesk.group_helpdesk_user').id
        base = cls.env.ref('base.group_user').id
        mk = lambda n: Users.create({'name': n, 'login': n.lower().replace(' ', '_'), 'email': n.lower().replace(' ', '_') + '@example.com',
                                     'group_ids': [(6, 0, [base, agent])]})
        cls.a1, cls.a2, cls.a3 = mk('Agen Satu'), mk('Agen Dua'), mk('Agen Tiga')
        cls.stage_new = cls.env.ref('clickerp_helpdesk.stage_new')
        cls.stage_prog = cls.env.ref('clickerp_helpdesk.stage_progress')
        cls.stage_done = cls.env.ref('clickerp_helpdesk.stage_solved')
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Uji', 'email': 'pelanggan@example.com'})
        cls.team = cls.env['clickerp.helpdesk.team'].create({
            'name': 'Tim Uji', 'visibility': 'internal', 'member_ids': [(6, 0, (cls.a1 | cls.a2 | cls.a3).ids)],
            'stage_ids': [(6, 0, (cls.stage_new | cls.stage_prog | cls.stage_done).ids)], 'auto_close_stage_id': cls.stage_done.id})

    def _ticket(self, **kw):
        vals = {'name': 'Tiket Uji', 'team_id': self.team.id, 'partner_id': self.customer.id}
        vals.update(kw)
        return self.env[T].create(vals)


@tagged('post_install', '-at_install', 'clickerp_helpdesk')
class TestHelpdesk(Common):

    def test_01_defaults(self):
        t = self._ticket()
        self.assertTrue(t.code.startswith('TKT-'))
        self.assertEqual(t.stage_id, self.stage_new)
        self.assertFalse(t.closed)
        self.assertEqual(t.partner_email, 'pelanggan@example.com')
        t.stage_id = self.stage_done
        self.assertTrue(t.closed)
        self.assertTrue(t.close_date)
        self.assertIsInstance(t.hours_to_close, float)
        t.stage_id = self.stage_prog
        self.assertFalse(t.close_date)

    def test_02_assign_random_round_robin(self):
        self.team.assign_method = 'random'
        got = [self._ticket().user_id for _ in range(4)]
        self.assertEqual(got[:3], list(self.team.member_ids.sorted('id')))
        self.assertEqual(got[3], got[0])

    def test_03_assign_balanced(self):
        self.team.assign_method = 'balanced'
        self._ticket(user_id=self.a1.id)
        self._ticket(user_id=self.a1.id)
        self._ticket(user_id=self.a2.id)
        self.assertEqual(self._ticket().user_id, self.a3)

    def test_04_assign_expertise(self):
        tag_net = self.env['clickerp.helpdesk.tag'].create({'name': 'Jaringan'})
        tag_bill = self.env['clickerp.helpdesk.tag'].create({'name': 'Tagihan'})
        self.team.write({'assign_method': 'expertise', 'expertise_ids': [
            (0, 0, {'user_id': self.a1.id, 'tag_ids': [(6, 0, tag_net.ids)]}),
            (0, 0, {'user_id': self.a2.id, 'tag_ids': [(6, 0, tag_bill.ids)]})]})
        self.assertEqual(self._ticket(tag_ids=[(6, 0, tag_bill.ids)]).user_id, self.a2)
        self.assertEqual(self._ticket(tag_ids=[(6, 0, tag_net.ids)]).user_id, self.a1)
        self.assertFalse(self._ticket().user_id)  # tanpa label tetap belum ditugaskan

    def test_05_sla_lifecycle(self):
        sla = self.env['clickerp.helpdesk.sla'].create({
            'name': '8 jam selesai', 'team_id': self.team.id, 'priority': '2', 'stage_id': self.stage_done.id, 'time_hours': 8})
        low = self._ticket(priority='0')
        self.assertFalse(low.sla_ids)
        t = self._ticket(priority='2')
        self.assertEqual(len(t.sla_ids), 1)
        self.assertEqual(t.sla_ids.status, 'ongoing')
        self.assertTrue(t.sla_deadline > fields.Datetime.now())
        low.priority = '3'
        self.assertEqual(len(low.sla_ids), 1)
        t.priority = '1'
        self.assertFalse(t.sla_ids, 'turun di bawah kriteria → SLA dilepas')
        t.priority = '2'
        t.stage_id = self.stage_done
        self.assertEqual(t.sla_ids.status, 'success')
        self.assertFalse(t.sla_failed)
        # gagal: tenggat lewat
        late = self._ticket(priority='2')
        late.sla_ids.deadline = fields.Datetime.subtract(fields.Datetime.now(), hours=1)
        self.env[T]._cron_sla()
        self.assertEqual(late.sla_ids.status, 'failed')
        self.assertTrue(late.sla_failed)
        late.stage_id = self.stage_done
        self.assertEqual(late.sla_ids.status, 'failed', 'tetap gagal walau tahap kemudian tercapai')
        sla.unlink()

    def test_06_sla_criteria_tags_and_customers(self):
        tag = self.env['clickerp.helpdesk.tag'].create({'name': 'VIP'})
        other = self.env['res.partner'].create({'name': 'Lain'})
        self.env['clickerp.helpdesk.sla'].create({'name': 'VIP', 'team_id': self.team.id, 'tag_ids': [(6, 0, tag.ids)],
                                                  'partner_ids': [(6, 0, self.customer.ids)], 'stage_id': self.stage_prog.id, 'time_hours': 2})
        self.assertFalse(self._ticket().sla_ids)
        self.assertFalse(self._ticket(tag_ids=[(6, 0, tag.ids)], partner_id=other.id).sla_ids)
        self.assertTrue(self._ticket(tag_ids=[(6, 0, tag.ids)]).sla_ids)

    def test_07_first_response(self):
        t = self._ticket()
        self.assertFalse(t.first_response_date)
        t.with_user(self.a1).message_post(body='Tolong cek stoknya', message_type='comment', subtype_xmlid='mail.mt_note')
        t.with_user(self.a1).message_post(body='Tanpa jenis', message_type='comment')
        self.assertFalse(t.first_response_date, 'catatan internal tidak sampai ke pelanggan')
        t.with_user(self.a1).message_post(body='Halo', message_type='comment', subtype_xmlid='mail.mt_comment')
        self.assertTrue(t.first_response_date)
        self.assertIsInstance(t.hours_to_first_response, float)

    def test_08_merge(self):
        a, b = self._ticket(name='A', description='<p>aaa</p>'), self._ticket(name='B', description='<p>bbb</p>')
        b.message_post(body='pesan b', message_type='comment')
        wiz = self.env['clickerp.helpdesk.merge.wizard'].create({'ticket_ids': [(6, 0, (a | b).ids)], 'target_id': a.id})
        wiz.action_merge()
        self.assertFalse(b.active)
        self.assertEqual(b.merged_into_id, a)
        self.assertIn('bbb', a.description)
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', T), ('res_id', '=', a.id), ('body', 'ilike', 'pesan b')]))
        with self.assertRaises(UserError):
            self.env['clickerp.helpdesk.merge.wizard'].create({'ticket_ids': [(6, 0, a.ids)], 'target_id': a.id}).action_merge()

    def test_09_rating_and_stage_mail(self):
        self.team.use_rating = True
        t = self._ticket()
        t.stage_id = self.stage_done
        mail = self.env['mail.mail'].sudo().search([('model', '=', T), ('res_id', '=', t.id)], limit=1)
        self.assertIn('/helpdesk/rate/%s/5' % t.rating_token, mail.body_html)
        t.submit_rating('5', 'Mantap')
        self.assertEqual(t.rating_value, 5)
        with self.assertRaises(UserError):
            t.submit_rating('9')

    def test_10_auto_close(self):
        self.team.write({'use_auto_close': True, 'auto_close_days': 3})
        t = self._ticket()
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_helpdesk_ticket SET write_date = now() - interval '5 days' WHERE id = %s", [t.id])
        t.invalidate_recordset()
        self.env['clickerp.helpdesk.team']._cron_auto_close()
        self.assertTrue(t.closed)

    def test_11_customer_close_and_lead(self):
        t = self._ticket()
        with self.assertRaises(AccessError):
            t.action_customer_close()
        self.team.allow_customer_close = True
        t.action_customer_close()
        self.assertTrue(t.closed)
        if 'crm.lead' not in self.env:
            with self.assertRaises(UserError):
                t.action_convert_to_lead()

    def test_12_email_ingest(self):
        t = self.env[T].message_new({'subject': 'Printer rusak', 'body': '<p>tolong</p>', 'email_from': 'x@example.com'},
                                    {'team_id': self.team.id})
        self.assertEqual(t.name, 'Printer rusak')
        self.assertEqual(t.team_id, self.team)
        self.assertEqual(t.partner_email, 'x@example.com')

    def test_13_team_alias(self):
        self.team.alias_name = 'bantuan-uji'
        self.assertEqual(self.team.alias_id.alias_model_id.model, T)

    def test_14_private_team_visibility(self):
        private = self.env['clickerp.helpdesk.team'].create({'name': 'Privat', 'visibility': 'invited', 'member_ids': [(6, 0, self.a1.ids)],
                                                              'stage_ids': [(6, 0, self.stage_new.ids)]})
        t = self._ticket(team_id=private.id)
        self.env.flush_all()
        self.assertIn(t, self.env[T].with_user(self.a1).search([]))
        self.assertNotIn(t, self.env[T].with_user(self.a2).search([]))

    def test_15_views(self):
        for model, views in ((T, ['form', 'kanban', 'list', 'search', 'pivot', 'graph']), ('clickerp.helpdesk.team', ['form', 'kanban', 'list']),
                             ('clickerp.helpdesk.ticket.sla', ['list', 'pivot', 'graph', 'search']), ('clickerp.helpdesk.merge.wizard', ['form'])):
            self.env[model].get_views([(False, v) for v in views])


@tagged('post_install', '-at_install', 'clickerp_helpdesk')
class TestHelpdeskHttp(Common, HttpCase):

    def _csrf(self):
        return self.csrf_token()

    def test_public_form_sent_twice_at_the_same_moment(self):
        """Tombol Kirim diklik dua kali: kiriman kedua gagal serialisasi, lalu diulang otomatis oleh Odoo dan masuk ke tiket pertama."""
        team = self.env.ref('clickerp_helpdesk.team_support')
        db = sql_db.db_connect(self.env.cr.dbname)
        with db.cursor() as one, db.cursor() as two:
            two.execute('SELECT 1')
            team.with_env(self.env(cr=one))._lock_public_form()
            one.commit()
            with self.assertRaises(SerializationFailure), self.assertLogs('odoo.sql_db', 'ERROR'):
                team.with_env(self.env(cr=two))._lock_public_form()
            two.rollback()

    def test_public_form_takes_the_lock_before_reading(self):
        self.authenticate(None, None)
        team, steps = self.env.ref('clickerp_helpdesk.team_support'), []
        find = type(self.env['res.partner'])._clickerp_find_or_create
        with patch.object(type(team), '_lock_public_form', lambda _self: steps.append('kunci')), \
                patch.object(type(self.env['res.partner']), '_clickerp_find_or_create', lambda *a, **k: steps.append('cari kontak') or find(*a, **k)):
            self.url_open('/helpdesk/%s/submit' % team.id, data={'csrf_token': self._csrf(), 'customer_name': 'Tamu', 'email': 'urut@example.com',
                                                                'subject': 'Uji urutan', 'description': 'x'})
        self.assertEqual(steps[:2], ['kunci', 'cari kontak'])

    def test_public_form_and_rating(self):
        self.authenticate(None, None)
        team = self.env.ref('clickerp_helpdesk.team_support')
        res = self.url_open('/helpdesk/%s' % team.id)
        self.assertEqual(res.status_code, 200)
        self.assertIn('csrf_token', res.text)
        self.assertEqual(self.url_open('/helpdesk/%s' % self.team.id).status_code, 404, 'tim internal tidak punya formulir publik')
        data = {'csrf_token': self._csrf(), 'customer_name': 'Tamu Baru', 'email': 'tamu@example.com', 'subject': 'Tidak bisa login',
                'description': 'Muncul galat <b>500</b>', 'website': ''}
        res = self.url_open('/helpdesk/%s/submit' % team.id, data=data)
        self.assertEqual(res.status_code, 200)
        ticket = self.env[T].search([('partner_email', '=', 'tamu@example.com')])
        self.assertEqual(len(ticket), 1)
        self.assertNotIn('<b>500</b>', ticket.description, 'HTML dari pengguna harus di-escape')
        # honeypot
        spam = dict(data, email='spam@example.com', website='http://x')
        self.url_open('/helpdesk/%s/submit' % team.id, data=spam)
        self.assertFalse(self.env[T].search([('partner_email', '=', 'spam@example.com')]))
        # rating
        ticket.stage_id = self.env.ref('clickerp_helpdesk.stage_solved')
        # GET (orang, robot pratinjau, HEAD) hanya menampilkan formulir; nilai tidak berubah
        link = '/helpdesk/rate/%s/5' % ticket.rating_token
        for agent in ('Mozilla/5.0', 'WhatsApp/2.23', 'facebookexternalhit/1.1'):
            res = self.url_open(link, headers={'User-Agent': agent})
            self.assertEqual(res.status_code, 200)
            self.assertIn('Kirim Penilaian', res.text)
            self.assertNotIn('<script', res.text, 'formulir tidak boleh terkirim sendiri')
        self.url_open(link, method='HEAD')
        ticket.invalidate_recordset()
        self.assertFalse(ticket.rating_score)
        self.assertFalse(ticket.rating_date)
        save = '/helpdesk/rate/%s' % ticket.rating_token
        self.opener.headers['User-Agent'] = 'Mozilla/5.0'
        # POST tanpa csrf, dari robot, atau dengan nilai asal ditolak
        self.assertEqual(self.url_open(save, data={'score': '5'}).status_code, 400)
        self.assertEqual(self.url_open(save, data={'csrf_token': self._csrf(), 'score': '5'}, headers={'User-Agent': 'WhatsApp/2.23'}).status_code, 404)
        self.assertEqual(self.url_open(save, data={'csrf_token': self._csrf(), 'score': '4'}).status_code, 404)
        ticket.invalidate_recordset()
        self.assertFalse(ticket.rating_score)
        self.assertEqual(self.url_open(save, data={'csrf_token': self._csrf(), 'score': '5', 'comment': 'Cepat'}).status_code, 200)
        ticket.invalidate_recordset()
        self.assertEqual((ticket.rating_score, ticket.rating_comment), ('5', 'Cepat'))
        self.assertEqual(self.url_open('/helpdesk/rate/tokensalah/5').status_code, 404)

    def test_portal(self):
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pelanggan Portal', 'login': 'pelanggan_hd', 'password': 'pelanggan_hd_pw', 'email': 'ph@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        self.team.allow_customer_close = True
        mine = self._ticket(name='Tiket Milik Saya', partner_id=portal.partner_id.id)
        other = self._ticket(name='Tiket Orang Lain')
        mine.message_post(body='Catatan antaragen', message_type='comment', subtype_xmlid='mail.mt_note')
        mine.message_post(body='Jawaban untuk pelanggan', message_type='comment', subtype_xmlid='mail.mt_comment')
        with self.assertRaises(AccessError):
            mine.with_user(portal).read(['rating_token'])
        self.assertEqual(mine.with_user(portal).name, 'Tiket Milik Saya')
        self.env.flush_all()
        self.authenticate('pelanggan_hd', 'pelanggan_hd_pw')
        page = self.url_open('/my/tickets')
        self.assertIn('Tiket Milik Saya', page.text)
        self.assertNotIn('Tiket Orang Lain', page.text)
        self.assertEqual(self.url_open('/my/tickets/%s' % other.id).status_code, 404)
        page = self.url_open('/my/tickets/%s' % mine.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Jawaban untuk pelanggan', page.text)
        self.assertNotIn('Catatan antaragen', page.text)
        self.url_open('/my/tickets/%s/reply' % mine.id, data={'csrf_token': self._csrf(), 'message': 'Mohon bantuannya'})
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', T), ('res_id', '=', mine.id), ('body', 'ilike', 'Mohon bantuannya')]))
        self.url_open('/my/tickets/%s/close' % mine.id, data={'csrf_token': self._csrf()})
        mine.invalidate_recordset()
        self.assertTrue(mine.closed)


@tagged('post_install', '-at_install', 'clickerp_helpdesk', 'zf_gate')
class TestClassifyKeepsAgentChoice(TransactionCase):
    """Klasifikasi AI tidak menimpa prioritas/tipe pilihan agen (ZF-028)."""

    def _classify(self, ticket, spec):
        with patch.object(type(self.env['clickerp.ai.service']), 'ask_json', return_value=spec):
            ticket.action_ai_classify()

    def test_keeps_chosen_values_and_fills_empty(self):
        types = self.env['clickerp.helpdesk.type']
        mine, other = types.create({'name': 'Tipe Agen Uji'}), types.create({'name': 'Tipe AI Uji'})
        chosen = self.env['clickerp.helpdesk.ticket'].create({'name': 'Sudah dipilih', 'ticket_type_id': mine.id, 'priority': '3'})
        self._classify(chosen, {'type': 'Tipe AI Uji', 'priority': '1'})
        self.assertEqual((chosen.ticket_type_id, chosen.priority), (mine, '3'))
        self.assertIn('Tipe AI Uji', ' '.join(chosen.message_ids.mapped('body')))
        empty = self.env['clickerp.helpdesk.ticket'].create({'name': 'Belum dipilih'})
        self._classify(empty, {'type': 'Tipe AI Uji', 'priority': '2'})
        self.assertEqual((empty.ticket_type_id, empty.priority), (other, '2'))

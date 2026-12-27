from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

NPWP1 = '01.234.567.8-901.000'


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe')
class TestDedupeEngine(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.P = cls.env['res.partner']
        cls.svc = cls.env['partner.dedupe.service']
        cls.cfg = cls.env['ir.config_parameter'].sudo()
        cls.cfg.set_str('clickerp_dedupe.override_mode', 'warn')
        cls.cfg.set_str('clickerp_dedupe.scan_cursor', '0')

    def company(self, name, **kw):
        return self.P.create({'name': name, 'is_company': True, **kw})

    def ids(self, cands):
        return {c['partner_id'] for c in cands}

    # ------------------------------------------------------------ lapis 1 di ORM
    def test_shadow_fields(self):
        p = self.company('PT. Java Multi, Tbk', phone='0812-3456-7890', email='info@javamulti.co.id', vat=NPWP1,
                         street='Jalan Sudirman Nomor 5', zip='12190')
        self.assertEqual(p.name_normalized, 'java multi')
        self.assertEqual(p.entity_type, 'pt')
        self.assertEqual(p.phone_e164, '+6281234567890')
        self.assertEqual(p.mobile_e164, '+6281234567890')
        self.assertEqual(p.email_domain, 'javamulti.co.id')
        self.assertFalse(p.email_is_public_domain)
        self.assertEqual(p.npwp_normalized, '012345678901000')
        self.assertIn('jl sudirman no 5', p.address_fingerprint)
        self.assertEqual(p.name, 'PT. Java Multi, Tbk')  # field tampilan tak berubah
        g = self.P.create({'name': 'Budi', 'email': 'budi@gmail.com'})
        self.assertTrue(g.email_is_public_domain)

    def test_backfill_idempotent(self):
        p = self.company('PT Backfill Uji', phone='0812-3456-7899')
        cols = ['name_normalized', 'phone_e164', 'npwp_normalized', 'address_fingerprint', 'email_domain', 'entity_type']

        def snap():
            self.env.flush_all()
            self.env.cr.execute('SELECT id, %s FROM res_partner ORDER BY id' % ', '.join(cols))
            return self.env.cr.fetchall()
        self.env.cr.execute("UPDATE res_partner SET name_normalized = 'rusak' WHERE id = %s", [p.id])
        self.env.invalidate_all()
        self.P._dedupe_backfill()
        first = snap()
        self.P._dedupe_backfill()
        self.assertEqual(first, snap())
        self.assertEqual(self.P.browse(p.id).name_normalized, 'backfill uji')

    # ------------------------------------------------------------ lapis 2
    def test_radar_finds_typos(self):
        jm = self.company('PT Java Multi')
        bs = self.P.create({'name': 'Budi Santoso'})
        res = self.svc.find_candidates({'name': 'jva multi', 'is_company': True})
        self.assertIn(jm.id, self.ids(res))
        res = self.svc.find_candidates({'name': 'Budi Santso', 'is_company': False})
        hit = next(c for c in res if c['partner_id'] == bs.id)
        self.assertEqual(hit['match_level'], 'low')  # nama saja = peringatan ringan
        self.assertEqual(hit['matched_reasons'], ['name'])
        self.assertEqual(set(hit), {'partner_id', 'name', 'is_company', 'parent_name', 'score', 'match_level', 'matched_reasons',
                                    'suggestion', 'reason_labels', 'source', 'confidence'})
        # nama + telepon naik level
        bs.phone = '0812-1111-2222'
        res = self.svc.find_candidates({'name': 'Budi Santso', 'phone': '+62 812 1111 2222'})
        self.assertIn(next(c for c in res if c['partner_id'] == bs.id)['match_level'], ('warn', 'high'))

    def test_soft_rules(self):
        a = self.company('Alfa Sentosa', phone='021-5551111', email='a@alfasentosa.co.id', street='Jl Melati No 7', zip='11111')
        pub = self.svc.find_candidates({'name': 'Zzz Lain', 'is_company': True, 'email': 'x@gmail.com'})
        self.assertNotIn(a.id, self.ids(pub))
        by_domain = self.svc.find_candidates({'name': 'Zzz Lain', 'is_company': True, 'email': 'x@alfasentosa.co.id'})
        self.assertEqual(next(c for c in by_domain if c['partner_id'] == a.id)['matched_reasons'], ['domain'])
        by_addr = self.svc.find_candidates({'name': 'Zzz Lain', 'is_company': True, 'street': 'Jalan Melati Nomor 7', 'zip': '11111'})
        self.assertIn('address', next(c for c in by_addr if c['partner_id'] == a.id)['matched_reasons'])
        by_phone = self.svc.find_candidates({'name': 'Zzz Lain', 'is_company': True, 'phone': '+62 21 5551111'})
        self.assertIn('phone', next(c for c in by_phone if c['partner_id'] == a.id)['matched_reasons'])

    def test_hierarchy_suggestion(self):
        a = self.company('PT Maju Mundur')
        for nm, kind in (('PT Maju Mundur - Gudang', 'branch'), ('PT Maju Mundur Cabang Medan', 'branch'), ('Budi (PT Maju Mundur)', 'contact')):
            res = self.svc.find_candidates({'name': nm, 'is_company': kind == 'branch'})
            hit = next(c for c in res if c['partner_id'] == a.id)
            self.assertEqual(hit['suggestion'], kind, nm)

    def test_hard_block_npwp_nik_place(self):
        a = self.company('PT Pajak Satu', vat=NPWP1)
        with self.assertRaises(ValidationError):
            self.company('PT Pajak Dua', vat='012345678901000')
        # cabang di bawah induk sama dengan NITKU berbeda boleh
        hq = self.company('PT Induk', vat='02.345.678.9-012.000', nitku_code='0234567890120000000001')
        b1 = self.company('Cabang 1', vat='02.345.678.9-012.000', parent_id=hq.id, nitku_code='0234567890120000000002')
        b2 = self.company('Cabang 2', vat='02.345.678.9-012.000', parent_id=hq.id, nitku_code='0234567890120000000003')
        self.assertTrue(b1 and b2)
        with self.assertRaises(ValidationError):
            self.company('Cabang 3 sama', vat='02.345.678.9-012.000', parent_id=hq.id, nitku_code='0234567890120000000002')
        # arsip membebaskan NPWP
        a.active = False
        self.assertTrue(self.company('PT Pajak Tiga', vat=NPWP1))
        # NIK
        self.P.create({'name': 'Orang A', 'clickerp_nik': '3201234567890001'})
        with self.assertRaises(ValidationError):
            self.P.create({'name': 'Orang B', 'clickerp_nik': '3201 2345 6789 0001'})
        # ID tempat: unik antar top-level, kecuali jalur eksplisit
        self.company('Toko Lokasi', external_place_id='ChIJxyz', external_place_provider='google_places')
        with self.assertRaises(ValidationError):
            self.company('Toko Lokasi Lain', external_place_id='ChIJxyz')
        self.assertTrue(self.company('Gedung Bersama', external_place_id='ChIJxyz', duplicate_override_reason='shared_building'))

    def test_no_hard_unique_on_phone_email_name(self):
        for _i in range(2):
            self.company('PT Kembar Nama', phone='0812-9999-0000', email='sama@kembar.co.id')
        self.assertEqual(self.P.search_count([('name', '=', 'PT Kembar Nama')]), 2)

    def test_evaluate_incoming(self):
        self.company('PT Staging Satu', vat='03.456.789.0-123.000', phone='0812-5555-6666')
        r = self.svc.evaluate_incoming_partner({'name': 'Apa saja', 'is_company': True, 'vat': '03.456.789.0-123.000'})
        self.assertEqual(r['decision'], 'exact_match')
        r = self.svc.evaluate_incoming_partner({'name': 'Apa saja', 'is_company': True, 'phone': '+62 812 5555 6666'})
        self.assertEqual(r['decision'], 'review_required')
        r = self.svc.evaluate_incoming_partner({'name': 'Perusahaan Benar Benar Baru Xyz', 'is_company': True})
        self.assertEqual(r['decision'], 'safe_to_create')

    def test_override_modes(self):
        self.company('PT Override Uji')
        ctx = {'partner_dedupe_enforce': True}
        self.cfg.set_str('clickerp_dedupe.override_mode', 'warn')
        self.assertTrue(self.P.with_context(**ctx).create({'name': 'PT Override Uji', 'is_company': True}))
        self.cfg.set_str('clickerp_dedupe.override_mode', 'require_reason')
        with self.assertRaises(ValidationError):
            self.P.with_context(**ctx).create({'name': 'PT Override Uji', 'is_company': True})
        p = self.P.with_context(**ctx).create({'name': 'PT Override Uji', 'is_company': True, 'duplicate_override_reason': 'new_branch'})
        self.assertIn('alasan', ' '.join(p.message_ids.mapped('body')).lower())
        self.cfg.set_str('clickerp_dedupe.override_mode', 'warn')
        # tanpa penegakan (kode internal) tidak pernah diblokir
        self.assertTrue(self.P.create({'name': 'PT Override Uji', 'is_company': True}))

    # ------------------------------------------------------------ lapis 3–4
    def _so(self, partner):
        prod = self.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'list_price': 100})
        so = self.env['sale.order'].create({'partner_id': partner.id, 'order_line': [(0, 0, {'product_id': prod.id, 'product_uom_qty': 1})]})
        so.action_confirm()
        return so

    def test_safe_merge(self):
        survivor = self.company('PT Menang', phone='021-7770001', email='a@menang.co.id')
        loser = self.company('PT Menang Abadi', phone='021-7770002', email='b@menang.co.id', street='Jl Kalah No 1', zip='10110',
                             external_place_id='ChIJloser')
        child = self.P.create({'name': 'Siti Kontak', 'parent_id': loser.id})
        so = self._so(loser)
        lead = self.env['crm.lead'].create({'name': 'Peluang uji', 'partner_id': loser.id})
        loser.message_post(body='catatan lama')
        self.assertEqual(so.state, 'sale')
        loser_name = loser.display_name
        with self.assertRaises(UserError):  # penjaga hapus untuk partner bertransaksi
            loser.unlink()
        self.env.cr.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'clickerp_address_snapshot'")
        wiz = self.env['partner.safe.merge.wizard'].create({'partner_a_id': survivor.id, 'partner_b_id': loser.id,
                                                            'survivor_id': survivor.id})
        counts = {c.label: (c.count_a, c.count_b) for c in wiz.count_ids}
        self.assertEqual(counts['Pesanan Penjualan'], (0, 1))
        self.assertEqual(counts['Lead/Peluang'], (0, 1))
        self.assertEqual(counts['Kontak anak'], (0, 1))
        wiz.line_ids.filtered(lambda line: line.field_name == 'street').write({'winner': 'b'})
        with self.assertRaises(UserError):
            wiz.action_merge()  # belum mengonfirmasi pratinjau
        wiz.confirm = True
        wiz.action_merge()
        self.env.invalidate_all()
        self.assertEqual((so.partner_id, lead.partner_id, child.parent_id), (survivor, survivor, survivor))
        self.assertFalse(loser.active)
        self.assertEqual(loser.merged_into_id, survivor)
        self.assertTrue(loser.exists())  # tidak dihapus
        self.assertEqual(survivor.street, 'Jl Kalah No 1')
        aliases = {(a.kind, a.value) for a in survivor.partner_alias_ids}
        self.assertIn(('name', 'PT Menang Abadi'), aliases)
        self.assertIn(('phone', '021-7770002'), aliases)
        self.assertIn(('email', 'b@menang.co.id'), aliases)
        self.assertIn(('place', 'ChIJloser'), aliases)
        log = self.env['partner.merge.log'].search([('loser_ref', '=', loser.id)])
        self.assertEqual(len(log), 1)
        line = log.line_ids.filtered(lambda line: line.res_model == 'sale.order')
        self.assertEqual((line.res_id, line.snap_partner_name), (so.id, loser_name))  # snapshot dokumen final tetap utuh
        self.assertIn('Penggabungan aman', ' '.join(survivor.message_ids.mapped('body')))
        # Radar tetap menemukan alias lama → survivor
        res = self.svc.find_candidates({'name': 'PT Menang Abadi', 'is_company': True})
        self.assertIn(survivor.id, self.ids(res))
        self.assertNotIn(loser.id, self.ids(res))  # loser terarsip tidak jadi kandidat

    def test_merge_from_the_candidate_list(self):
        """Tombol di daftar duplikat: baris pasangannya sendiri ikut dilepas saat digabung, tetapi alasannya harus tetap tercatat."""
        a, b = self.company('PT Daftar Satu', phone='021-6670001'), self.company('PT Daftar Dua', phone='021-6670002')
        Candidate = self.env['partner.duplicate.candidate']
        pair = Candidate.create({'partner_a_id': a.id, 'partner_b_id': b.id, 'score': 0.72, 'matched_reasons': 'name'})
        wiz = self.env['partner.safe.merge.wizard'].browse(pair.action_compare_merge()['res_id'])
        wiz.confirm = True
        wiz.action_merge()
        loser = (a | b) - wiz.survivor_id
        self.assertFalse(loser.active)
        merged = Candidate.search([('partner_a_id', '=', a.id), ('partner_b_id', '=', b.id)])
        self.assertEqual((merged.status, merged.score, merged.matched_reasons), ('merged', 0.72, 'name'))

    def test_safe_merge_rollback_is_clean(self):
        survivor = self.company('PT Rollback A', phone='021-6660001')
        loser = self.company('PT Rollback B', phone='021-6660002')
        so = self._so(loser)
        wiz = self.env['partner.safe.merge.wizard'].create({'partner_a_id': survivor.id, 'partner_b_id': loser.id, 'survivor_id': survivor.id,
                                                            'confirm': True})
        boom = 'odoo.addons.base.wizard.base_partner_merge.BasePartnerMergeAutomaticWizard._update_reference_fields'
        with patch(boom, side_effect=RuntimeError('gagal buatan')), self.assertRaises(UserError):
            wiz.action_merge()
        self.env.invalidate_all()
        self.assertTrue(loser.active)
        self.assertFalse(loser.merged_into_id)
        self.assertEqual(so.partner_id, loser)
        self.assertFalse(survivor.partner_alias_ids)
        self.assertFalse(self.env['partner.merge.log'].search([('loser_ref', '=', loser.id)]))

    def test_cron_and_ignored_pairs(self):
        a = self.company('PT Pindai Satu', phone='021-4440001')
        b = self.company('PT Pindai Dua Beda', phone='021-4440001')
        Cand = self.env['partner.duplicate.candidate']
        self.cfg.set_str('clickerp_dedupe.scan_cursor', '0')
        Cand._cron_scan(batch_size=500, max_batches=100)
        lo, hi = sorted((a.id, b.id))
        pair = Cand.search([('partner_a_id', '=', lo), ('partner_b_id', '=', hi)])
        self.assertEqual(len(pair), 1)
        self.assertIn('phone', pair.matched_reasons)
        pair.action_mark_not_duplicate()
        self.cfg.set_str('clickerp_dedupe.scan_cursor', '0')
        Cand._cron_scan(batch_size=500, max_batches=100)
        pair = Cand.search([('partner_a_id', '=', lo), ('partner_b_id', '=', hi)])
        self.assertEqual((len(pair), pair.status), (1, 'ignored_not_duplicate'))
        with self.assertRaises(Exception):  # kanonik: A < B ditegakkan di DB
            with self.env.cr.savepoint():
                Cand.create({'partner_a_id': a.id, 'partner_b_id': a.id})

    def test_colleagues_are_not_duplicates(self):
        where = {'street': 'Jl. Contoh Raya No. 88', 'city': 'Surabaya', 'zip': '60111'}
        office = self.company('PT Kvartal Rekan', phone='031-7770001', email='info@kvartalrekan.example', **where)
        names = ('Andini Prameswari', 'Bagus Wicaksono', 'Citra Lestari', 'Dimas Nugroho', 'Eka Puspita')
        staff = self.P.create([{'name': n, 'parent_id': office.id, 'phone': '031-7770001', 'email': 'info@kvartalrekan.example', **where} for n in names])
        family = staff | office
        Candidate = self.env['partner.duplicate.candidate']
        pairs = [('partner_a_id', 'in', family.ids), ('partner_b_id', 'in', family.ids)]

        def scan(people):   # kontaknya sendiri saja; database besar memindai semuanya di latar belakang
            for person in people:
                Candidate._scan_partner(person, self.svc)
            Candidate.search([('status', '=', 'pending'), ('partner_a_id', 'in', people.ids)])._recheck()

        old = Candidate.create({'partner_a_id': staff[0].id, 'partner_b_id': staff[1].id, 'score': 0.97, 'matched_reasons': 'address,city,parent'})
        scan(family)
        self.assertEqual(old.status, 'resolved', 'Pasangan lama yang hanya sama alamat keluar dari antrean')
        self.assertFalse(Candidate.search([*pairs, ('status', '=', 'pending')]))
        twice = self.P.create({'name': 'Bagus Wicaksana', 'parent_id': office.id, 'phone': '0812-7001-2002', **where})
        staff[1].phone = '0812 7001 2002'
        scan(family | twice)
        found = Candidate.search([('status', '=', 'pending'), '|', ('partner_a_id', '=', twice.id), ('partner_b_id', '=', twice.id)])
        self.assertEqual(found.partner_a_id | found.partner_b_id, twice | staff[1])
        self.assertIn('phone', found.matched_reasons)
        stranger = self.P.create({'name': 'Fajar Hidayat', **where})
        self.assertTrue(self.ids(self.svc.find_candidates(stranger._dedupe_payload(), exclude_id=stranger.id)) & set(family.ids), 'Orang dari luar tetap dibandingkan alamatnya')

    # ------------------------------------------------------------ RBAC
    def _user(self, login, groups):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'email': login + '@uji.local',
            'group_ids': [(6, 0, [self.env.ref(g).id for g in groups])]})

    def test_rbac(self):
        emp = self._user('staf_biasa', ['base.group_user', 'base.group_partner_manager'])
        mgr = self._user('mgr_dedupe', ['base.group_user', 'clickerp_partner_dedupe.group_partner_dedupe_manager'])
        a, b = self.company('PT Rbac A'), self.company('PT Rbac B')
        orang = self.P.create({'name': 'Karyawan Rahasia', 'clickerp_nik': '3201234567890002'})
        with self.assertRaises(AccessError):
            self.env['partner.safe.merge.wizard'].with_user(emp).create({'partner_a_id': a.id, 'partner_b_id': b.id, 'survivor_id': a.id})
        with self.assertRaises(AccessError):
            self.env['ir.config_parameter'].with_user(emp).search([('key', 'like', 'google_places')])
        with self.assertRaises(AccessError):
            orang.with_user(emp).clickerp_nik
        with self.assertRaises(AccessError):
            orang.with_user(emp).nik_normalized
        with self.assertRaises(AccessError):
            self.P.with_user(emp).create({'name': 'X', 'clickerp_nik': '3201234567890003'})
        self.assertEqual(orang.with_user(mgr).nik_normalized, '3201234567890002')
        wiz = self.env['partner.safe.merge.wizard'].with_user(mgr).create({'partner_a_id': a.id, 'partner_b_id': b.id, 'survivor_id': a.id,
                                                                           'confirm': True})
        wiz.action_merge()
        self.assertFalse(b.active)
        # non-manager tidak boleh meninjau kandidat
        cand = self.env['partner.duplicate.candidate'].sudo().create({'partner_a_id': a.id, 'partner_b_id': orang.id, 'score': 0.9})
        with self.assertRaises(AccessError):
            cand.with_user(emp).action_mark_not_duplicate()

    def test_scan_now_shows_what_is_the_same(self):
        a = self.company('PT Kvartal Satu', phone='0812-7700-1122')
        b = self.company('CV Zirkon Dua', phone='0812 7700 1122', email='halo@zirkondua.example')
        Candidate = self.env['partner.duplicate.candidate']
        self.assertEqual(Candidate.action_scan_now()['tag'], 'display_notification')
        pair = Candidate.search([('partner_a_id', '=', a.id), ('partner_b_id', '=', b.id)])
        self.assertEqual((pair.status, pair.merge_blocker), ('pending', False))
        self.assertIn('Telepon: 0812', pair.match_label)
        b.phone = '0812 7700 9988'       # data diperbaiki: keluar dari antrean tanpa menunggu pemindaian
        self.assertEqual(pair.status, 'resolved')
        b.phone = '0812 7700 1122'
        Candidate.action_scan_now()
        self.assertEqual(pair.status, 'pending')

    def test_two_user_accounts_are_explained_not_merged(self):
        users = [new_test_user(self.env, login, 'base.group_user') for login in ('kvartal_a', 'kvartal_b')]
        a, b = (u.partner_id for u in users)
        self.cfg.set_str('clickerp_dedupe.override_mode', 'warn')
        (a | b).write({'phone': '0812-7700-3344'})
        Candidate = self.env['partner.duplicate.candidate']
        pair = Candidate.create({'partner_a_id': a.id, 'partner_b_id': b.id, 'score': 0.65, 'matched_reasons': 'phone'})
        self.assertIn('kvartal_a', pair.merge_blocker)
        with self.assertRaisesRegex(UserError, 'keduanya harus tetap ada'):
            pair.action_compare_merge()
        with self.assertRaisesRegex(UserError, 'keduanya harus tetap ada'):
            (a | b).action_dedupe_merge()

    def test_merge_from_contact_list(self):
        user = new_test_user(self.env, 'kvartal_c', 'base.group_user')
        twin = self.P.create({'name': 'Kontak Kembar Kvartal'})
        self.env['crm.lead'].create({'name': 'x', 'partner_id': twin.id})
        action = (twin | user.partner_id).action_dedupe_merge()
        wizard = self.env['partner.safe.merge.wizard'].browse(action['res_id'])
        self.assertEqual(wizard.survivor_id, user.partner_id, 'kontak milik akun pengguna yang dipertahankan')
        with self.assertRaises(UserError):
            twin.action_dedupe_merge()
        self.assertFalse(self.env.ref('base.action_partner_merge').binding_model_id, 'penggabungan bawaan yang menghapus kontak tidak ditawarkan')

    def test_lead_payload_uses_same_service(self):
        c = self.company('PT Lead Sama', phone='021-3330001')
        lead = self.env['crm.lead'].create({'name': 'x', 'partner_name': 'PT Lead Sama', 'phone': '021-3330001'})
        res = self.svc.find_candidates(lead._dedupe_payload())
        self.assertIn(c.id, self.ids(res))

    def test_lead_linked_customer_is_not_accused(self):
        """Pelanggan yang sudah dipilih di peluang (dan induknya) bukan duplikat; kontak kembar lain tetap dilaporkan."""
        chosen = self.company('PT Lead Tertaut', phone='021-3330002')
        pic = self.env['res.partner'].create({'name': 'Wulan Tertaut', 'parent_id': chosen.id})
        twin = self.company('PT Lead Tertauts', phone='021-3330002')
        lead = self.env['crm.lead'].create({'name': 'x', 'partner_name': 'PT Lead Tertaut', 'phone': '021-3330002'})
        self.assertLessEqual({chosen.id, twin.id}, set(self.ids(self.svc.find_candidates(lead._dedupe_payload()))))
        for partner in (chosen, pic):
            lead.write({'partner_id': partner.id, 'partner_name': 'PT Lead Tertaut', 'phone': '021-3330002'})
            found = self.ids(self.svc.find_candidates(lead._dedupe_payload()))
            self.assertNotIn(chosen.id, found)
            self.assertIn(twin.id, found)
        for junk in ('abc', 0, None, 999999999):            # nilai dari peramban tidak boleh menggagalkan radar
            self.svc.find_candidates({'name': 'PT Lead Tertaut', 'is_company': True, 'linked_partner_id': junk})

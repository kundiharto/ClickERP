from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestAttendanceKind(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.home, cls.old = cls.env.ref('base.id'), cls.env.ref('base.us')
        Kind = cls.env['hr.work.entry.type']
        kind = lambda country: Kind.search([('code', '=', '002.00'), ('count_as', '=', 'working_time'), ('country_id', '=', country.id)], limit=1) or Kind.create({      # noqa: E731
            'name': f'Hadir {country.code}', 'code': '002.00', 'count_as': 'working_time', 'country_id': country.id})
        cls.home_kind, cls.old_kind = kind(cls.home), kind(cls.old)
        cls.company = cls.env['res.company'].create({'name': 'Perusahaan Pindah Negara', 'country_id': cls.old.id})
        cls.company.attendance_work_entry_type_id = cls.old_kind

    def test_kind_follows_the_new_country(self):
        self.company.country_id = self.home
        self.assertEqual(self.company.attendance_work_entry_type_id, self.home_kind)

    def test_chosen_kind_without_a_country_is_kept(self):
        chosen = self.env['hr.work.entry.type'].create({'name': 'Hadir Pilihan Sendiri', 'code': 'HPS', 'count_as': 'working_time', 'country_id': False})
        self.company.attendance_work_entry_type_id = chosen
        self.company.country_id = self.home
        self.assertEqual(self.company.attendance_work_entry_type_id, chosen)

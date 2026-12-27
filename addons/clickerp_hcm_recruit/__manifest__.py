{
    'name': 'ClickERP — Perekrutan Terarah',
    'summary': 'Tahap lamaran yang terjaga, lembar wawancara yang sama untuk semua pelamar, dan pelamar yang diterima langsung menjadi karyawan',
    'description': 'Menambah lembar wawancara berisi kriteria yang sama, penawaran, dan penerimaan satu klik pada perekrutan yang sudah ada. Karyawannya dibuat di data karyawan yang sama, '
                   'langkah masuk kerjanya langsung terbuka, dan gajinya belum aktif. Tidak ada pelamar yang ditolak otomatis.',
    'version': '20.0.0.2.0',
    'category': 'Human Resources',
    'author': 'ClickERP',
    'license': 'LGPL-3',
    'depends': ['clickerp_hcm_growth', 'clickerp_ai', 'hr_recruitment', 'hr_recruitment_skills'],
    'data': [
        'security/ir.access.csv',
        'data/stage.xml',
        'views/scorecard_views.xml',
        'views/applicant_views.xml',
        'views/job_views.xml',
        'views/draft_views.xml',
        'views/policy_views.xml',
        'views/menus.xml',
        'data/guide.xml',
    ],
    'installable': True,
}

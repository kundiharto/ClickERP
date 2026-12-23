# Hanya untuk tangkapan layar bab Pengeluaran: arahkan AI ke penyedia tiruan yang dijalankan layar/struk.mjs di komputer ini. Tidak ada data keluar.
P = env['ir.config_parameter'].sudo()  # noqa: F821
P.set_str('clickerp_ai.provider', 'anthropic')
P.set_str('clickerp_ai.base_url.anthropic', 'http://host.docker.internal:8099')
P.set_str('clickerp_ai.api_key.anthropic', 'tiruan')
env.cr.commit()  # noqa: F821

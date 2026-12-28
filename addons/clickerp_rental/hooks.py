def post_init_hook(env):
    """Setiap perusahaan yang sudah ada mendapat aturan sewanya, supaya tidak perlu dibuat lebih dulu."""
    env['clickerp.rental.rule']._ensure(env['res.company'].search([]))

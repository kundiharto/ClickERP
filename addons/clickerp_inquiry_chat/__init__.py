from . import models


def post_init(env):
    """Kanal bawaannya bernama "WhatsApp (dicatat manual)". Nama yang sudah diubah orang tidak disentuh."""
    channel = env.ref('clickerp_pi_inquiry.channel_whatsapp', raise_if_not_found=False)
    for lang, _name in env['res.lang'].get_installed() if channel else []:
        record = channel.with_context(lang=lang)
        if record.name == 'WhatsApp (dicatat manual)':
            record.name = 'WhatsApp'

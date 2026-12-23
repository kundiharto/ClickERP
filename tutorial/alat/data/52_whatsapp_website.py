"""Bab WhatsApp dan Website: satu nomor contoh untuk Dimas (mode Uji Coba, tidak tersambung ke mana pun) dan izin mengubah website untuk Ratna. Aman diulang."""
Inbox, Pasangan, Izin = env['clickerp.wa.inbox'], env['clickerp.wa.user.mapping'], env['clickerp.wa.inbox.permission']
dimas, ratna = (env['res.users'].search([('login', '=like', f'{n}%')], limit=1) for n in ('dimas', 'ratna'))
nomor = Inbox.search([('omni_inbox_id', '=', 'contoh-dimas')]) or Inbox.create({
    'name': 'WA Sales Dimas', 'omni_inbox_id': 'contoh-dimas', 'inbox_type': 'sales_user', 'owner_user_id': dimas.id,
    'phone_e164': '+6281200000101', 'is_active': True})
Pasangan.search([('user_id', '=', dimas.id)]) or Pasangan.create({
    'user_id': dimas.id, 'omni_user_id': 'contoh-dimas', 'omni_name': 'Dimas Prakoso', 'omni_email': 'dimas@sejukkarya.example.com',
    'sync_status': 'verified', 'is_active': True})
Izin.search([('user_id', '=', dimas.id), ('inbox_id', '=', nomor.id)]) or Izin.create({'user_id': dimas.id, 'inbox_id': nomor.id, 'is_default_for_user': True})
kopi = env['res.partner'].search([('name', '=', 'CV Kopi Sudut Kota')], limit=1)
grup = env.ref('website.group_website_designer', raise_if_not_found=False)
if grup and grup not in ratna.group_ids:
    ratna.group_ids = [(4, grup.id)]
env.cr.commit()
print('nomor', nomor.display_name, '| mode', env.ref('clickerp_wa_hub.binding_sale').dispatch_mode, '| izin website', grup.full_name, '| telepon', kopi.phone)

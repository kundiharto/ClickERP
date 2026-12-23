def uninstall_hook(env):
    view = env.ref('website.login_layout', raise_if_not_found=False)
    if view:
        view.active = True

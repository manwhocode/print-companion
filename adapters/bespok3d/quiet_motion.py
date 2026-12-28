def handle(editor, action, payload):
    if action != 'state':
        raise ValueError('Bespok3d requires klipper-dynamic-config for motion presets')
    current = active(editor.api)
    return dict(enabled=current==PROFILE,current=current,active=current,target=PROFILE,pending=False,
                canWrite=False,supported=False,idle=False,hash='',reason='klipper-dynamic-config')

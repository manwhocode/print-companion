class FeederSettings:
    def __init__(self, api, folder):
        self.api = api

    def active(self):
        cfg = self.api('/printer/objects/query?configfile')['status']['configfile']['config']
        text = ''
        for section in SECTIONS:
            settings = cfg[section]
            text += '[' + section + ']\n' + ''.join(
                key + ': ' + str(settings[key]) + '\n'
                for key in KEYS[section] if key != PRELOAD or key in settings)
        return inspect(text.encode())


    def state(self):
        values = self.active()
        live = {'active'+k[0].upper()+k[1:]: values[k] for k in ('swap12','swap34',*PRELOAD_FIELDS)}
        return dict(values, **live, canWrite=False, pendingRestart=False, factoryPreload=PRELOAD_FACTORY,
                    minPreload=PRELOAD_MIN, maxPreload=PRELOAD_MAX, reason='klipper-dynamic-config')

    def blocked(self, payload):
        raise ValueError('Bespok3d requires klipper-dynamic-config for feeder changes')

    prepare = apply = restart_check = blocked

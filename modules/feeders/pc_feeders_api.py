def dispatch(self, ident, operation, payload):
    quiet_action = None
    if operation in ('quiet_state','quiet_apply','quiet_restart_check'):
        quiet_action=operation[6:]
        operation='feeder_'+quiet_action
    if operation in ('feeder_state', 'feeder_prepare', 'feeder_apply', 'feeder_restart_check'):
        if self.feeder_settings is None:
            from u1_feeder_settings import FeederSettings
            self.feeder_settings = FeederSettings(self.api, self.folder / 'feeder-settings')
        if quiet_action:
            from quiet_motion import handle as quiet_handle
            return quiet_handle(self.feeder_settings,quiet_action,payload)
        if operation == 'feeder_state':
            return self.feeder_settings.state()
        if operation == 'feeder_prepare':
            return self.feeder_settings.prepare(payload)
        if operation == 'feeder_apply':
            return self.feeder_settings.apply(payload)
        return self.feeder_settings.restart_check(payload)
    raise ValueError('Unknown operation')

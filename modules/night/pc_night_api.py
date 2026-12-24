def dispatch(self, ident, operation, payload):
    if operation == 'night_state': return self.night.state()
    if operation == 'night_configure': return self.night.configure(payload)
    raise ValueError('Unknown operation')

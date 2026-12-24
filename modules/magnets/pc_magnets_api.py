def dispatch(self, ident, operation, payload):
    if operation == 'magnet_state': return self.magnets.state()
    if operation == 'magnet_prepare': return self.magnets.prepare(self,payload)
    if operation == 'magnet_arm': return self.magnets.arm(payload)
    if operation == 'magnet_action': return self.magnets.action(self,ident,payload)
    raise ValueError('Unknown operation')

def dispatch(self, ident, operation, payload):
    if operation == 'recovery_state': return self.recovery.state()
    if operation == 'recovery_prepare': return self.recovery.prepare(self)
    if operation == 'recovery_resume': return self.recovery.resume(self,payload)
    raise ValueError('Unknown operation')

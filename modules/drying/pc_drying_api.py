def dispatch(self, ident, operation, payload):
    if operation == 'dryer_action': return self.dryer.action(self,payload)
    if operation == 'dryer_notifications': return self.dryer.configure_notifications(payload)
    if operation == 'dryer_state': return self.dryer.state()
    if operation == 'dryer_profiles': return self.dryer.profiles()
    if operation == 'dryer_profile_save': return self.dryer.change(payload)
    raise ValueError('Unknown operation')

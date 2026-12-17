def dispatch(self, ident, operation, payload):
    if operation == 'camera_session':
        from media import sessions
        return sessions.issue()
    raise ValueError('Unknown operation')

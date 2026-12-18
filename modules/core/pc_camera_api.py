def dispatch(self, ident, operation, payload):
    if operation == 'camera_session':
        if hasattr(self, 'features') and not (self.features.enabled('camera') or self.features.enabled('assistant')):
            raise ValueError('Module unavailable')
        from media import sessions
        return sessions.issue()
    raise ValueError('Unknown operation')

def dispatch(self, ident, operation, payload):
    if operation in ('flow_state','flow_save','flow_boost'):
        from flow_boost import handle
        return handle(self, operation, payload)
    raise ValueError('Unknown operation')

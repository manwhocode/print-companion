def dispatch(self, ident, operation, payload):
    if operation == 'diagnostics_state':
        from pc_diagnostics import snapshot
        return snapshot(self)
    if operation == 'companion_info':
        from u1_companion_info import info
        return info(force=payload.get('refresh') is True)
    if operation in ('models_state','models_save','models_delete','models_stats'):
        from u1_companion_info import models
        return models(self,operation,payload)
    raise ValueError('Unknown operation')

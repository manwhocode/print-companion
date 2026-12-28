def dispatch(self, ident, operation, payload):
    if operation in ('logs_export', 'logs_prepare_clear', 'logs_clear'):
        from u1_log_lists import export as export_logs, prepare as prepare_logs, clear as clear_logs
        if operation == 'logs_export': return export_logs(self, payload)
        if operation == 'logs_prepare_clear': return prepare_logs(self, payload)
        return clear_logs(self, ident, payload)
    raise ValueError('Unknown operation')

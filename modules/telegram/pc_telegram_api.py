def dispatch(self, ident, operation, payload):
    if operation=='telegram_link_status':
        from telegram_ui import link_status
        return link_status()
    if operation == 'telegram_control':
        from u1_telegram_control import apply_control
        return apply_control(self, ident, payload)
    raise ValueError('Unknown operation')

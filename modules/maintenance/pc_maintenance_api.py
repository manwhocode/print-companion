from pc_services import calibrating
def dispatch(self, ident, operation, payload):
    if operation == 'maintenance_state':
        return self.maintenance.state(self)
    if operation == 'maintenance_change':
        if calibrating(self):
            raise ValueError('Дождитесь завершения очереди калибровки.')
        return self.maintenance.change(self, ident, payload)
    raise ValueError('Unknown operation')

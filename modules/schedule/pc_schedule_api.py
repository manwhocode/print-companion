from pc_player_api import stock_adjust


def dispatch(self, ident, operation, payload):
    if operation == 'timed_pause_state': return self.timed_pause.state()
    if operation == 'timed_pause_prepare': return self.timed_pause.prepare(self,payload)
    if operation == 'timed_pause_arm': return self.timed_pause.arm(self,payload)
    if operation == 'timed_pause_cancel': return self.timed_pause.cancel(payload)
    if operation == 'schedule_state': return self.scheduler.state()
    if operation == 'schedule_prepare': return self.scheduler.prepare(self,payload)
    if operation == 'schedule_arm': return self.scheduler.arm(self,payload)
    if operation == 'schedule_cancel': return self.scheduler.cancel(payload)
    raise ValueError('Unknown operation')

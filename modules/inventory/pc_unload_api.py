from pc_services import calibrating
def dispatch(self, ident, operation, payload):
    if operation == 'filament_unload_state':
        return self.filament_unload.state()
    if operation in ('filament_unload_prepare', 'filament_unload_start'):
        if self.scheduler.active or self.timed_pause.active or calibrating(self):
            raise ValueError('Сначала завершите калибровку или отмените расписание и таймер печати.')
        if operation == 'filament_unload_prepare':
            return self.filament_unload.prepare(payload.get('target'))
        return self.filament_unload.start(payload.get('planId'))
    raise ValueError('Unknown operation')

def stock_adjust(store, payload):
    """Manual global speed / flow when the managed motion filter isn't installed."""
    from pc_version import EDITION
    import math
    if EDITION != 'bespok3d':
        raise ValueError('Wrong edition')
    field, command = {'stock_speed':('speed_factor','M220'),
                      'stock_flow':('extrude_factor','M221')}[payload['action']]
    previous,delta=payload.get('previous'),payload.get('delta')
    if (type(previous) is not int or type(delta) is not int or delta not in (-10,10)
            or not 10 <= previous <= 200 or not 10 <= previous+delta <= 200):
        raise ValueError('Invalid percentage')
    player=store.timed_pause.player_state()
    if not player.get('canPause') or not player.get('currentJob') or player['currentJob'] != payload.get('currentJob'):
        raise ValueError('Check the current job')
    def read():
        s=store.api('/printer/objects/query?gcode_move&u1_filament_profiles&print_stats')['status']
        profile=s.get('u1_filament_profiles',{})
        speed = profile.get('split_speed')
        stock = (isinstance(speed,dict) and speed.get('motionAvailable') is False) or (
            not speed and profile.get('state')=='unsupported')
        if (s['print_stats']['state']!='printing' or s['print_stats']['filename']!=player['filename']
                or not stock):
            raise ValueError('Printer state changed')
        return math.floor(100*s['gcode_move'][field]+.5)
    if read()!=previous:raise ValueError('Percentage changed')
    target=previous+delta
    store.api('/printer/gcode/script',{'script':command+' S'+str(target)})
    if read()!=target:raise ValueError('Check the current percentage before retrying')
    return {'percent':target}

def dispatch(self, ident, operation, payload):
    if operation == 'print_player_state':
        if payload.get('panel') is True:
            return self.timed_pause.player_state(panel=True)
        return self.timed_pause.player_state()
    if operation=='print_player_action' and payload.get('action') in ('stock_speed','stock_flow'):
        return stock_adjust(self,payload)
    if operation == 'print_player_action': return self.timed_pause.player_action(ident,payload)
    if operation == 'print_player_prepare': return self.scheduler.prepare_start(self,payload)
    if operation == 'print_player_start': return self.scheduler.start_now(self,payload)
    raise ValueError('Unknown operation')

class TemperatureControls:
    """Job-scoped heater commands and target locks independent of speed adjustment."""

    def heat_active(self):
        return (self.file is not None and self.vsd.current_file is self.file and
                self.stats.state == 'printing' and self.model and not self.temperature_test)

    def heat_info(self, zone):
        # Only alter existing print targets. Never preheat or poll/reassert a target.
        if not self.heat_active():
            return None
        try:
            if zone == 'bed':
                heater = self.heat_printer.lookup_object('heaters').lookup_heater('heater_bed')
                head, low, high = -1, 30, 100
            elif zone == 'nozzle':
                ext = self.toolhead.get_extruder()
                head = int(ext.get_name()[8:] or 0)
                heater = ext.get_heater()
                low, high = self.heat_ranges[head]
            else:
                return None
            value = heater.target_temp
            high = min(high, int(heater.max_temp))
            if not low <= value <= high or int(value) != value:
                return None
            return heater, dict(head=head, target=int(value), min=low, max=high,
                                locked=self.locks.get(zone)==(head,value))
        except (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError):
            return None

    def heat_status(self):
        if not self.heat_active():
            return {}
        result = {'job':self.job}
        for zone in ('nozzle','bed'):
            pair = self.heat_info(zone)
            if pair:
                result[zone] = pair[1]
        return result

    def change_heat(self, gcmd):
        zone = gcmd.get('ZONE','').lower()
        pair = self.heat_info(zone)
        action = gcmd.get('ACTION','').lower()
        if (not pair or self.vsd.cmd_from_sd or not self.job or gcmd.get('JOB','')!=self.job or
                action not in ('up','down','lock','unlock')):
            gcmd.respond_info('Temperature control unavailable')
            return
        heater, info = pair
        head, old = info['head'],info['target']
        target = old + {'up':1,'down':-1}.get(action,0)
        if (gcmd.get_int('HEAD',-2)!=head or gcmd.get_int('FROM',-1)!=old or
                gcmd.get_int('LOCKED',-1)!=int(info['locked']) or not info['min']<=target<=info['max']):
            gcmd.respond_info('Temperature or active head changed')
            return
        if target!=old:
            self.heat_printer.lookup_object('heaters').set_temperature(heater,target)
            if zone=='nozzle':
                self.boost=None
        if action!='unlock' and (info['locked'] or action=='lock') and heater.target_temp==target:
            self.locks[zone]=(head,target)
        else:
            self.locks.pop(zone,None)

    def locked_line(self, line):
        if not self.locks or not self.heat_active():
            return line
        body=command(line).upper()
        if body.startswith('TURN_OFF_HEATERS'):
            self.locks.clear()
            return line
        if not re.match(r'^M(?:104|109|140|190)\s',body):
            return line
        zone='bed' if body.startswith(('M140','M190')) else 'nozzle'
        if zone not in self.locks:
            return line
        try:
            pair=self.heat_info(zone)
            if pair and pair[1]['locked']:
                info=pair[1]
                if zone=='nozzle':
                    logical=parameter(line,'T')
                    if logical is not None:
                        if logical not in range(4):
                            return line
                        physical=int(logical) if parameter(line,'A',1)==0 else self.task.get_status()['extruder_map_table'][int(logical)]
                        if physical!=info['head']:
                            return line
                value=parameter(line,'S')
                if value is not None and info['min']<=value<=info['max']:
                    return replace_number(line,'S',info['target'])
        except (TypeError, KeyError, ValueError, IndexError):
            pass
        self.locks.pop(zone,None)
        return line

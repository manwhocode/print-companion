class BoostPolicy:
    def boost_job(self):
        # Expose an ID during preparation only for the current supported print.
        if (self.motion_enabled and (self.boost_type or self.boost_types) and self.file is not None and self.vsd.current_file is self.file
                and self.stats.state=='printing' and (self.model or self.layers==0)
                and math.isclose(self.move.speed_factor*60,1,abs_tol=self.EPSILON)):
            return self.job

    def boost_ready(self, extruder):
        try:
            heater=extruder.get_heater()
            temp=self.boost['temp']
            return heater.target_temp==temp and abs(heater.smoothed_temp-temp)<=5
        except Exception:
            return False

    def adjust_boost(self, gcmd, mode):
        if not self.job or gcmd.get('JOB','')!=self.job or self.vsd.cmd_from_sd:
            raise gcmd.error('Job changed')
        if mode=='normal':
            self.boost=None
            return
        head=gcmd.get_int('HEAD',-1)
        rate=gcmd.get_float('LIMIT',0.)
        temp=gcmd.get_int('TEMP',0)
        cap={'standard':32,'high_flow':55}.get(self.boost_types.get(head,self.boost_type),0)
        arming=mode=='arm'
        # A second click can be queued behind the same warm-up macro.
        if (self.boost and head in self.flow_limits and self.boost['head']==head
                and self.boost['temp']==temp and 1<=rate<=cap
                and math.isclose(self.boost['limit'],rate)):
            return
        if (self.boost or not self.boost_job() or head not in self.flow_limits or
                (arming and self.layers>=2) or (not arming and not self.available()) or
                not 1<=rate<=cap or not 150<=temp<=300 or self.factors['print']!=100):
            raise gcmd.error('Boost unavailable')
        extruder=self.toolhead.get_extruder()
        if not arming and extruder.get_name()!=('extruder'+(str(head) if head else '')):
            raise gcmd.error('Select the active head')
        # flow_limits stores filament mm/s, while the spool limit is in cubic mm/s.
        file_rate = self.flow_limits[head] * (math.pi * .875**2)
        if not math.isfinite(file_rate) or file_rate <= 0 or not math.isfinite(rate/file_rate):
            raise gcmd.error('Invalid G-code volume limit')
        self.boost={'head':head,'limit':rate,'scale':rate/file_rate,'temp':temp,'pending':self.layers<2}
        if not arming and not self.boost_ready(extruder):
            self.boost=None
            raise gcmd.error('Check nozzle temperature')
        return


def boost_velocity(speed, distance, extruded, scale, limit, velocity_limit):
    """E is the effective positive 1.75 mm filament feed after flow correction."""
    if not (0 < speed < math.inf and 0 < distance < math.inf and 0 < extruded < math.inf
            and 0 < scale < math.inf and 0 < limit < math.inf and 0 < velocity_limit < math.inf):
        return speed
    ceiling = limit * distance / (math.pi * .875**2 * extruded)
    return min(speed * scale, velocity_limit, ceiling)

class BoostPolicy:
    def boost_job(self):
        # Expose an ID during preparation only for the current supported print.
        if (self.motion_enabled and (self.boost_type or self.boost_types) and self.file is not None and self.vsd.current_file is self.file
                and self.stats.state=='printing' and (self.model or self.layers==0)
                and math.isclose(self.move.speed_factor*60,1,abs_tol=self.EPSILON)):
            return self.job

    @staticmethod
    def spool_vendor(task, head):
        vendors = task.get('filament_vendor')
        return vendors[head].strip().casefold() if vendors is not None else None

    def nozzle_matches(self, head, extruder=None):
        if extruder is None:
            extruder = self.toolhead.get_extruder()
            if self.HEADS.get(extruder.get_name()) != head:
                printer = getattr(self, 'heat_printer', None)
                if printer is None:
                    return True  # Checked again when this tool becomes active.
                extruder = printer.lookup_object('extruder'+(str(head) if head else ''))
        if not hasattr(extruder, 'get_status'):
            return False
        status = extruder.get_status(0)
        mode = self.boost_types.get(head, self.boost_type)
        return status.get('nozzle_diameter') == .4 and status.get('nozzle_volume_type') == mode

    def arm_heads(self, fields, *, defer=False, queued=None):
        # Validate before acknowledging the request, and again on SD handoff.
        rows = fields['heads']
        if (self.boost or self.queued_heads or self.boost_job() != fields['job'] or self.factors['print'] != 100
                or type(rows) is not list or not 1 <= len(rows) <= 4):
            raise ValueError('Check multi-head job')
        plan = {}
        task = self.task.get_status()
        for row in rows:
            if type(row) is not dict or set(row) != {'head','temp','limit','mode','material','hex'}:
                raise ValueError('Invalid head fields')
            head, rate, temp = row['head'], row['limit'], row['temp']
            if type(head) is not int or head not in range(4) or head in plan or head not in self.flow_limits:
                raise ValueError('Check head mapping')
            if queued is not None:
                self.rejected_head = head
            mode = self.boost_types.get(head, self.boost_type)
            file_rate = self.flow_limits[head] * (math.pi * .875**2)
            cap = {'standard':32, 'high_flow':55}.get(mode, 0)
            if (row['mode'] != mode or type(rate) not in (int,float) or not 1 <= rate <= cap
                    or type(temp) is not int or not 150 <= temp <= 300 or not 0 < file_rate < rate
                    or not self.matches_task(task, row)):
                raise ValueError('Check nozzle, spool and flow')
            vendor = self.spool_vendor(task, head)
            if self.boost_vendors.get(head,vendor) != vendor or (queued is not None and queued[head]['vendor'] != vendor):
                raise ValueError('Spool changed')
            if not self.nozzle_matches(head):
                if queued is not None:
                    self.boost_reason = 'nozzle'
                raise ValueError('Nozzle changed')
            plan[head] = dict(row, pending=True, vendor=vendor)
        request = {'heads':plan, 'pending':True, 'turbo':True, 'surfaces':fields.get('surfaces',0)}
        if defer:
            # One request per print, separate from the plan used by the current move.
            self.queued_heads = (copy.deepcopy(fields), request)
        else:
            self.boost = request
        self.boost_vendors.update({head:row['vendor'] for head,row in plan.items()})
        self.checked_head = self.rejected_head = None
        self.boost_reason = ''

    def accept_queued_heads(self):
        # Entered by the SD filter before dispatch, never from a nested move.
        fields, request = self.queued_heads
        if fields['job'] != self.boost_job() or self.factors['print'] != 100:
            self.queued_heads = None
            self.boost_reason = 'speed'
            return
        mutex = self.gcode.get_mutex()
        if mutex.test() or not self.vsd.cmd_from_sd:
            return
        self.queued_heads = None
        try:
            with mutex:
                self.arm_heads(fields, queued=request['heads'])
        except Exception:
            # A stale spool or unavailable sensor must never interrupt stock printing.
            self.boost = None
            self.boost_reason = self.boost_reason or 'material'

    @staticmethod
    def matches_task(task, row):
        head = row['head']
        return (task['filament_exist'][head] and task['filament_type'][head] == row['material']
                and task['filament_color_rgba'][head][:6].upper() == row['hex'])

    def group_profile(self, head, extruder):
        plan = self.boost['heads']
        row = plan.get(head)
        if not row:
            self.checked_head = None
            return
        failure = 'material'
        try:
            if self.checked_head != head:
                task = self.task.get_status()
                if not self.matches_task(task, row) or self.spool_vendor(task, head) != row['vendor']:
                    raise ValueError('Spool changed')
                if not self.nozzle_matches(head, extruder):
                    failure = 'nozzle'
                    raise ValueError('Nozzle changed')
                self.checked_head = head
            heater = extruder.get_heater()
            if heater.target_temp == row['temp'] and abs(heater.smoothed_temp-row['temp']) <= 5:
                return row
            self.boost_reason = 'temperature'
        except Exception:
            self.boost_reason = failure
        # No automatic rearm on a mismatch, even on a later tool change.
        del plan[head]
        self.checked_head = None
        self.rejected_head = head
        if not plan:
            self.boost = None

    def boost_status(self):
        plan = self.queued_heads[1] if self.queued_heads else self.boost
        if not plan or 'heads' not in plan:
            return dict(plan) if plan else None
        active = self.HEADS.get(self.toolhead.get_extruder().get_name())
        rows = [{key:row[key] for key in ('head','limit','temp','pending')}
                for row in plan['heads'].values()]
        focus = next((r for r in rows if r['head']==active), rows[0])
        return dict(focus, heads=rows, activeHead=active, pending=plan['pending'], turbo=True, surfaces=plan.get('surfaces',0))

    def single_spool(self, head):
        task = self.task.get_status()
        if 'filament_exist' in task and not task['filament_exist'][head]:
            raise ValueError('Missing filament')
        return (task['filament_type'][head], task['filament_color_rgba'][head][:6].upper(),
                self.spool_vendor(task, head))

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
            self.queued_heads = self.boost = None
            return
        if self.queued_heads:
            raise gcmd.error('Boost already pending')
        head=gcmd.get_int('HEAD',-1)
        rate=gcmd.get_float('LIMIT',0.)
        temp=gcmd.get_int('TEMP',0)
        cap={'standard':32,'high_flow':55}.get(self.boost_types.get(head,self.boost_type),0)
        arming=mode=='arm'
        surfaces=gcmd.get_int('SURFACES',0)
        if surfaces not in range(4):
            raise gcmd.error('Invalid boost surfaces')
        # A second click can be queued behind the same warm-up macro.
        if (self.boost and head in self.flow_limits and self.boost.get('head')==head
                and self.boost.get('surfaces',0)==surfaces and self.boost['temp']==temp and 1<=rate<=cap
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
        if not math.isfinite(file_rate) or file_rate <= 0:
            raise gcmd.error('Invalid G-code volume limit')
        self.boost_reason = ''
        try:
            identity = self.single_spool(head)
            if self.boost_vendors.get(head,identity[2]) != identity[2] or not self.nozzle_matches(head):
                raise ValueError('Spool or nozzle changed')
            self.single_identity = identity
        except Exception:
            raise gcmd.error('Check spool')
        self.checked_head = None
        self.boost={'surfaces':surfaces,'head':head,'limit':rate,'turbo':True,'temp':temp,'pending':self.layers<2}
        if not arming and not self.boost_ready(extruder):
            self.boost=None
            raise gcmd.error('Check nozzle temperature')
        self.boost_vendors[head] = identity[2]
        self.rejected_head = None
        return


def boost_velocity(speed, distance, extruded, limit, velocity_limit):
    """E is the effective positive 1.75 mm filament feed after flow correction."""
    if not (0 < speed < math.inf and 0 < distance < math.inf and 0 < extruded < math.inf
            and 0 < limit < math.inf and 0 < velocity_limit < math.inf):
        return speed
    ceiling = limit * distance / (math.pi * .875**2 * extruded)
    # Keep E/XY unchanged. The slicer's nominal feed never scales the target.
    return min(ceiling, velocity_limit, 500.0)

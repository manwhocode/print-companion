"""Extend the pinned SplitPrintSpeed hook without replacing stock movement commands."""
def apply(src):
    def patch(old,new):
        nonlocal src
        assert src.count(old)==1,old
        src=src.replace(old,new)
    patch('        self.flow_limits = {}\n\n    def start', '''        self.flow_limits = {}
        self.boost = None
        self.boost_type = ''
        self.layers = 0
        self.gain = 0.0

    def start''')
    # A digit after the first letter makes Klipper parse a traditional G-code.
    patch('U1_ADJUST_PRINT_SPEED','PC_ADJUST_PRINT_SPEED')
    # Blank Orca fields must not consume the next setting, in particular nozzle_diameter.
    patch(r"settings = dict(re.findall(r'^;\s*(\w+)\s*=\s*([^\r\n]+)', footer, re.M))",
          r"settings = dict(re.findall(r'^;[ \t]*(\w+)[ \t]*=[ \t]*([^\r\n]*)', footer, re.M))")
    patch("            table = self.task.get_status().get('extruder_map_table', [])",'''            filename=os.path.basename(file.name).lower()
            demo=re.fullmatch(r'pc-(?:xyz|quality)(hf)?-(?:pla|petg|abs|asa)-h([1-4])-[0-9a-f]{12}[.]gcode',filename)
            # Orca stores one shared flow value on the four-slot Generic demo projects.
            if demo and len(flows)==1 and len(diameters)==4:
                flows=flows*4
            table = self.task.get_status().get('extruder_map_table', [])''')
    patch("                self.flow_limits[head] = min(self.flow_limits.get(head, rate), rate)", """                self.flow_limits[head] = min(self.flow_limits.get(head, rate), rate)
            kind = settings.get('nozzle_volume_type','').strip()
            compatible_demo=demo and kind==('high_flow' if demo[1] else 'standard')
            if (kind in ('standard','high_flow') and all(d==1.75 for d in diameters)
                    and settings.get('nozzle_diameter') and all(d==.4 for d in vector(settings,'nozzle_diameter'))
                    and (compatible_demo or not filename.startswith(('pc-','speedteststructure')))
                    and settings.get('spiral_mode','').strip()=='0'):
                self.boost_type = kind""")
    patch('    def status(self):\n        travel = bool(self.available())', '''    def boost_job(self):
        # Expose an ID during preparation only for the current supported print.
        if (self.boost_type and self.file is not None and self.vsd.current_file is self.file
                and self.stats.state=='printing' and (self.model or self.layers==0)
                and math.isclose(self.move.speed_factor*60,1,abs_tol=self.EPSILON)):
            return self.job

    def status(self):
        travel = bool(self.available())
        boost_job = self.boost_job()''')
    patch("        if mode not in self.factors", """        if mode in ('arm','boost','normal'):
            if not self.job or gcmd.get('JOB','')!=self.job or self.vsd.cmd_from_sd:
                raise gcmd.error('Job changed')
            if mode=='normal':
                self.boost=None
                return
            head=gcmd.get_int('HEAD',-1)
            rate=gcmd.get_float('LIMIT',0.)
            temp=gcmd.get_int('TEMP',0)
            cap={'standard':32,'high_flow':55}.get(self.boost_type,0)
            arming=mode=='arm'
            # A second click can be queued behind the same warm-up macro.
            if (self.boost and head in self.flow_limits and self.boost['head']==head
                    and self.boost['temp']==temp and 1<=rate<=cap
                    and math.isclose(self.boost['limit'],min(rate,self.flow_limits[head]*math.pi*.875**2))):
                return
            if (self.boost or not self.boost_job() or head not in self.flow_limits or
                    (arming and self.layers>=2) or (not arming and not self.available()) or
                    not 1<=rate<=cap or not 150<=temp<=300 or self.factors['print']!=100):
                raise gcmd.error('Boost unavailable')
            extruder=self.toolhead.get_extruder()
            if not arming and extruder.get_name()!=('extruder'+(str(head) if head else '')):
                raise gcmd.error('Select the active head')
            self.boost={'head':head,'limit':min(rate,self.flow_limits[head]*math.pi*.875**2),'temp':temp,'pending':self.layers<2}
            if not arming and not self.boost_ready(extruder):
                self.boost=None
                raise gcmd.error('Check nozzle temperature')
            return
        if mode not in self.factors""")
    patch("        self.factors[mode] = max", """        if mode=='print':
            self.boost=None
        self.factors[mode] = max""")
    patch("'printAvailable': travel and bool(self.flow_limits), **self.factors}", """'printAvailable': travel and bool(self.flow_limits), 'boostType':self.boost_type, 'gain':round(self.gain,2),
                'caps':{str(k):round(v*math.pi*.875**2,3) for k,v in self.flow_limits.items()},
                'boostJob':boost_job,'beforeSecond':self.layers<2,
                'boost':dict(self.boost) if self.boost and boost_job else None, **self.factors}""")
    patch("            self.factors.update(print=100, travel=100)", """            self.factors.update(print=100, travel=100)
            self.boost=None""")
    patch('            if line.strip() in self.START_MODEL:\n                self.model = True',"""            if line.strip() in self.START_MODEL:
                self.layers+=1
                self.model = True""")
    patch('            self.model, self.role = False,', """            self.boost=None
            self.model, self.role = False,""")
    patch("(self.factors['print'] != 100 or self.factors['travel'] != 100)", "(self.boost or self.factors['print'] != 100 or self.factors['travel'] != 100)")
    patch('    def move_speed(self, origin, position, speed):',"""    def boost_ready(self, extruder):
        try:
            heater=extruder.get_heater()
            temp=self.boost['temp']
            return heater.target_temp==temp and abs(heater.smoothed_temp-temp)<=5
        except Exception:
            return False

    def move_speed(self, origin, position, speed):""")
    patch("            ceiling = min(self.toolhead.max_velocity, rate * distance / de)", """            ceiling = min(self.toolhead.max_velocity, rate * distance / de)
            if self.boost and self.layers>=2 and self.boost['head']==int(match.group(1) or 0):
                if not self.boost_ready(self.toolhead.get_extruder()):
                    self.boost=None
                    return speed
                self.boost['pending']=False
                # Deposited volume is based on actual E after flow override. Preserve
                # finish passes and the slicer's special roles. Never change travel.
                if self.role in ('inner wall','perimeter','internal infill','sparse infill','internal solid infill','solid infill'):
                    return self.track_gain(distance,speed,min(speed*2, ceiling, self.boost['limit']*distance/(math.pi*.875**2*de)))""")
    patch('    def boost_ready(self, extruder):',"""    def track_gain(self,distance,speed,actual):
        if speed>0 and actual>0 and speed!=actual:
            self.gain+=distance/speed-distance/actual
        return actual

    def boost_ready(self, extruder):""")
    patch("        return max(speed, min(ceiling, requested)) if multiplier > 100 else requested", """        actual = max(speed, min(ceiling, requested)) if multiplier > 100 else requested
        return self.track_gain(distance,speed,actual) if de>self.EPSILON else actual""")
    return src

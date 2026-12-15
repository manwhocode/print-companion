from pathlib import Path

def apply(src):
    def patch(old,new):
        nonlocal src
        assert src.count(old)==1,old
        src=src.replace(old,new)
    patch("        self.gcode.register_command('PC_ADJUST_PRINT_SPEED', self.adjust)", """        self.heat_printer=printer
        self.gcode.register_command('PC_ADJUST_PRINT_SPEED', self.adjust)
        self.gcode.register_command('PC_PRINT_HEAT', self.change_heat)""")
    patch("        self.gain = 0.0", """        self.gain = 0.0
        self.locks={}
        self.temperature_test=False
        self.heat_ranges={}""")
    patch("        if settings.get('enable_overhang_speed'", """        self.temperature_test=(b'; PC_CALIBRATED temp' in header or 'temperature_tower' in header.lower().decode('ascii','ignore') or os.path.basename(file.name).lower().startswith(('pc-temp','pc-quadtemp','temperature_tower')))
        try:
            table=self.task.get_status()['extruder_map_table']
            low=vector(settings,'nozzle_temperature_range_low')
            high=vector(settings,'nozzle_temperature_range_high')
            for i,head in enumerate(table):
                if type(head) is not int or head not in range(4):
                    continue
                prev=self.heat_ranges.get(head,(170,300))
                self.heat_ranges[head]=(max(prev[0],math.ceil(low[i if len(low)>1 else 0])),
                                        min(prev[1],math.floor(high[i if len(high)>1 else 0])))
        except (ValueError,TypeError,IndexError,KeyError,AttributeError,OverflowError):
            self.heat_ranges={}
        if settings.get('enable_overhang_speed'""")
    patch("    def boost_job(self):",Path(__file__).with_name('heat_methods.inc').read_text('utf8')+"    def boost_job(self):")
    patch("'boostJob':boost_job","'heat':self.heat_status(),'boostJob':boost_job")
    patch("            self.model, self.role = False,", "            self.locks.clear()\n            self.model, self.role = False,")
    patch("        elif self.TOOL_CHANGE.match(line):", "        elif self.TOOL_CHANGE.match(line):\n            self.locks.pop('nozzle',None)")
    patch("    def process(self, line):", """    def process(self, line):
        result=self.profile_line(line)
        if self.split_speed is not None and self.split_speed.locks:
            return self.split_speed.locked_line(result)
        return result

    def profile_line(self, line):""")
    patch("            result = self.plan.rewrite(line, self.vsd.file_position, task, self.active_head())", """            result = self.plan.rewrite(line, self.vsd.file_position, task, self.active_head())
            if (self.split_speed is not None and self.split_speed.temperature_test and
                    re.match(r'^M(?:104|109|140|190)\\s',code,re.I)):
                result=line""")
    return src

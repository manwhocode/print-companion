class U1Dryer(DryerController):
    def bind(self):
        original_sample=self.chamber.temperature_callback
        def sample(read_time,temp):
            original_sample(read_time,temp);self.last_chamber_sample=self.reactor.monotonic()
        self.chamber.sensor.setup_callback(sample)
        vsd=self.printer.lookup_object('virtual_sdcard');original=vsd.do_resume
        def guarded():
            self.check_print();return original()
        vsd.do_resume=guarded
        for name in ('SDCARD_PRINT_FILE','SDCARD_PRINT_FILE_WITH_PARAMETERS','SDCARD_PRINT_PL_RESTORE','M24'):
            old=self.gcode.register_command(name,None)
            if old is not None:
                def guarded_command(gcmd,handler=old):self.check_print();return handler(gcmd)
                self.gcode.register_command(name,guarded_command)

def load_config(config):return U1Dryer(config)

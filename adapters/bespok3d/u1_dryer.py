class U1Dryer(DryerController):
    def bind(self):
        port = self.printer.lookup_object('pc_print_events', None)
        self.ready_for_heat = False
        if port is None or getattr(port, 'api_version', 0) != 1:
            return
        # Both registrations must succeed before the command can request heat.
        port.register_start_guard('print-companion-drying', self.check_print)
        port.register_temperature_observer('print-companion-drying', self.sensor_name, self.sample)
        self.ready_for_heat = True

    def sample(self, *args):
        self.last_chamber_sample = self.reactor.monotonic()

    def guard(self, starting=False):
        if not getattr(self, 'ready_for_heat', False):
            raise ValueError('Drying requires u1-base start guards and chamber samples')
        return super().guard(starting)

    def get_status(self, eventtime=None):
        return dict(super().get_status(eventtime), available=getattr(self,'ready_for_heat',False))


def load_config(config):
    return U1Dryer(config)

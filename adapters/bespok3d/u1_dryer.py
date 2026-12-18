class U1Dryer(DryerController):
    def bind(self):
        port = self.printer.lookup_object('pc_print_events', None)
        self.ready_for_heat = bind_events(port, 'print-companion-drying', [
            ('register_start_guard', self.check_print),
            ('register_temperature_observer', self.sample, self.sensor_name),
        ])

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

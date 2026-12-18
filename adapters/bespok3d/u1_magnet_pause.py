class U1MagnetPause(MagnetController):
    def bind(self):
        port = self.printer.lookup_object('pc_print_events', None)
        self.available = bind_events(port, 'print-companion-magnets', [
            ('register_after_layer', self.layer_changed),
            ('register_after_pause', self.paused),
            ('register_before_resume', self.resume_guard),
            ('register_after_resume', self.resumed),
        ])
        if not self.available:
            self.plan.update(state='unsupported', message='Waiting for u1-base pause and layer events')

    def paused(self):
        self.cycle += 1
        self.park = None

    def resumed(self):
        if self.pause.is_paused:
            return
        self.park = None
        self.plan['requiresManualResume'] = False
        if self.plan['state'] == 'waiting_insertion':
            self.plan.update(state='active', message='Печать продолжена.')
        self.persist()


def load_config(config):
    return U1MagnetPause(config)

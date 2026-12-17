class U1MagnetPause(MagnetController):
    def bind(self):
        port = self.printer.lookup_object('pc_print_events', None)
        if port is None or getattr(port, 'api_version', 0) != 1:
            self.plan.update(state='unsupported', message='Waiting for u1-base pause and layer events')
            return
        owner = 'print-companion-magnets'
        port.register_after_layer(owner, self.layer_changed)
        port.register_after_pause(owner, self.paused)
        port.register_before_resume(owner, self.resume_guard)
        port.register_after_resume(owner, self.resumed)
        self.available = True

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

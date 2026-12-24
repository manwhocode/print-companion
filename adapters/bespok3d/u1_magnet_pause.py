class U1MagnetPause(MagnetController):
    def bind(self):
        port = sd_print_hooks(self.printer)
        self.available = bind_events(port, 'print-companion-magnets', [
            ('register_after_layer', self.layer_changed),
            ('register_after_pause', self.paused),
            ('register_before_restore', self.resume_guard),
            ('register_before_resume_without_move', self.require_return_move),
            ('register_after_resume', self.resumed),
        ])
        if not self.available:
            self.plan.update(state='unsupported', message='Waiting for u1-base pause and layer events')

    def require_return_move(self):
        if self.park and self.park['key'][0] == self.job:
            raise ValueError('Стол опущен. Для возврата в точку печати используйте штатное продолжение.')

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

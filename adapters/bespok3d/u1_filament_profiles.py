"""Integration proposal v1. No stock method reassignment or command replacement."""
class SplitPrintSpeed(SpeedPolicy):
    @classmethod
    def attach(cls, printer, task, toolhead):
        port = printer.lookup_object('pc_print_events', None)
        if port is None or getattr(port, 'api_version', 0) != 1:
            return None
        return cls(printer, task, toolhead)

    def bind(self):
        # The filter receives a physical move after flow correction. It returns
        # only a speed, so neither the modal F register nor E can be modified.
        self.port = self.heat_printer.lookup_object('pc_print_events')
        self.port.register_motion_filter('print-companion-profiles', self.motion)

    def motion(self, line, origin, target, speed):
        pending, self.pending = self.pending, None
        if not pending or pending != line or not self.available() or not self.vsd.is_cmd_from_sd():
            return speed
        return self.move_speed(origin, target, speed)


class U1FilamentProfiles(ProfileController):
    OWNER = 'print-companion-profiles'

    def bind(self):
        self.held = False
        if self.split_speed is None:
            self.status.update(state='unsupported', message='Waiting for u1-base print and motion filters')
            return
        port = self.split_speed.port
        port.register_before_resume(self.OWNER, self.before_resume)
        port.register_line_filter(self.OWNER, self.filter_line)
        port.register_end(self.OWNER, self.release)
        self.printer.register_event_handler('klippy:shutdown', self.release)
        self.printer.register_event_handler('klippy:disconnect', self.release)

    def before_resume(self):
        try:
            if self.vsd.file_position == 0:
                self.release()
            self.prepare_file()
            if self.plan and self.plan.enabled and not self.held:
                task = self.task.get_status()
                if not task.get('flow_calibrate') and self.plan.k_values(task, self.actual_k()):
                    self.task.suppress_pressure_advance_reset(self.OWNER)
                    self.held = True
        except Exception:
            self.release()
            raise

    def filter_line(self, line):
        try:
            return self.process(line)
        except Exception:
            self.release()
            raise

    def release(self, *args):
        if self.held:
            self.task.resume_pressure_advance_reset(self.OWNER)
            self.held = False
        if self.split_speed:
            self.split_speed.reset()
        self.plan = None


def load_config(config):
    return U1FilamentProfiles(config)

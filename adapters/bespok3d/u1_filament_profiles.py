"""Integration proposal v1. No stock method reassignment or command replacement."""
def supports(owner, *methods):
    return all(callable(getattr(owner, method, None)) for method in methods)


def print_events(printer):
    # Local contract for testing. Activate only complete, versioned lifecycle support.
    events = printer.lookup_object('pc_print_events', None)
    if getattr(events, 'api_version', None) != 1:
        return None
    if not supports(events, 'register_before_resume', 'register_line_filter', 'register_end'):
        return None
    return events


class SplitPrintSpeed(SpeedPolicy):
    @classmethod
    def attach(cls, printer, task, toolhead):
        events = print_events(printer)
        if events is None:
            return None
        return cls(printer, task, toolhead, motion_enabled=supports(events, 'register_motion_filter'))

    def bind(self):
        # Enrol motion with the lifecycle group so it cannot outlive a failed bind.
        pass

    def motion(self, line, origin, target, speed):
        pending, self.pending = self.pending, None
        if not pending or pending != line or not self.available() or not self.vsd.is_cmd_from_sd():
            return speed
        return self.move_speed(origin, target, speed)


class U1FilamentProfiles(ProfileController):
    OWNER = 'print-companion-profiles'

    def bind(self):
        self.held = False
        port = print_events(self.printer)
        bindings = [('register_before_resume', self.before_resume),
                    ('register_line_filter', self.filter_line),
                    ('register_end', self.release)]
        if self.split_speed and self.split_speed.motion_enabled:
            bindings.append(('register_motion_filter', self.split_speed.motion))
        if not bind_events(port, self.OWNER, bindings):
            self.split_speed = None
            self.status.update(state='unsupported', message='Waiting for u1-base print lifecycle and line filter')
            return
        self.temperature_supported = True
        self.pressure_supported = supports(self.task, 'suppress_pressure_advance_reset',
                                           'resume_pressure_advance_reset')
        self.printer.register_event_handler('klippy:shutdown', self.release)
        self.printer.register_event_handler('klippy:disconnect', self.release)

    def before_resume(self):
        try:
            if self.vsd.file_position == 0:
                self.release()
            self.prepare_file()
            if self.pressure_supported and self.plan and self.plan.enabled and not self.held:
                task = self.task.get_status()
                if self.plan.saved_k(task):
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
        try:
            if self.held:
                self.task.resume_pressure_advance_reset(self.OWNER)
                self.held = False
        finally:
            if self.split_speed:
                self.split_speed.reset()
            self.plan = None


def load_config(config):
    return U1FilamentProfiles(config)

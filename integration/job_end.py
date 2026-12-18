class PrintEnd:
    """One terminal notification per task, including consecutive reprints."""
    def __init__(self, printer, on_end):
        self.printer, self.on_end = printer, on_end
        self.active = False
        self.filename = None
        printer.register_event_handler('print_stats:new_task_start', self.start)
        printer.register_event_handler('print_stats:stop', self.stop)
        printer.register_event_handler('klippy:disconnect', self.disconnect)

    def status(self):
        try:
            now = self.printer.get_reactor().monotonic()
            return self.printer.lookup_object('print_stats').get_status(now)
        except Exception:
            return {}

    def start(self, *args):
        self.active = True
        self.filename = self.status().get('filename')

    def disconnect(self, *args):
        if self.active:
            self.active = False
            self.on_end('disconnected', None)

    def stop(self, *args):
        # Snapmaker also sends stop when there was no job. Such an event
        # must not consume a newly armed plan or replay a completion photo.
        if not self.active:
            return
        stats = self.status()
        state = stats.get('state')
        if state in ('printing', 'paused'):
            return
        self.active = False
        name = stats.get('filename')
        if state not in ('complete', 'cancelled', 'error'):
            state = 'unknown'
        self.on_end(state, name if name and name == self.filename else None)

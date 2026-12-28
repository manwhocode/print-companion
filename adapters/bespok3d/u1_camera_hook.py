def frame(self, job):
    """Use only the last fresh frame. No motion, LED commands or waits in an SD filter."""
    self.status['phase'] = 'skipped'
    if not job['ready'] or not self.events.active or self.printer.is_shutdown():
        return
    stats = self.events.status()
    info = stats.get('info') or {}
    if (stats.get('state') != 'printing' or not self.events.filename or
            stats.get('filename') != self.events.filename or not info.get('total_layer') or
            info.get('current_layer') != info['total_layer'] or
            not self.card.is_cmd_from_sd() or self.card.must_pause_work):
        return
    cutoff = time.time()
    self.queue('stage', job, self.events.filename, after=cutoff-2, before=cutoff)
    self.status['phase'] = 'requested'

def frame(self, job):
    self.status['phase'] = 'skipped'
    if not job['ready'] or not job['by_layer'] or not self.events.active:
        return
    stats = self.events.status()
    info = stats.get('info') or {}
    if (stats.get('state') != 'printing' or not self.events.filename or
            stats.get('filename') != self.events.filename or not info.get('total_layer') or
            info.get('current_layer') != info['total_layer'] or
            self.printer.is_shutdown() or not self.card.is_cmd_from_sd() or self.card.must_pause_work):
        return
    lookup = self.printer.lookup_object
    gcode = lookup('gcode')
    mutex = gcode.get_mutex()
    if mutex.test():
        return
    with mutex:
        clock = self.printer.get_reactor().monotonic
        tool = lookup('toolhead')
        now = clock()
        pos = tool.get_position()
        status = tool.get_status(now)
        lo, hi = status['axis_minimum'], status['axis_maximum']
        height = job['height']
        z = lookup('gcode_move').get_status(now)['gcode_position'][2]
        # Clear the last layer vertically before moving to the rear left.
        # Only a verified by-layer Orca job on the U1's full bed is eligible.
        if (not set('xyz').issubset(status['homed_axes']) or not height or
                not 0 < height <= 270 or not height-.1 <= z <= height+3 or
                not abs(z-pos[2]) <= 3 or not all(0 <= pos[i] <= 270 for i in (0,1)) or
                not all(lo[i] <= 20 and hi[i] >= 250 for i in (0,1)) or
                not lo[2] <= pos[2] <= hi[2]-10):
            return
        previous = lookup('led cavity_led').get_status(now)['color_data'][0][3]
        if not 0 <= previous <= 1:
            return
        try:
            if previous < 1:
                gcode.run_script_from_command('SET_LED LED=cavity_led WHITE=1 SYNC=1')
            tool.manual_move([None, None, min(pos[2]+18., hi[2]-1.)], 12.)
            tool.manual_move([20., 235., None], 100.)
            # Timestamp the end of physical motion, not the earlier SD dispatch.
            arrival = tool.get_last_move_time()
            delay = arrival - tool.get_status(clock())['estimated_print_time']
            if not 0 <= delay <= 12 or self.job is not job or self.card.must_pause_work:
                return
            parked = time.time() + delay
            # Fixed exposure window in the planner, independent of camera or network.
            tool.dwell(STILL_SECONDS)
            if self.job is job and not self.card.must_pause_work:
                self.queue('stage', job, self.events.filename,
                           after=parked+.60, before=parked+STILL_SECONDS-.15)
                self.status['phase'] = 'framed'
        finally:
            if previous < 1:
                gcode.run_script_from_command('SET_LED LED=cavity_led WHITE=%.6f SYNC=1' % previous)

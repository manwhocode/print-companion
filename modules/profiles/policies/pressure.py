class PressureAdvancePlan:
    """Use the native calibration result first, then the job snapshot."""

    def saved_k(self, task):
        if not self.pressure or task.get('flow_calibrate') is True:
            return {}
        return {head: profile['pressureAdvance'] for head, profile in self.resolve(task).items()
                if 'pressureAdvance' in profile}

    def k_values(self, task, actual):
        # The native U1 calibration has priority across the entire job.
        if self.pressure and task.get('flow_calibrate') is True:
            for head in self.resolve(task):
                self.fresh_k.setdefault(head, actual[head])
        return self.saved_k(task)

    def rewrite_k(self, line, body, profiles, active):
        match = re.search(r'(?:^|\s)EXTRUDER=(extruder[123]?)(?=\s|$)', body, re.I)
        if 'EXTRUDER=' in body.upper() and not match:
            return line
        head = (int(match.group(1)[8:] or 0) if match else active)
        value = self.fresh_k.get(head, profiles.get(head, {}).get('pressureAdvance'))
        if value is not None and re.search(r'(?:^|\s)ADVANCE=', body, re.I):
            return replace_number(line, 'ADVANCE', value, True)
        return line


class PressureAdvanceController:
    def actual_k(self):
        return {head: self.printer.lookup_object('extruder' if head == 0 else 'extruder%d' % head).get_status(0)['pressure_advance'] for head in range(4)}

    def apply_k(self, task):
        if not self.plan.pressure:
            return
        if task.get('flow_calibrate') is True:
            self.plan.k_values(task, self.actual_k())
            return
        targets = self.plan.saved_k(task)
        if not targets:
            return
        actual = self.actual_k()
        for head, value in targets.items():
            name = 'extruder' if head == 0 else 'extruder%d' % head
            if abs(actual[head] - value) > 0.0000001:
                self.gcode.run_script_from_command('SET_PRESSURE_ADVANCE EXTRUDER=%s ADVANCE=%.9g' % (name, value))
                if abs(self.actual_k()[head] - value) > 0.0000001:
                    raise ValueError('Не подтверждено применение K головки %d.' % (head + 1))

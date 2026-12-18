def dispatch(self, ident, operation, payload):
    if operation == 'bed_calibration_prepare':
        return self.calibration_jobs.prepare_bed()
    if operation == 'bed_calibration_start':
        return self.calibration_jobs.start_bed(payload)
    if operation == 'vibration_calibration_prepare':
        return self.calibration_jobs.prepare_machine_calibration('vibration')
    if operation == 'vibration_calibration_start':
        return self.calibration_jobs.start_machine_calibration(payload, 'vibration')
    if operation in ('calibration_run_state', 'calibration_run_prepare', 'calibration_run_start', 'calibration_run_stop'):
        if operation == 'calibration_run_state':
            return self.calibration_jobs.state()
        if operation == 'calibration_run_prepare':
            return self.calibration_jobs.prepare(payload)
        if operation == 'calibration_run_start':
            return self.calibration_jobs.start(payload)
        return self.calibration_jobs.stop()
    raise ValueError('Unknown operation')

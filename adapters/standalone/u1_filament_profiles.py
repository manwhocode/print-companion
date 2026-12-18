class SplitPrintSpeed(SpeedPolicy):
    STOCK = {
        'gcode': 'e857546ab17e0bca13a0286cf8ea50f2271382702412a2df269183f12bc8e484',
        'gcode_move': '1de8e2545d783ffaab34c753424f535dda235cfd0108c14335dc1f02c88a2c0c',
        'virtual_sdcard': '38e769f078ee637c3393008e8d0dbb87dc4261ea1f1cd6ae9061fdb23673dc1e',
    }
    @classmethod
    def attach(cls, printer, task, toolhead):
        try:
            for name, expected in cls.STOCK.items():
                obj = printer.lookup_object(name)
                with open(inspect.getfile(type(obj)), 'rb') as source:
                    if hashlib.sha256(source.read()).hexdigest() != expected:
                        return None
            return cls(printer, task, toolhead)
        except (OSError, TypeError):
            return None
        except Exception:
            logging.exception('Print Companion: split speed unavailable')
            return None

    def bind(self):
        self.original_run = self.gcode.run_script
        if self.original_run != type(self.gcode).run_script.__get__(self.gcode):
            raise RuntimeError('Unexpected G-code dispatcher')
        self.gcode.run_script = self.run

    def run(self, script):
        if script is not self.pending:
            return self.original_run(script)
        self.pending = None
        # Stock run_script takes this mutex and dispatches exactly the same line.
        with self.gcode.get_mutex():
            if not self.available() or not self.vsd.cmd_from_sd:
                return self.gcode.run_script_from_command(script)
            origin = tuple(self.move.last_position)
            transform = self.move.move_with_transform

            def scaled_move(position, speed):
                return transform(position, self.move_speed(origin, position, speed))

            self.move.move_with_transform = scaled_move
            try:
                return self.gcode.run_script_from_command(script)
            finally:
                if self.move.move_with_transform is scaled_move:
                    self.move.move_with_transform = transform


class U1FilamentProfiles(ProfileController):
    def bind(self):
        self.pressure_supported = True
        self.temperature_supported = True
        self.original_resume = self.vsd.do_resume
        self.original_process = self.vsd.process_gcode_line
        self.vsd.do_resume = self.resume
        self.vsd.process_gcode_line = self.process

    def resume(self):
        self.prepare_file()
        return self.original_resume()

    def process(self, line):
        line = self.original_process(line)
        if line.startswith(('SET_PRINT_STATS_INFO', '; max_layer_z ', '; print_sequence ', 'PRINT_END')):
            self.printer.send_event('print_companion:camera_line', line)
        return super().process(line)


def load_config(config):
    return U1FilamentProfiles(config)

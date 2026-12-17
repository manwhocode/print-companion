class U1MagnetPause(MagnetController):
    def bind(self):
        installed = []
        try:
            for name, method in [('SET_PRINT_STATS_INFO', self.layer), ('PAUSE', self.observed_pause), ('RESUME', self.resume), ('RESUME_BASE', self.resume_base)]:
                old = self.gcode.register_command(name, None)
                if old is None: raise ValueError('Не найдена штатная команда ' + name)
                installed.append((name, old)); setattr(self, 'original_' + name, old)
                self.gcode.register_command(name, method)
            self.available = True
        except Exception as error:
            for name, old in reversed(installed):
                self.gcode.register_command(name, None); self.gcode.register_command(name, old)
            self.plan['state'] = 'unsupported'; self.plan['message'] = str(error)

    def observed_pause(self, gcmd):
        was = self.pause.is_paused
        try: return self.original_PAUSE(gcmd)
        finally:
            if not was and self.pause.is_paused: self.cycle += 1; self.park = None

    def resume(self, gcmd):
        try: self.resume_guard()
        except Exception as error: raise gcmd.error(str(error))
        return self.original_RESUME(gcmd)

    def resume_base(self, gcmd):
        try: self.resume_guard()
        except Exception as error: raise gcmd.error(str(error))
        result = self.original_RESUME_BASE(gcmd)
        if not self.pause.is_paused:
            self.park = None
            self.plan['requiresManualResume'] = False
            if self.plan['state'] == 'waiting_insertion':
                self.plan.update(state='active', message='Печать продолжена.'); self.persist()
            else: self.persist()
        return result

    def layer(self, gcmd):
        result = self.original_SET_PRINT_STATS_INFO(gcmd)
        self.layer_changed(gcmd)
        return result


def load_config(config): return U1MagnetPause(config)

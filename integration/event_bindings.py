def sd_print_hooks(printer):
    """The SD owner publishes an optional, versioned set of registrations."""
    card = printer.lookup_object('virtual_sdcard', None)
    hooks = getattr(card, 'print_hooks', None)
    return hooks if getattr(hooks, 'api_version', None) == 1 else None


def bind_events(port, owner, bindings):
    """Validate a whole group. Leave inert callbacks even on ports without undo."""
    if getattr(port, 'api_version', None) != 1:
        return False
    methods = [getattr(port, name, None) for name, *_ in bindings]
    if not all(callable(fn) for fn in methods):
        return False
    active = False
    undo = []

    def gated(name, callback):
        # File dispatch is hot. Avoid packing arguments on every line and move.
        if name == 'register_line_filter':
            def filter_line(line):
                return callback(line) if active else line
            return filter_line
        if name == 'register_motion_filter':
            def move(line, origin, target, speed):
                return callback(line, origin, target, speed) if active else speed
            return move
        def invoke(*args, **kwargs):
            if active:
                return callback(*args, **kwargs)
        return invoke

    try:
        for register, (name, callback, *params) in zip(methods, bindings):
            remove = register(owner, *params, gated(name, callback))
            if remove is False:
                raise RuntimeError('Registration declined')
            if callable(remove):
                undo.append(remove)
    except Exception:
        import logging
        logging.warning('%s: event group unavailable', owner)
        for remove in reversed(undo):
            try:
                remove()
            except Exception:
                logging.warning('%s: inactive event binding retained', owner)
        return False
    active = True
    return True

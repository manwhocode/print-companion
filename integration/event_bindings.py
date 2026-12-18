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
        def invoke(*args, **kwargs):
            if active:
                return callback(*args, **kwargs)
            if name == 'register_line_filter':
                return args[0] if args else kwargs['line']
            if name == 'register_motion_filter':
                return args[3] if args else kwargs['speed']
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

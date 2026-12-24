"""U1-only quiet preset. The UI requests a restart separately after confirmation."""
import re


LIMITS = dict(max_velocity=150, max_accel=3000, max_z_accel=30, square_corner_velocity=5)
AXES = dict(x='tmc2240 stepper_x', y='tmc2240 stepper_y', z='tmc2209 stepper_z')
SHAKE = 'gcode_macro shake_z'
FLAG = '# Print Companion quiet v1 '
PROFILE = dict(LIMITS, x=999999, y=999999, z=999999, reset=30)


def scan(data):
    lines = data.decode('utf8').splitlines(keepends=True)
    sections, values, fields = {}, {}, {}
    section = None
    resets, velocity = [], []
    for i, line in enumerate(lines):
        text = re.split('[#;]', line, 1)[0].strip()
        if not text:
            continue
        if text.startswith('['):
            section = text.strip('[]').strip().lower()
            if section in ('printer', SHAKE, *AXES.values()):
                if section in sections:
                    raise ValueError('Duplicate U1 section')
                sections[section] = i
            continue
        if section == SHAKE:
            if re.match(r'^SET_MAX_Z_ACCEL\b', text, re.I):
                resets.append(i)
            if re.match(r'^SET_MAX_Z_VELOCITY\b', text, re.I):
                velocity.append(text)
            continue
        option = re.split('[:=]', text, 1)[0].strip().lower()
        if section == 'printer' and option in LIMITS:
            key = option
        elif section in AXES.values() and option == 'stealthchop_threshold':
            key = next(k for k, v in AXES.items() if v == section)
        else:
            continue
        if key in fields:
            raise ValueError('Duplicate U1 parameter')
        fields[key] = i
    if len(sections) != 5 or not LIMITS.keys() <= fields.keys() or len(resets)!=2 or not velocity:
        raise ValueError('Unsupported printer.cfg layout')
    if not re.fullmatch(r'SET_MAX_Z_VELOCITY\s+V=30(?:\.0+)?',velocity[-1],re.I):
        raise ValueError('Unexpected SHAKE_Z velocity')
    fields['reset'] = resets[-1]
    matches = {}
    for key, i in fields.items():
        name = r'SET_MAX_Z_ACCEL\s+A\s*=' if key=='reset' else r'[\w_]+\s*[:=]'
        match = re.fullmatch(r'(\s*'+name+r'[ \t]*)(\d+(?:\.\d+)?)([ \t]*(?:[#;][^\r\n]*)?\r?\n?)',lines[i],re.I)
        if not match:
            raise ValueError('Unsupported U1 value')
        values[key], matches[key] = (float(match[2]) if '.' in match[2] else int(match[2])), match
    for key in AXES:
        values.setdefault(key, None)
    if values['reset'] != values['max_z_accel']:
        raise ValueError('SHAKE_Z and Z acceleration differ')
    return values, lines, sections, fields, matches


def change(data, desired):
    _, lines, sections, fields, matches = scan(data)
    for k,i in fields.items():
        m = matches[k]
        if desired[k] is None:
            lines[i] = ''
        elif float(m[2]) != desired[k]:
            lines[i] = m[1]+str(desired[k])+m[3]
    for k,section in AXES.items():
        if k not in fields and desired[k] is not None:
            i = sections[section]
            nl = '\r\n' if lines[i].endswith('\r\n') else '\n'
            lines[i] += 'stealthchop_threshold: '+str(desired[k])+nl
    result = ''.join(lines).encode()
    if scan(result)[0] != desired:
        raise ValueError('Quiet profile verification failed')
    return result


def active(api):
    cfg = {k.lower():v for k,v in api('/printer/objects/query?configfile=config')['status']['configfile']['config'].items()}
    values = {k:float(cfg['printer'][k]) for k in LIMITS}
    for key, name in AXES.items():
        v = cfg[name].get('stealthchop_threshold')
        values[key] = None if v is None else float(v)
    values['reset'] = float(re.findall(r'(?im)^\s*SET_MAX_Z_ACCEL\s+A=([\d.]+)',cfg[SHAKE]['gcode'])[-1])
    return values

from u1_feeder_settings import atomic, sha, writable, write_checked
def handle(editor, action, payload):
    if action not in ('state','apply','restart_check'):
        raise ValueError('Unknown quiet mode request')
    path = editor.config
    data = path.read_bytes()
    disk = scan(data)[0]
    running = active(editor.api)
    marks = [line for line in data.decode().splitlines() if line.startswith(FLAG)]
    if len(marks)>1 or (marks and not re.fullmatch(FLAG+'[a-f0-9]{64}',marks[0])):
        raise ValueError('Invalid quiet profile marker')
    enabled = bool(marks)
    digest = marks[0][len(FLAG):] if enabled else sha(data)
    backup = editor.folder / ('quiet-'+digest+'.cfg')
    if enabled:
        if backup.is_symlink() or not backup.is_file() or sha(backup.read_bytes())!=digest or disk!=PROFILE:
            raise ValueError('Quiet settings or backup changed. Review printer.cfg.')
        original = backup.read_bytes()
        if sha(original)!=digest:
            raise ValueError('Changed quiet backup')
        desired = scan(original)[0]
        if any(desired[k]<LIMITS[k] for k in LIMITS):
            raise ValueError('Invalid backup')
    else:
        desired = PROFILE
    eligible = enabled or (all(disk[k]>=LIMITS[k] for k in LIMITS) and disk!=PROFILE)
    pending = disk!=running
    state = dict(enabled=enabled, current=disk, active=running, target=desired, pending=pending,
                 canWrite=writable(path), supported=eligible, hash=sha(data))
    try:
        editor.require_safe()
        state['idle']=True
    except (ValueError, PermissionError):
        state['idle']=False
    if action=='state':
        return state
    if payload.get('hash')!=sha(data) or payload.get('confirm') is not True:
        raise ValueError('Review the current profile again')
    editor.require_safe()
    if action=='restart_check':
        if not pending or data!=path.read_bytes():
            raise ValueError('Reload the current U1 configuration')
        return state
    if pending or not eligible or payload.get('enabled') is not (not enabled):
        raise ValueError('Refresh quiet settings')
    if enabled:
        # Keep unrelated changes, including feeder settings made while quiet mode was on.
        clean = re.sub(rb'(?m)^'+FLAG.encode()+rb'[a-f0-9]{64}\r?\n',b'',data)
        target = original if clean==change(original,PROFILE) else change(clean,desired)
        atomic(editor.folder / ('quiet-off-'+sha(data)+'.cfg'),data)
    else:
        edited = change(data,PROFILE)
        nl = b'\r\n' if b'\r\n' in data else b'\n'
        target = (FLAG+digest).encode()+nl+edited
        if not backup.exists():
            atomic(backup,data)
        if backup.is_symlink() or backup.read_bytes()!=data:
            raise ValueError('Quiet backup verification failed')
    if scan(target)[0]!=desired or active(editor.api)!=running:
        raise ValueError('U1 parameters changed')
    editor.require_safe()
    write_checked(path,target,data)
    if path.read_bytes()!=target:
        raise ValueError('U1 configuration verification failed')
    return dict(hash=sha(target))

"""Read-only local counters. No background polling or printer I/O in the SD loop."""
from pathlib import Path
from shutil import disk_usage


def resources():
    values = {}
    try:
        ticks = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        values['cpu'] = [sum(ticks), sum(ticks[3:5])]
    except (OSError, ValueError, IndexError):
        pass
    try:
        mem = {s.split(':')[0]: int(s.split()[1]) * 1024
               for s in Path('/proc/meminfo').read_text().splitlines()
               if s.startswith(('MemAvailable:', 'MemTotal:'))}
        values['ram'] = [mem['MemTotal'], mem['MemAvailable']]
    except (OSError, KeyError, ValueError, IndexError):
        pass
    return values


def snapshot(store):
    result = resources()
    try:
        disk = disk_usage(store.folder)
        result['disk'] = [disk.total, disk.free]
    except OSError:
        pass
    features = store.features
    result['services'] = features.state()
    packages = getattr(features,'packages',None)
    result['version'] = getattr(packages,'version','')
    try:
        status = store.api('/printer/objects/query?webhooks=state&print_stats=state&'
                           'u1_filament_profiles=capabilities,split_speed&'
                           'u1_dryer=available&u1_magnet_pause=available')['status']
        profiles = status.get('u1_filament_profiles') or {}
        result.update(klipper=status['webhooks']['state'], job=status['print_stats']['state'],
                      capabilities={k:bool((profiles.get('capabilities') or {}).get(k))
                                    for k in ('pressureAdvance','temperatures','motion')},
                      group=bool((profiles.get('split_speed') or {}).get('groupAvailable')),
                      dryer=bool((status.get('u1_dryer') or {}).get('available')),
                      magnets=bool((status.get('u1_magnet_pause') or {}).get('available')))
    except Exception:
        result['klipper'] = 'unavailable'
    return result

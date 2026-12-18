"""Only mount a compatible set of plugins. Never hot-reload printer code."""
import json
import logging
import sys
import threading
from pathlib import Path


class Packages:
    def __init__(self, files, release):
        self.plugins = files.parent.parent
        self.version = release['version']
        self.specs = {spec['id'].removeprefix('print-companion-'): spec for spec in release['modules']}
        self.lock = threading.Lock()
        self.startup = {}
        self.changed = set()
        self.issues = {}
        self.paths = []
        self.scan(initial=True)

    def inspect(self, key, initial):
        spec = self.specs[key]
        folder = self.plugins / spec['id'] / 'files'
        backend, meta = folder/'backend', folder/'module.json'
        try:
            if not meta.is_file():
                return ('failed' if folder.exists() else 'missing'), None
            if (meta.is_symlink() or backend.is_symlink() or not backend.is_dir()
                    or folder.resolve() != folder):
                return 'failed', None
            # Changes to a file or its enclosing directory invalidate the Python
            # import cache. New code may only become active on service restart.
            paths = [meta, backend]
            if key == 'runtime':
                paths.append(folder/'runtime/node')
                if paths[-1].is_symlink() or not paths[-1].is_file():
                    return 'failed', None
            stamp = tuple((s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
                          for s in (p.stat() for p in paths))
            if not initial and self.startup.get(key) == stamp and key not in self.changed:
                return None, stamp
            if stamp[0][2] > 4096:
                return 'failed', None
            module = json.loads(meta.read_text('utf8'))
            if module != dict(id=spec['id'], version=self.version):
                return 'incompatible', None
            if any(not (backend/name).is_file() or (backend/name).is_symlink()
                   for name in spec.get('backend', ())):
                return 'failed', None
            return None, stamp
        except (OSError, ValueError, RecursionError, RuntimeError):
            return 'failed', None

    def scan(self, initial=False, only=None):
        with self.lock:
            issues = dict(self.issues)
            names = set(self.specs) if only is None else {only}
            if names.intersection(('telegram', 'voice', 'runtime')):
                names.update(('telegram', 'voice', 'runtime'))
            for key, spec in self.specs.items():
                if key not in names or (not initial and not spec['optional']):
                    continue
                issue, stamp = self.inspect(key, initial)
                if issue and not spec['optional']:
                    message = 'Mixed Companion releases' if issue == 'incompatible' else 'Missing module or unexpected location'
                    raise RuntimeError(message + ': ' + spec['id'])
                if initial:
                    self.startup[key] = stamp
                elif self.startup.get(key) != stamp:
                    self.changed.add(key)
                if issue:
                    issues[key] = issue
                elif key in self.changed:
                    issues[key] = 'restart'
                else:
                    issues.pop(key, None)
            for key in ('telegram', 'voice'):
                if key in self.specs and 'runtime' in issues and key not in issues:
                    issues[key] = 'dependency'
            for key, spec in self.specs.items():
                if initial and key not in issues:
                    self.paths.append(str(self.plugins/spec['id']/'files/backend'))
                if key in issues and self.issues.get(key) != issues[key] and issues[key] != 'missing':
                    logging.warning('Companion module %s: %s', key, issues[key])
                if not initial and key in issues:
                    path = str(self.plugins/spec['id']/'files/backend')
                    if path in sys.path:
                        sys.path.remove(path)
            self.issues = issues


packages = None


def mount(files):
    global packages
    release = json.loads((files/'runtime.json').read_text('utf8'))
    code = files/'backend'
    if release['edition'] == 'bespok3d':
        packages = Packages(files, release)
    elif release['edition'] == 'standalone':
        packages = None
    else:
        raise ValueError('Unknown edition')
    sys.path[:0] = [str(code)] + (packages.paths if packages else [])
    return [spec['id'] for key, spec in packages.specs.items()
            if key not in packages.issues] if packages else []

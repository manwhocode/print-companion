"""The fixed service allow-list is generated from modules.json at build time."""
import json
from pathlib import Path
import sys


def mount(files):
    release = json.loads((files/'runtime.json').read_text('utf8'))
    code = files/'backend'
    paths = [str(code)]
    available = []
    if release['edition'] == 'bespok3d':
        plugins = files.parent.parent
        for spec in release['modules']:
            folder = plugins/spec['id']/'files'
            metadata = folder/'module.json'
            if not metadata.is_file() and spec['optional']:
                continue
            if (not metadata.is_file() or folder.resolve() != folder or
                    (folder/'backend').is_symlink() or not (folder/'backend').is_dir()):
                raise RuntimeError('Missing module or unexpected location: '+spec['id'])
            module = json.loads(metadata.read_text('utf8'))
            if module != dict(id=spec['id'], version=release['version']):
                raise RuntimeError('Mixed Companion releases: '+spec['id'])
            paths.append(str(folder/'backend'))
            available.append(spec['id'])
    elif release['edition'] != 'standalone':
        raise ValueError('Unknown edition')
    sys.path[:0] = paths
    return available

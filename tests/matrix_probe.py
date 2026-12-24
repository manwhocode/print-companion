"""Run a single set of extracted modules without sharing the import cache."""
from importlib import import_module
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch

files = Path(sys.argv[1])
keys = set(sys.argv[2:])
sys.path.insert(0,str(files/'backend'))
from pc_runtime import mount
mount(files)
from pc_features import Features, INTEGRATIONS
from pc_services import SERVICES
from pc_routes import GROUPS
from u1_data_store import DataStore

with tempfile.TemporaryDirectory() as tmp, patch('threading.Thread.start'), \
        patch('media.setup_socket'), patch('urllib.request.urlopen',side_effect=AssertionError), \
        patch('subprocess.Popen',side_effect=AssertionError):
    if 'camera' in keys:
        import u1_camera
        u1_camera.serve = Mock(return_value=True)
    store = DataStore(Mock(),tmp)
    features = store.features = Features(tmp,store).start()
    assert not features.failed, features.failed
    assert not store.failed_services, store.failed_services
    assert {key for key in (*INTEGRATIONS,*SERVICES) if features.enabled(key)} == keys, features.state()
    if 'telegram' in keys:
        assert features.bot and features.control_available
    if 'voice' in keys:
        assert features.announcements
    for name in GROUPS:
        key = name[3:-4]
        if key not in (*SERVICES,*INTEGRATIONS) or key in keys:
            assert callable(import_module(name).dispatch)

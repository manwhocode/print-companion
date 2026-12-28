"""Run in a fresh interpreter, with only the chosen managed packages on sys.path."""
from pathlib import Path
import sys
import json
import tempfile
from unittest.mock import patch, Mock

files = Path(sys.argv[1])
omitted = set(sys.argv[2:])
sys.path.insert(0, str(files/'backend'))
from pc_runtime import mount
mount(files)
from pc_features import Features
import media

with tempfile.TemporaryDirectory() as tmp, patch('threading.Thread.start'), \
        patch('media.setup_socket'), patch('urllib.request.urlopen', side_effect=AssertionError), \
        patch('subprocess.Popen', side_effect=AssertionError):
    if 'camera' not in omitted:
        import u1_camera
        u1_camera.serve = Mock(return_value=True)
    from u1_data_store import DataStore
    store = DataStore(Mock(), tmp)
    services = store.features = Features(tmp,store).start()
    for key in ('camera', 'telegram', 'voice', 'assistant', 'notifications'):
        expected = 'missing' if key in omitted else 'on'
        assert services.state()[key] == expected, (key, services.state(), omitted)
    if 'voice' not in omitted:
        from b3_workflows import prepare
        import voice
        with patch.object(voice, 'configure', return_value=17):
            assert media.settings(services, 'voice_public_state', {}, web_token='tab') == 17
        assert services.announcements is not None
    if 'assistant' not in omitted:
        with patch('advisor.ask', return_value={'answer':'demo'}):
            value = media.settings(services, 'advisor_ask', {'question':'demo'}, web_token='tab')
            assert value['answer'] == 'demo', value
    if 'camera' not in omitted:
        gallery = services.gallery
        gallery.camera.snapshot = Mock(return_value=b'\xff\xd8sample\xff\xd9')
        gallery.change('settings', {'finishPhoto': True})
        assert gallery.capture('finish', 'sample.gcode', staged=gallery.camera.snapshot())['id']
    if 'telegram' not in omitted:
        import telegram_ui, u1_telegram_menu
        from pc_node import NODE
        assert NODE.is_file()
        assert services.control_available
        cfg = services.telegram.config()
        actions = {cmd for _,cmd,_ in telegram_ui.main_actions(services.bot,cfg)}
        assert 'status' in actions and 'calibrations' in actions
        services.apply_switch({'before':services.state(), 'changes':{'calibration':False}})
        assert not services.bot.supports('calibrations') and not services.bot.supports('calibrate_selected',[1])
        assert services.bot.supports('drying') and services.bot.supports('record_maintenance')
        assert ('photo' in actions) == ('camera' not in omitted)
        assert ('live' in actions) == ('camera' not in omitted)
        cfg = media.settings(services, 'telegram_state', {}, web_token='tab')
        assert cfg['cameraAvailable'] == ('camera' not in omitted)
        assert 'botToken' not in cfg
    from u1_dryer_service import Dryer
    dryer = Dryer(lambda *_: {'status':{'u1_dryer':{'state':'idle'}}}, Path(tmp)/'dryer')
    assert dryer.state()['state'] == 'idle'

    if not omitted:
        with tempfile.TemporaryDirectory() as cold_dir, patch('threading.Thread.start') as starts:
            keys = ('camera','telegram','assistant','notifications','voice')
            switches = Path(cold_dir)/'modules.json'
            switches.write_text(json.dumps(keys), encoding='utf8')
            store2 = DataStore(Mock(), cold_dir)
            u1_camera.serve.reset_mock()
            cold = store2.features = Features(cold_dir, store2).start()
            assert starts.call_count == 0 and cold.gallery is cold.bot is cold.announcements is None
            def change(changes):
                cold.apply_switch({'before':cold.state(),'changes':changes})
            with patch('pc_features.atomic', side_effect=OSError('read-only')):
                try:
                    change({'telegram':True})
                except OSError:
                    pass
                else:
                    raise AssertionError('Expected settings save failure')
            assert not cold.telegram_ready.is_set() and cold.state()['telegram'] == 'off'
            initial_starts = starts.call_count
            change({'telegram':True})
            assert starts.call_count == initial_starts
            assert cold.bot.gallery is None and cold.telegram_ready.is_set() and not cold.photos_ready.is_set()
            change(dict.fromkeys(keys,True))
            assert cold.gallery and cold.bot.gallery is cold.gallery and cold.photos_ready.is_set()
            assert cold.announcements is not None and not cold.deferred and not cold.failed
            count = starts.call_count
            change(dict.fromkeys(keys,False))
            assert not cold.telegram_ready.is_set() and not cold.photos_ready.is_set()
            change(dict.fromkeys(keys,True))
            assert cold.telegram_ready.is_set() and cold.photos_ready.is_set()
            assert count > 0 and starts.call_count == count and u1_camera.serve.call_count == 1
            assert json.loads(switches.read_text('utf8')) == []

"""Use the packed code and a test database. Verify restart and queue isolation."""
import copy
import logging
import json
from pathlib import Path
import runpy
import sys
import tempfile
import time
import uuid

sys.path.insert(0, sys.argv[1])
from u1_data_store import DataStore, CONTROL, REQUESTS, RESULTS, KEYS, document, parse_document

fixtures = runpy.run_path("test-u1-data-store.py")
data = runpy.run_path("test-u1-partial-data.py")["data"]()
api = fixtures["Api"]()
baseline = {"fluidd": fixtures["sample_raw"](), "u1_addon_requests": {str(uuid.uuid4()): {"operation": "export"}}}
api.namespaces = copy.deepcopy(baseline)
assert REQUESTS == "b3_pc_requests" and RESULTS == "b3_pc_results"


def request(name, payload):
    ident = str(uuid.uuid4())
    api.namespaces[REQUESTS] = {ident: {"operation": name, "payload": payload, "expiresAt": time.time() + 30}}
    store.process_requests()
    result = api.namespaces[RESULTS][ident]
    assert not api.namespaces[REQUESTS]
    return result


with tempfile.TemporaryDirectory() as root:
    store = DataStore(api, root)
    store.recover()
    empty = parse_document(json.loads(store.current.read_text()))
    assert not empty["inventory"]["spools"] and empty["inventory"]["heads"] == [None] * 4
    assert api.namespaces["b3_print_companion"][CONTROL]["state"] == "ready"
    assert not store.journal.exists()
    assert request("export", {})["ok"]
    store = DataStore(api, root)
    store.recover()
    assert parse_document(json.loads(store.current.read_text())) == empty
    print("Clean first start, empty profile snapshot, export and restart OK")
    for mode in ("replace", "merge", "merge"):
        preview = request("preview", {"mode": mode, "document": document(data)})
        assert preview["ok"], preview
        result = request("import", {"previewId": preview["value"]["previewId"]})
        assert result["ok"], result
        store = DataStore(api, root)
        store.recover()
        restored = parse_document(json.loads(Path(root, "current.json").read_text()))
        assert len(restored["inventory"]["spools"]) == 1
        assert restored["usage"]["totals"] == {"spool": 250}
        assert restored["inventory"]["heads"] == ["spool", None, None, None]
    assert request("export", {})["ok"]
    from u1_feeder_settings import FeederSettings
    feed = runpy.run_path("test-u1-feeder-settings.py")
    cfg = Path(root,"printer.cfg")
    cfg.write_bytes(feed["SAMPLE"])
    store.feeder_settings = FeederSettings(feed["Api"](), Path(root,"feeder-settings"),cfg)
    state = request("feeder_state", {})["value"]
    assert state["canWrite"] and state["factoryPreload"] == 950
    plan = request("feeder_prepare",dict(hash=state["hash"],swap12=True,swap34=False,preloadLeft=1235,preloadRight=950))
    assert plan["ok"] and cfg.read_bytes() == feed["SAMPLE"]
    saved = request("feeder_apply", plan["value"])
    assert saved["ok"] and saved["value"]["pendingRestart"] and saved["value"]["preloadLeft"] == 1235
    assert request("feeder_restart_check", {"hash":saved["value"]["hash"]})["ok"]
    assert Path(root,"feeder-settings",saved["value"]["backup"]).read_bytes() == feed["SAMPLE"]
    logging.disable(logging.ERROR)
    for unsupported in ("ai_session", "advisor_ask", "voice_state", "feeder_apply", "telegram_control"):
        assert not request(unsupported, {})["ok"]
    for name in baseline:
        assert api.namespaces[name] == baseline[name]
    assert KEYS["inventory"] in api.namespaces["b3_print_companion"]
    print("Double merge, restart, four head assignments, balances and standalone isolation OK")

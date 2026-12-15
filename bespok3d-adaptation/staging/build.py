"""Assemble the local U1 experiment, using b3-builder and the verified beta.9 payload."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

from ui import cut, namespaces, write
import port_media

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / "outputs/b3-u1-078"
BUILDER = WORK / "b3-builder-6a3c75ed4c743dbb0277c2bdf3fcf2067534305f"
CHECKOUT = ROOT / "publication/voice-beta8-work"
RELEASE = ROOT / "publication/releases/v0.1.1-beta.9/u1-companion.tar.gz"
SHA = "3b923cb4133995b43cdaf0051c65cca5841cc67849e7be9547d38b21bb9e6a10"
PLUGIN = "print-companion"
VERSION = "0.1.35-pre"
SERVICE = PLUGIN + "-accounting"
DATA = "/userdata/bespok3d/var/lib/" + SERVICE
BACKEND = """spool-accounting u1_calibration_jobs u1_companion_info u1_data_store
u1_dryer u1_dryer_service u1_feeder_settings u1_filament_profiles u1_filament_unload
u1_log_lists u1_magnet_pause u1_magnet_service u1_maintenance u1_night_mode
u1_print_errors u1_recovery u1_scheduler u1_camera u1_camera_hook u1_camera_telegram
u1_telegram_control u1_telegram_menu u1_alexa u1_public_voice u1_voice_control""".split()
MODULES = ("u1_filament_profiles", "u1_dryer", "u1_magnet_pause", "u1_camera_hook")


def transform(name, text):
    text = namespaces(text).replace("/userdata/u1-addons/", DATA + "/")
    if name == "u1_filament_profiles":
        import boost_build
        import heat_build
        text = heat_build.apply(boost_build.apply(text))
    if name == "spool-accounting":
        text = cut(text, "        from u1_camera import", "        store = DataStore", """        try:
            from u1_camera import start_preview
            alerts = start_preview()
        except Exception:
            logging.warning('Media unavailable; accounting stays online')
            alerts = None
        try:
            import voice
            voice.start()
        except Exception:
            logging.warning('Voice unavailable; accounting stays online')
        try:
            import announcements
            announcements.start()
        except Exception:
            logging.warning('Announcements unavailable; accounting stays online')
""")
        text = text.replace("                    tick(usage)", """                    prior_errors = len(usage.get('errors', []))
                    tick(usage)""")
        text = text.replace("                        store.commit_usage(usage)", """                        store.commit_usage(usage)
                        if alerts:
                            try: alerts.observe(usage.get('errors', [])[prior_errors:])
                            except Exception: logging.warning('Print error alert unavailable')""")
        text = text.replace("/tmp/u1-spool-accounting.lock", DATA + "/accounting.lock")
        text = text.replace("/tmp/u1-filament-data.log", DATA + "/accounting.log")
    if name == "u1_companion_info":
        text = cut(text, "def info(force=False):", "def models(", f"""def info(force=False):
    return dict(installed='{VERSION} (Bespok3d · beta.9)', latest='{VERSION}', updateAvailable=False,
                checkFailed=False, checking=False, repository=REPO)

""")
        text = cut(text, "_cache={}", "def poll(", "_published_at = 0\n")
    if name == "u1_calibration_jobs":
        anchor = "                    if signature(status, slot) != capture"
        assert text.count(anchor) == 1
        text = text.replace(anchor, """                    row['filament'] = ' · '.join(str(spool.get(k)) for k in ('name','manufacturer','material','hex') if spool.get(k))
""" + anchor)
        text = text.replace("                    row['saved'] = 'K сохранён", """                    row['scope'] = 'spool' if individual else 'color'
                    row['saved'] = 'K сохранён""")
    if name == "u1_scheduler":
        anchor = '        checked=self.check(store,filename,mapping)'
        assert text.count(anchor) == 1
        text = text.replace('def check(self, store, filename, mapping):','def check(self, store, filename, mapping, ready=None):')
        text = text.replace(anchor, """        if 'ready' in payload:
            checked=self.check(store,filename,mapping,ready=payload['ready'])
        else:
            checked=self.check(store,filename,mapping)""")
        anchor = '        path,metadata,file_signature=self.file_info(filename)'
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor+"""
        if ready is not None:
            from ready_models import ready_hash
            if file_signature['sha256'] != ready_hash(ready) or mapping != [0,1,2,3]:
                raise ValueError('Файл или назначение головок изменились. Откройте калибровку заново.')""")
    if name == "u1_data_store":
        anchor = "        if operation in ('library', 'inventory'):"
        assert text.count(anchor) == 1
        text = text.replace(anchor, """        if operation == 'calibration_mode':
            self.require_idle(calibration=True)
            if self.calibration_jobs.active:
                raise ValueError('Выполняется калибровка.')
            if type(payload.get('individual')) is not bool:
                raise ValueError('Неверный режим калибровки.')
            if payload.get('revision') != current['inventory']['revision']:
                raise ValueError('Данные изменились. Откройте калибровку заново.')
            payload = {'value': {**current['inventory'], 'individualCalibration': payload['individual']}}
            operation = 'inventory'
""" + anchor)
        text = text.replace("        if operation == 'telegram_control':", """        if 'b3VoiceLink' in request:
            from voice import validate_link
            validate_link(request['b3VoiceLink'])
        if operation in ('flow_state','flow_save','flow_boost'):
            from flow_boost import handle
            return handle(self, operation, payload)
        if operation == 'tower_packs':
            from ready_models import packs
            return packs(self,payload)
        if operation == 'ready_model_find':
            from ready_models import find_ready
            return find_ready(self, payload)
        if operation in ('ironing_save', 'ready_model'):
            from ready_models import save_ironing, send
            return save_ironing(self,payload) if operation == 'ironing_save' else send(self,payload)
        if operation == 'telegram_control':""")
        text = cut(text, "        if operation in ('voice_state',", "        if operation == 'companion_info':", """        if operation == 'camera_session':
            from media import sessions
            return sessions.issue()
""")
        text = cut(text, "        if operation == 'ai_session':", "        if operation == 'dryer_notifications':")
        for flag in ("aiSessionVersion", "alexaBridgeVersion"):
            text = text.replace(f"'{flag}': 1, ", "")
    if name == "u1_feeder_settings":
        text = text.replace("class FeederSettings:", (HERE / "feeder_guard.py").read_text("utf-8") + "\nclass FeederSettings:")
        text = text.replace("self.config = Path(config).resolve(strict=True)", "self.config = Path(config)")
        text = text.replace("return {**disk, **active,", "return {**disk, **active, 'canWrite': writable(self.config),")
        text = text.replace("    def require_safe(self):", """    def require_safe(self):
        if not writable(self.config):
            raise PermissionError("printer.cfg is read-only for Print Companion")""")
        text = text.replace("atomic(self.config, target, stat.S_IMODE(self.config.stat().st_mode))",
                            "write_checked(self.config, target, data)")
    if name == "u1_camera":
        text = port_media.camera(text)
    if name == "u1_camera_hook":
        text = text.replace("127.0.0.1:8080/", "127.0.0.1:18786/")
    if name == "u1_camera_telegram":
        text = port_media.telegram(text)
    if name == "u1_telegram_control":
        text = port_media.controls(text)
    if name == "u1_telegram_menu":
        text = text.replace("from u1_ai.companion_tools", "from b3_workflows")
    if name == "u1_voice_control":
        text = text.replace("from u1_ai.companion_tools", "from b3_workflows")
    if name == "u1_public_voice":
        text = cut(text[:text.index("def supervise(")], "NODE =", "class NoRedirect")
        text = text.replace("import subprocess\n", "")
    if name == "u1_alexa":
        text = text.replace('>12000:', '>65536:')
    compile(text, name, "exec")
    return text


def manifest(files):
    places = [{"class": "web-location", "name": "print-companion.conf",
               "src": "files/location.conf.tmpl", "render": True}]
    write(files / "location.conf.tmpl", """location = /print-companion/camera/ {
    client_max_body_size 128k;
    client_body_buffer_size 128k;
    proxy_pass http://127.0.0.1:18786/;
    proxy_buffering off;
    proxy_read_timeout 35s;
    proxy_set_header Host $http_host;
    proxy_set_header X-Companion-Scheme $scheme;
    proxy_set_header X-U1-Camera-Hook "";
    proxy_set_header Authorization "";
    proxy_set_header X-Api-Key "";
    proxy_set_header Cookie "b3pc_media=$cookie_b3pc_media";
    add_header X-Content-Type-Options nosniff always;
}
location = /print-companion/local-ca.crt {
    if ($scheme != https) { return 404; }
    alias /userdata/print-companion-chat/ca.crt;
    disable_symlinks on;
    types { }
    default_type application/x-x509-ca-cert;
    add_header Cache-Control "no-store" always;
    add_header X-Content-Type-Options nosniff always;
}
location ^~ /print-companion/ {
    alias $BESPOK3D_PLUGINS/print-companion/files/ui/;
    index index.html;
    autoindex off;
    add_header Cache-Control "no-cache" always;
    add_header X-Content-Type-Options nosniff always;
}
""")
    (files / "klipper").mkdir()
    contract = json.loads((HERE.parent / "integration-contract.json").read_text("utf-8"))
    configs = {entry["module"]: entry["config"] for entry in contract["klipper"]}
    for name in MODULES:
        write(files / "klipper" / (name + ".cfg"), configs[name])
        places.extend([{"class": "klipper-config", "src": f"files/klipper/{name}.cfg"},
                       {"class": "klipper-extra", "src": f"files/backend/{name}.py"}])
    return {
        "name": PLUGIN, "title": "Print Companion", "version": VERSION,
        "author": "IVde", "publisher": "PLACEHOLDER", "category": "ui", "channel": "experiment",
        "description": "On-printer filament inventory, print status and maintenance for Snapmaker U1. For a clean test printer only. Remove standalone first.",
        "tagline": "Spools and print management for Snapmaker U1.",
        "printer_specific": True, "min_daemon_version": "0.16.0", "min_app_version": "0.7.8",
        "min_jinni_version": "0.3.0", "icon": "icon.png",
        "source": "https://github.com/manwhocode/print-companion",
        "license": "https://github.com/manwhocode/print-companion/blob/main/LICENSE",
        "attributions": "Print Companion by IVde. Built on Fluidd and Snapmaker Fluidd. See doc/LICENSE and files/licenses.",
        "provides": [{"service": PLUGIN, "exclusive": True}], "require": [], "conflicts": [],
        "requires": {"capabilities": ["snapmaker-u1"], "variables": []},
        "permissions": ["web-location", "klipper-config", "klipper-extra", "managed-service", "restart"],
        "install": {"place": places, "data": [SERVICE], "service": [{
            "name": SERVICE, "command": "/usr/bin/python3", "runas": "klipper",
            "args": ["-I", "-B", "$BESPOK3D_PLUGINS/print-companion/files/start.py"],
            "autostart": True
        }], "restart": ["klipper", "web"]},
        "endpoints": [{"label": "Print Companion", "path": "/print-companion/#/u1-filaments"}],
        "conflict_resolutions": [], "files": []
    }


def stage(plugin):
    files = plugin / "files"
    doc = plugin / "doc"
    doc.mkdir(parents=True)
    (files / "backend").mkdir(parents=True)
    if hashlib.sha256(RELEASE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected beta.9 payload")
    with tarfile.open(RELEASE) as tar:
        import notification_build
        notification_build.stage(files, RELEASE, tar, DATA)
        shutil.copyfile(HERE / 'announcements.py', files / 'backend/announcements.py')
        shutil.copyfile(HERE / 'flow_boost.py', files / 'backend/flow_boost.py')
        shutil.copyfile(HERE / 'ready_models.py', files / 'backend/ready_models.py')
        ready = WORK.parent / 'u1-calibration-test/ready-pack'
        catalog = json.loads((ready/'catalog.json').read_text())
        if sum(map(len,catalog.values())) != 668:
            raise ValueError('Run ready.cjs and ready_pack.py before packaging')
        (files / 'ready').mkdir()
        packs=json.loads((ready/'tower-packs.json').read_text())
        external={k for p in packs.values() for k in p['files']}
        assert len(packs)==7 and len(external)==48 and external.issubset(catalog)
        for filename in ['catalog.json','tower-packs.json']+[key+'.xz' for key in catalog if key not in external]:
            shutil.copyfile(ready/filename,files/'ready'/filename)
        port_media.stage_helpers(tar, files / "backend")
        catalog = "backend/u1_telegram_control_messages.json"
        (files / catalog).write_bytes((CHECKOUT / catalog).read_bytes())
        (files / "backend/u1_voice_messages.json").write_bytes(tar.extractfile("backend/u1_voice_messages.json").read())
        for name in BACKEND:
            path = "backend/" + name + ".py"
            if name in ("u1_data_store", "u1_filament_unload", "u1_feeder_settings",
                        "u1_camera_telegram", "u1_telegram_menu", "u1_telegram_control"):
                text = (CHECKOUT / path).read_text("utf-8")
            else:
                text = tar.extractfile(path).read().decode("utf-8")
            write(files / path, transform(name, text))
        for item in tar:
            if item.name in ("LICENSE", "NOTICE.md") or item.name.startswith("licenses/"):
                dest = (files if "/" in item.name else doc) / item.name
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(tar.extractfile(item).read())
    shutil.copyfile(HERE / "start.py", files / "start.py")
    for item in ("telegram_ui.py", "telegram_live.py", "live.cjs", "telegram-panel.jpg"):
        shutil.copyfile(HERE / item, files / "backend" / item)
    shutil.copyfile(HERE / "media.py", files / "backend/media.py")
    shutil.copyfile(HERE / "contract.py", files / "backend/contract.py")
    shutil.copyfile(HERE / "proposals.py", files / "backend/proposals.py")
    shutil.copyfile(HERE / "advisor.py", files / "backend/advisor.py")
    shutil.copyfile(HERE / "voice.py", files / "backend/voice.py")
    shutil.copyfile(HERE / "pair.py", files / "pair.py")
    shutil.copyfile(HERE / "codex_io.py", files / "codex_io.py")
    shutil.copyfile(HERE / "README.md", doc / "README.md")
    shutil.copyfile(CHECKOUT / "frontend/src/assets/u1-companion.png", doc / "icon.png")
    shutil.copytree(WORK / "ui-build/frontend/dist", files / "ui",
                    ignore=shutil.ignore_patterns("sw.js", "registerSW.js", "*.map"))
    html = files / "ui/index.html"
    write(html, html.read_text("utf-8").replace('<script id="vite-plugin-pwa:register-sw" src="./registerSW.js"></script>', ""))
    write(files / "ui/addon-status.json", json.dumps({"version": VERSION, "installMode": "bespok3d"}))
    obj = manifest(files)
    write(doc / "ATTRIBUTIONS.md", obj["attributions"] + "\n")
    write(plugin / "manifest.json", json.dumps(obj, indent=2) + "\n")


def local_archive(bundle):
    # b3-builder 0.2.0 uses path.relative in files[] on Windows, while
    # adm-zip emits POSIX members. Only normalize an unsigned local build.
    fixed = bundle.with_suffix(".tmp")
    with zipfile.ZipFile(bundle) as z, zipfile.ZipFile(fixed, "w") as out:
        names = z.namelist()
        if "manifest.json.sig" in names or len(names) != len(set(names)):
            raise ValueError("Expected an unsigned archive without duplicate members")
        manifest = json.loads(z.read("manifest.json"))
        declared = set()
        for item in manifest["files"]:
            name = item["path"] = item["path"].replace("\\", "/")
            if name in declared or not name.startswith(("files/", "doc/")) or ".." in name.split("/"):
                raise ValueError(name)
            if hashlib.sha256(z.read(name)).hexdigest() != item["sha256"]:
                raise ValueError(name)
            if name == "files/alexa/node":
                item["mode"] = "755"
            declared.add(name)
        if declared != set(names) - {"manifest.json"}:
            raise ValueError("Manifest does not cover the archive")
        for name in sorted(names):
            payload = (json.dumps(manifest, indent=2) + "\n").encode() if name == "manifest.json" else z.read(name)
            out.writestr(zipfile.ZipInfo(name), payload, compress_type=zipfile.ZIP_DEFLATED)
    fixed.replace(bundle)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        package = Path(tmp) / PLUGIN
        stage(package)
        out = Path(tmp) / "dist"
        env = {k: v for k, v in os.environ.items() if not k.startswith("B3D_")}
        subprocess.run(["node", str(BUILDER / "dist/cli/main.js"), "build", "--source", str(package),
                        "--release-kind", "prerelease", "--out", str(out),
                        "--atom-repo", "manwhocode/print-companion"], check=True, env=env)
        bundle, = out.rglob("*.b3")
        local_archive(bundle)
        shutil.copytree(out, WORK / "dist", dirs_exist_ok=True)
        print(bundle.name, hashlib.sha256(bundle.read_bytes()).hexdigest())

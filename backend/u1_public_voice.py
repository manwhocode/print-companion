"""Pair a printer with the public skill. Private skills use their existing configuration."""
import hashlib
import json
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from u1_recovery import atomic
from u1_voice_control import ROOT, read

PUBLIC_SKILL = 'amzn1.ask.skill.01548e4e-74bd-4bb6-96cd-3f3499e83757'
PUBLIC_BROKER = 'https://u1-companion-alexa.print-companion-u1.workers.dev'
NODE = '/userdata/u1-addons/alexa-bridge/runtime/node'
AGENT = Path(__file__).with_name('u1-public-voice-agent.cjs')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def broker_origin(value):
    if not isinstance(value, str):
        raise ValueError('Invalid Alexa service address')
    url = urlsplit(value)
    if not re.fullmatch(r'https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev', value) or url.netloc != url.hostname:
        raise ValueError('Invalid Alexa service address')
    return value


def broker_request(config, path, body=None):
    request = urllib.request.Request(
        broker_origin(config['broker']) + '/' + path,
        data=json.dumps(body or {}, allow_nan=False).encode(),
        headers={
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + config['key'],
            'User-Agent': 'Print-Companion-U1/1.0',
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=4) as response:
            data = json.loads(response.read(4097))
            if not isinstance(data, dict):
                raise ValueError('Invalid Alexa service response')
            return data
    except urllib.error.HTTPError as error:
        if error.code == 404 and path == 'status':
            try:
                status = json.loads(error.read(4097))
            except (OSError, ValueError):
                status = {}
            if status == {'state': 'disconnected'}:
                return status
        if error.code == 409:
            return {'state': 'conflict'}
        raise ValueError('Alexa service is unavailable') from None
    except (OSError, ValueError):
        raise ValueError('Alexa service is unavailable') from None


def public_state(value):
    now = time.time()
    return {
        'broker': value.get('broker', PUBLIC_BROKER),
        'enabled': value.get('enabled', False),
        'linked': bool(value.get('enabled') and value.get('userHash')),
        'revoking': value.get('revoking', False),
        'pending': bool(value.get('code') and value.get('expires', 0) > now),
        'code': value.get('code', '') if value.get('expires', 0) > now else '',
        'expires': value.get('expires', 0),
    }


def settings(action, payload, root=ROOT / 'public'):
    config_path = Path(root) / 'config.json'
    value = read(config_path, {})
    if action == 'voice_public_state':
        return public_state(value)
    if action == 'voice_public_start':
        if value.get('revoking') or value.get('userHash'):
            raise ValueError('Disconnect the existing Alexa link first')
        origin = broker_origin(payload.get('broker') or PUBLIC_BROKER)
        if value.get('key') and value.get('expires', 0) <= time.time():
            broker_request(value, 'disconnect')
            value = {}
        if value.get('key') and value.get('broker') != origin:
            raise ValueError('Disconnect the existing Alexa link first')
        if not value.get('key'):
            value = {
                'skillId': PUBLIC_SKILL,
                'broker': origin,
                'key': secrets.token_hex(32),
                'code': str(secrets.randbelow(90000000) + 10000000),
                'expires': time.time() + 300,
                'enabled': False,
            }
            # Keep credentials private and retry the same registration after a lost response.
            atomic(config_path, value)
        remote = broker_request(value, 'pair', {'code': value['code']})
        if remote.get('state') == 'conflict':
            raise ValueError('Disconnect the existing Alexa link first')
        expires = remote.get('expires')
        if type(expires) not in (int, float) or not time.time() * 1000 < expires <= (time.time() + 301) * 1000:
            raise ValueError('Alexa service is unavailable')
        value['expires'] = expires / 1000
        atomic(config_path, value)
        return public_state(value)
    if not value.get('key'):
        return public_state(value)
    if action == 'voice_public_disconnect':
        value.update(enabled=False, revoking=True, code='', expires=0, userHash='')
        atomic(config_path, value)
        remote = broker_request(value, 'disconnect')
        if remote.get('state') != 'disconnected':
            raise ValueError('Alexa service is unavailable')
        value = {'broker': value['broker']}
        atomic(config_path, value)
        return public_state(value)
    if value.get('revoking'):
        return public_state(value)
    remote = broker_request(value, 'status')
    if remote.get('state') == 'disconnected':
        value = {'broker': value['broker']}
        atomic(config_path, value)
        return public_state(value)
    if remote.get('state') == 'linked' and value.get('pendingOwner') == remote.get('owner'):
        # Approval may have succeeded before the printer received the response.
        user_hash = hashlib.sha256(value.pop('pendingOwner').encode()).hexdigest()
        value.update(enabled=True, userHash=user_hash, code='', expires=0)
        atomic(config_path, value)
        return public_state(value)
    verification = remote.get('verification') or ''
    owner = remote.get('owner') or ''
    approval_pending = remote.get('state') == 'approve' and re.fullmatch('[1-9][0-9]{3}', verification) and re.fullmatch('[0-9a-f]{64}', owner)
    if action == 'voice_public_approve':
        if not approval_pending or payload.get('verification') != verification:
            raise ValueError('The Alexa verification number changed or expired')
        value['pendingOwner'] = owner
        atomic(config_path, value)
        remote = broker_request(value, 'approve', {'owner': owner, 'verification': verification})
        if remote.get('state') != 'linked':
            raise ValueError('This Alexa account is already paired or the code expired')
        user_hash = hashlib.sha256(value.pop('pendingOwner').encode()).hexdigest()
        value.update(enabled=True, userHash=user_hash, code='', expires=0)
        atomic(config_path, value)
        return public_state(value)
    return {**public_state(value), 'verification': verification if approval_pending else ''}


def supervise(stop, root=ROOT / 'public'):
    """Run the outbound socket only when the owner has approved the connection."""
    process = None
    active_key = None
    config_path = Path(root) / 'config.json'
    try:
        while not stop.is_set():
            try:
                state = read(config_path, {})
                key = state.get('key') if state.get('enabled') and state.get('userHash') else None
                if process is not None and (key != active_key or process.poll() is not None):
                    stop_process(process)
                    process = None
                if key and process is None:
                    launch_config = {'broker': broker_origin(state['broker']), 'key': key}
                    process = subprocess.Popen(
                        [NODE, '--max-old-space-size=24', '--max-semi-space-size=2', str(AGENT)],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, text=True, encoding='utf-8',
                    )
                    process.stdin.write(json.dumps(launch_config))
                    process.stdin.close()
                    active_key = key
            except (OSError, ValueError, KeyError):
                stop.wait(10)
            stop.wait(1)
    finally:
        if process is not None:
            stop_process(process)


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

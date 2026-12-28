"""Job identity helpers and the stock U1 start, pause, resume and cancel transports."""
import asyncio
import hashlib
import json
import math


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def numeric(value, low=0, high=1e12):
    return type(value) in (float,int) and math.isfinite(value) and low <= value <= high

def cover_connected(status):
    return (status.get('purifier') or {}).get('power_detected') is True


def print_materials(status, metadata):
    # Only consumed slots matter. See Snapmaker U1 FAQ, supported filaments.
    weights = metadata.get('filament_weight') or metadata.get('filament_weights')
    lengths = metadata.get('filament_used_mm')
    if not isinstance(weights, list) or not 1 <= len(weights) <= 4 or any(not numeric(v) for v in weights):
        raise ValueError('Не определён расход до четырёх филаментов.')
    if not isinstance(lengths, list) or len(lengths) != len(weights) or any(not numeric(v) for v in lengths):
        raise ValueError('Не определены длины филаментов.')
    used = [i for i, grams in enumerate(weights) if grams or lengths[i]]
    if not used or any(weights[i] <= 0 for i in used):
        raise ValueError('Не определена масса используемого филамента.')
    types = (metadata.get('filament_type') or '').rstrip('; ').split(';')
    if not cover_connected(status):
        if len(types) != len(weights):
            raise ValueError('Подключение верхнего кожуха не подтверждено.')
        for slot in used:
            material = types[slot].strip().upper()
            if material not in ('PLA', 'PETG', 'TPU', 'PVA', 'PCTG'):
                raise ValueError('T%d · %s · Подключение верхнего кожуха не подтверждено.' % (slot+1, material[:32] or '?'))
    return weights, types, used


def websocket_client():
    # Probe in the service interpreter, not Moonraker's environment.
    try:
        from tornado.websocket import websocket_connect
    except (ImportError, OSError) as exc:
        raise RuntimeError('Companion requires Tornado for WebSocket connections') from exc
    return websocket_connect


async def _native_start(filename, options):
    websocket_connect = websocket_client()
    socket = await websocket_connect('ws://127.0.0.1:7125/websocket',connect_timeout=8,max_message_size=4*1024*1024)
    try:
        await socket.write_message(json.dumps({'jsonrpc':'2.0','id':1,'method':'server.files.start_local_print','params':{'path':filename,'options':options}}))
        while True:
            raw = await asyncio.wait_for(socket.read_message(),30)
            if raw is None: raise RuntimeError('Связь потеряна после запроса запуска. Автоматического повтора не будет.')
            response = json.loads(raw)
            if response.get('id') != 1: continue
            if 'error' in response: raise RuntimeError(str(response['error']))
            result = response.get('result',{})
            if not isinstance(result,dict) or result.get('state') != 'success': raise RuntimeError(str(result))
            return result
    finally: socket.close()

def native_start(filename, options):
    return asyncio.run(_native_start(filename,options))


def native_pause_action(action):
    import urllib.request
    if action not in ('pause', 'resume', 'cancel'):
        raise ValueError('Недопустимая команда паузы.')
    request = urllib.request.Request('http://127.0.0.1:7125/printer/print/' + action, method='POST')
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)['result']

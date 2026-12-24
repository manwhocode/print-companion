"""Local Moonraker HTTP transport. All paths are supplied by service code."""
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = 'http://127.0.0.1:7125'


def api(path, payload=None, method=None, timeout=4):
    data = None if payload is None else json.dumps(payload, allow_nan=False).encode()
    request = urllib.request.Request(BASE + path, data=data, headers={'Content-Type': 'application/json'}, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)['result']


def get_item(key, default=None):
    try:
        return api('/server/database/item?' + urllib.parse.urlencode({'namespace': 'b3_print_companion', 'key': key}))['value']
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        error.close()
        return default

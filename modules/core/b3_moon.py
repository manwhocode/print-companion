import json, time, urllib.request, urllib.parse, urllib.error, uuid

class Moonraker:
    def api(self, path, payload=None, timeout=8):
        # Only internal application code supplies routes. No model-provided URLs.
        req = urllib.request.Request('http://127.0.0.1:7125' + path,
                                     data=None if payload is None else json.dumps(payload, allow_nan=False).encode(),
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as stream:
            return json.load(stream)['result']

    def item(self, key, default=None):
        try:
            return self.api('/server/database/item?' + urllib.parse.urlencode({'namespace': 'b3_print_companion', 'key': key}))['value']
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return default
            raise

    def relay(self, operation, payload, request_id=None, timeout=30, expires_at=None):
        request_id = request_id or str(uuid.uuid4())
        import direct_api
        if direct_api.dispatch.store is not None:
            return direct_api.relay(operation, payload, request_id, timeout, expires_at, getattr(self, 'ident', None))
        # Standalone tools run outside the accounting process.
        value = {'operation': operation, 'payload': payload}
        if expires_at is not None:
            value['expiresAt'] = expires_at
        self.api('/server/database/item', {'namespace': 'b3_pc_requests', 'key': request_id,
                                         'value': value})
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                result = self.api('/server/database/item?' + urllib.parse.urlencode({'namespace': 'b3_pc_results', 'key': request_id}))['value']
                if not result.get('ok'):
                    raise ValueError(result.get('error') or 'Команда не выполнена.')
                return result.get('value')
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
            time.sleep(.3)
        raise TimeoutError('Нет подтверждённого результата. Проверьте принтер; повтор команды запрещён.')

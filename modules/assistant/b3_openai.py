"""Fixed-origin Responses API transport. No secret-bearing redirects or automatic retries."""
import json
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class OpenAIError(Exception):
    pass


def api_error(error):
    # Inspect only fixed machine-readable codes; never echo the response body.
    if error.code == 429:
        code = ''
        try:
            body = error.read(65537)
            if len(body) <= 65536:
                value = json.loads(body).get('error', {})
                code = value.get('code') or value.get('type')
        except Exception:
            pass
        if code in ('insufficient_quota', 'billing_hard_limit_reached', 'billing_not_active'):
            return 'OpenAI API: нет доступной квоты или достигнут лимит оплаты. Проверьте баланс и лимиты API-проекта в OpenAI Platform. Повтор позже сам по себе это не исправит.'
        if code == 'rate_limit_exceeded':
            return 'OpenAI временно ограничил частоту запросов. Подождите и повторите вручную. Автоматического повтора нет.'
        return 'OpenAI вернул HTTP 429. Причина не уточнена: проверьте квоту API и ограничения частоты запросов в OpenAI Platform.'
    return {401: 'OpenAI отклонил API-ключ.', 403: 'Модель или проект недоступны.',
            400: 'OpenAI отклонил параметры запроса. Проверьте поддержку выбранной модели.'}.get(error.code, 'OpenAI вернул HTTP ' + str(error.code))


class OpenAIClient:
    def __init__(self, key, opener=None):
        self.key = key
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def request(self, path, payload=None):
        if path not in ('responses', 'models'):
            raise ValueError('Неизвестный метод OpenAI.')
        raw = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        if raw is not None and len(raw) > 1024 * 1024:
            raise OpenAIError('Контекст запроса слишком большой. Начните новый диалог или уменьшите его объём.')
        req = urllib.request.Request('https://api.openai.com/v1/' + path, data=raw,
                                     headers={'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        try:
            with self.opener.open(req, timeout=20) as response:
                data = response.read(256 * 1024 + 1)
                if len(data) > 256 * 1024:
                    raise OpenAIError('Ответ OpenAI слишком большой.')
                return json.loads(data)
        except urllib.error.HTTPError as error:
            # Never echo server bodies, request headers or keys into browser/logs.
            raise OpenAIError(api_error(error)) from None
        except (TimeoutError, urllib.error.URLError):
            raise OpenAIError('Нет подтверждённого ответа OpenAI. Автоматического повтора нет.') from None

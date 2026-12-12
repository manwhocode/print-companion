"""Alexa-hosted relay for a public broker or an existing personal skill."""
import hashlib,hmac,json,os,re,unicodedata,urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MESSAGES=json.loads(Path(__file__).with_name('voice_messages.json').read_text(encoding='utf-8'))
LEGACY_EN_HELP = (
    'Say printer status, time remaining, pause print, resume print, repeat last print, cancel print, '
    'pause and lower bed, or enable night mode.'
)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

PUBLIC_TEXT = {
    'en': {
        'pair': 'Open Alexa voice control in Print Companion. Get a code, then say link printer with code and read the eight digits.',
        'approve': 'The verification number is {number}. Compare it with the number in Print Companion and approve the connection there.',
        'badcode': 'That code is unavailable. Check the code in Print Companion or generate a new one.',
        'linked': 'A printer is already paired. To change it, disconnect the current printer in Print Companion first.',
    },
    'de': {
        'pair': 'Öffne in Print Companion die Alexa-Sprachsteuerung. Hol dir einen Code und sage Drucker verbinden mit, gefolgt von den acht Ziffern.',
        'approve': 'Die Bestätigungsnummer lautet {number}. Vergleiche sie mit der Nummer in Print Companion und bestätige dort die Verbindung.',
        'badcode': 'Der Code ist ungültig. Prüfe den Code in Print Companion oder erstelle einen neuen.',
        'linked': 'Ein Drucker ist bereits verbunden. Trenne ihn zuerst in Print Companion, um den Drucker zu wechseln.',
    },
}


def public_response(cfg, raw, language, failure):
    endpoint = cfg['broker']
    token = os.environ.get('U1_ALEXA_BROKER_TOKEN') or cfg.get('brokerToken', '')
    if not re.fullmatch(r'https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev', endpoint) or not re.fullmatch('[0-9a-f]{64}', token):
        raise ValueError('invalid_broker')
    request = urllib.request.Request(endpoint + '/alexa', data=raw, headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token,
        'User-Agent': 'Print-Companion-Alexa/1.0',
    })
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=6) as response:
        result = json.loads(response.read(65537))
    if result.get('version') == '1.0' and isinstance(result.get('response'), dict):
        return result
    state = result.get('state')
    if state == 'disconnected':
        return {'version': '1.0', 'response': {}}
    text = PUBLIC_TEXT.get(language, PUBLIC_TEXT['en']).get(state, failure)
    if state == 'approve':
        verification = result.get('verification', '')
        if not re.fullmatch('[1-9][0-9]{3}', verification):
            raise ValueError('invalid_verification')
        text = text.format(number=' '.join(verification))
    return {'version': '1.0', 'response': {'outputSpeech': {'type': 'PlainText', 'text': text}, 'shouldEndSession': state != 'pair'}}


def lambda_handler(event,context):
    language=event.get('request',{}).get('locale','').split('-')[0].lower()
    text=MESSAGES.get(language,MESSAGES['en'])
    failure=text['failure']
    try:
        public_config = Path(__file__).with_name('public_config.json')
        config_path = public_config if public_config.is_file() else Path(__file__).with_name('config.json')
        cfg=json.loads(config_path.read_text(encoding='utf-8'))
        application=event.get('context',{}).get('System',{}).get('application',{}).get('applicationId')
        if not cfg.get('skillId') or application!=cfg['skillId'] or not event.get('request',{}).get('requestId'):raise ValueError('wrong_skill')
        public = bool(cfg.get('broker'))
        if not public and not cfg.get('url') and not cfg.get('key'):
            return {'version':'1.0','response':{'outputSpeech':{'type':'PlainText','text':text['setup']},'shouldEndSession':True}}
        # Send only routing/intent data, never Alexa API tokens or session attributes.
        system=event.get('context',{}).get('System',{});session=event.get('session',{});request=event.get('request',{})
        allowed={k:request[k] for k in ('type','requestId','timestamp','locale') if k in request}
        if 'intent' in request:
            intent=request['intent'];allowed['intent']={'name':intent.get('name'),'slots':{k:{'value':v.get('value','')} for k,v in intent.get('slots',{}).items() if k in ('code','minutes','model','layer','head','percent','material')}}
            if public and intent.get('name') == 'LinkPrinterIntent':
                code=allowed['intent']['slots'].get('code',{}).get('value','')
                code=re.sub(r'\s+', '', str(code))
                if re.fullmatch(r'\d{8}', code):
                    allowed['intent']['slots']['code']={'value': ''.join(str(unicodedata.decimal(c)) for c in code)}
        minimal={'context':{'System':{'application':{'applicationId':application},'user':{'userId':system.get('user',{}).get('userId','')}}},
                 'session':{'sessionId':session.get('sessionId',''),'application':{'applicationId':session.get('application',{}).get('applicationId',application)}},'request':allowed}
        raw=json.dumps(minimal,separators=(',',':')).encode()
        if len(raw)>65536:raise ValueError('request_too_large')
        if public:
            return public_response(cfg, raw, language, failure)
        url=urlsplit(cfg['url'])
        if url.scheme!='https' or not url.hostname or url.username or url.password or url.path!='/u1-alexa/skill' or url.query or url.fragment:raise ValueError('invalid_endpoint')
        if not isinstance(cfg.get('key'),str) or len(cfg['key'])!=64:raise ValueError('invalid_key')
        signature=hmac.new(cfg['key'].encode(),raw,hashlib.sha256).hexdigest()
        req=urllib.request.Request(cfg['url'],data=raw,headers={'Content-Type':'application/json','X-U1-Voice-Signature':signature})
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=6) as response:result=json.loads(response.read(65537))
        if result.get('version')!='1.0' or not isinstance(result.get('response'),dict):raise ValueError('invalid_response')
        # Older printer releases return their original help text after authorization.
        if language == 'en' and allowed.get('intent', {}).get('name') == 'AMAZON.HelpIntent':
            speech = result['response'].get('outputSpeech', {})
            if isinstance(speech, dict) and speech.get('text') == LEGACY_EN_HELP:
                speech['text'] = text['help']
        return result
    except Exception:
        # Never log the envelope, HMAC key, pairing code or Amazon identifiers.
        return {'version':'1.0','response':{'outputSpeech':{'type':'PlainText','text':failure},'shouldEndSession':True}}

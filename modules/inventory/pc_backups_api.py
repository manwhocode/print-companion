import copy
import json
import re
import time
import uuid
from u1_data_store import (
    KEYS,
    MAINTENANCE,
    SCOPES,
    SELECTION_FORMAT,
    UUID,
    VERSION,
    canonical,
    digest,
    document,
    merge_data,
    merge_maintenance,
    parse_document,
    partial_target,
    selected_data,
    state_from_raw,
    summary,
    validate_data
)


def dispatch(self, ident, operation, payload):
    if operation == 'backups':
        backups = sorted((path for path in self.folder.glob('*.json') if path.name not in ('current.json', 'transaction.json', 'modules.json') and '-preview-' not in path.name), reverse=True)
        return {'backups': [path.name for path in backups[:100]], 'current': self.current.exists()}
    if operation == 'load_backup':
        name = payload.get('name')
        if name != 'current.json' and not re.fullmatch(r'\d{8}T\d{6}-(?:before-change|export)-[0-9a-f]{8}\.json', str(name)):
            raise ValueError('Некорректное имя резервной копии.')
        value = json.loads((self.folder / name).read_text())
        return {'document': document(parse_document(value))}
    current_raw = self.raw()
    current = state_from_raw(current_raw)
    if operation == 'export':
        name = self.snapshot(current, 'export')
        scope=payload.get('scope','full')
        return {'document': document(current,scope), 'filename': name if scope=='full' else scope+'-'+name, 'summary': summary(selected_data(current,scope))}
    if operation == 'preview':
        source_document=payload.get('document')
        imported = parse_document(source_document)
        scope=payload.get('scope','full')
        if scope not in SCOPES:raise ValueError('Выберите раздел импорта.')
        if scope=='full' and source_document.get('format')==SELECTION_FORMAT:scope=source_document['scope']
        mode = payload.get('mode')
        if mode not in ('replace', 'merge'):
            raise ValueError('Выберите восстановление или объединение.')
        target, conflicts = (partial_target(current,imported,scope,mode) if scope!='full' else (merge_data(current, imported) if mode == 'merge' else (imported, 0)))
        if MAINTENANCE in current_raw:
            target['maintenance'] = merge_maintenance(current_raw[MAINTENANCE], target['maintenance']) if 'maintenance' in target else copy.deepcopy(current_raw[MAINTENANCE])
        preview_id = str(uuid.uuid4())
        preview = {'version': VERSION, 'createdAt': time.time(), 'sourceHash': digest(current), 'mode': mode, 'scope':scope, 'data': target}
        self.write_file(self.folder / (preview_id + '-preview-data.json'), preview)
        return {'previewId': preview_id, 'mode': mode, 'scope':scope, 'before': summary(current), 'after': summary(target), 'conflicts': conflicts}
    if operation == 'import':
        self.require_idle()
        preview_id = payload.get('previewId', '')
        if not UUID.fullmatch(preview_id):
            raise ValueError('Неверный предварительный просмотр.')
        preview = json.loads((self.folder / (preview_id + '-preview-data.json')).read_text())
        if time.time() - preview['createdAt'] > 1800 or digest(current) != preview['sourceHash']:
            raise ValueError('Данные изменились. Повторите предварительный просмотр.')
        if current_raw.get(KEYS['usage'], {}).get('tracked'):
            raise ValueError('Дождитесь завершения обработки расхода текущей печати.')
        target = validate_data(preview['data'])
        if preview.get('scope','full')!='full':
            after=copy.deepcopy(current_raw)
            for section in ('library','inventory'):
                if canonical(target[section])!=canonical(current[section]):
                    target[section]['revision']=str(uuid.uuid4());after[KEYS[section]]=target[section]
            self.require_idle()
            return self.commit(after,ident,{'summary':summary(target),'scope':preview['scope']},digest(current))
        target['library']['revision'] = str(uuid.uuid4())
        target['inventory']['revision'] = str(uuid.uuid4())
        after = {KEYS[key]: target[key] for key in KEYS}
        if 'maintenance' in target or MAINTENANCE in current_raw:
            after[MAINTENANCE] = merge_maintenance(current_raw.get(MAINTENANCE), target['maintenance']) if 'maintenance' in target else copy.deepcopy(current_raw[MAINTENANCE])
        after[KEYS['usage']] = {**target['usage'], 'tracked': None, 'active': None, 'checkedAt': time.time()}
        after.update({'u1_spool_review_' + key: value for key, value in target['reviews'].items()})
        self.require_idle()
        return self.commit(after, ident, {'summary': summary(target)}, digest(current))
    raise ValueError('Unknown operation')

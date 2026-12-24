from pc_services import calibrating
import copy
import uuid
from u1_data_store import (
    KEYS,
    calibration,
    digest,
    state_from_raw,
    validate_data
)


def dispatch(self, ident, operation, payload):
    if operation == 'snapmaker_catalog':
        from pc_snapmaker_catalog import Catalog
        if not hasattr(self, 'snapmaker_catalog'):
            self.snapmaker_catalog = Catalog(self.folder)
        return self.snapmaker_catalog.request(payload)
    current_raw = self.raw()
    current = state_from_raw(current_raw)
    if operation == 'calibration_mode':
        self.require_idle(calibration=True)
        if calibrating(self):
            raise ValueError('Выполняется калибровка.')
        if type(payload.get('individual')) is not bool:
            raise ValueError('Неверный режим калибровки.')
        if payload.get('revision') != current['inventory']['revision']:
            raise ValueError('Данные изменились. Откройте калибровку заново.')
        payload = {'value': {**current['inventory'], 'individualCalibration': payload['individual']}}
        operation = 'inventory'
    if operation in ('library', 'inventory'):
        incoming = copy.deepcopy(payload.get('value'))
        if not isinstance(incoming, dict) or incoming.get('revision') != current[operation]['revision']:
            raise ValueError('Данные изменились на другом устройстве. Обновите список.')
        incoming['revision'] = str(uuid.uuid4())
        current[operation] = incoming
        validate_data(current)
        after = copy.deepcopy(current_raw)
        after[KEYS[operation]] = incoming
        return self.commit(after, ident, {'value': incoming}, digest(state_from_raw(current_raw)))
    if operation == 'calibration':
        self.require_idle(calibration=True)
        if payload.get('libraryRevision') != current['library']['revision'] or payload.get('inventoryRevision') != current['inventory']['revision']:
            raise ValueError('Данные изменились. Откройте калибровку заново.')
        individual = payload.get('individual')
        if type(individual) is not bool or payload.get('kind') not in ('spool', 'color'):
            raise ValueError('Неверный режим калибровки.')
        kind = payload['kind']
        if kind == 'spool':
            spool = next((item for item in current['inventory']['spools'] if item['id'] == payload.get('id')), None)
            if spool is None:
                raise ValueError('Катушка не найдена.')
            record = spool if individual else next((item for item in current['library']['entries'] if item['id'] == spool['colorId']), None)
        else:
            record = next((item for item in current['library']['entries'] if item['id'] == payload.get('id')), None)
        if record is None:
            raise ValueError('Общий филамент отсутствует в библиотеке. Восстановите его или выберите другую основу катушки.')
        value = copy.deepcopy(payload.get('value'))
        if value is None:
            record.pop('calibration', None)
        else:
            calibration(value)
            record['calibration'] = value
        current['inventory']['individualCalibration'] = individual
        current['inventory']['revision'] = str(uuid.uuid4())
        if kind == 'color' or not individual:
            current['library']['revision'] = str(uuid.uuid4())
        validate_data(current)
        after = copy.deepcopy(current_raw)
        after[KEYS['library']] = current['library']
        after[KEYS['inventory']] = current['inventory']
        self.require_idle(calibration=True)
        return self.commit(after, ident, {'source': 'spool' if kind == 'spool' and individual else 'color'}, digest(state_from_raw(current_raw)))
    if operation == 'review':
        job_id = payload.get('id')
        record = next((item for item in current['usage']['records'] if item['id'] == job_id), None)
        decision = payload.get('value')
        if not isinstance(decision, dict) or not record or record['state'] != 'review' or decision.get('time') != record['time'] or len(decision.get('grams', [])) != len(record['rows']):
            raise ValueError('Запись расхода изменилась. Обновите журнал.')
        current['reviews'][job_id] = decision
        validate_data(current)
        after = copy.deepcopy(current_raw)
        after['u1_spool_review_' + job_id] = decision
        return self.commit(after, ident, expected=digest(state_from_raw(current_raw)))
    raise ValueError('Unknown operation')

"""Restricted U1 feeder configuration editor. Never restarts Klipper itself."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
import uuid

SECTIONS = ('filament_feed left', 'filament_feed right', 'gcode_macro _FILAMENT_FEED_VARIABLE')
PRELOAD = 'preload_length'
PRELOAD_FIELDS = {'preloadLeft': SECTIONS[0], 'preloadRight': SECTIONS[1]}
# Snapmaker U1 filament_feed.py and the shipped printer.cfg.
PRELOAD_MIN, PRELOAD_MAX, PRELOAD_FACTORY = 600, 1500, 950
KEYS = {section: ('filament_ch_1', 'filament_ch_2', PRELOAD) for section in SECTIONS[:2]}
KEYS[SECTIONS[2]] = ('variable_module_sequence', 'variable_channel_sequence')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def entries(data):
    source = data.decode('utf-8-sig')
    headers = list(re.finditer(r'^\s*\[([^\]\r\n]+)\][ \t]*(?:[#;][^\r\n]*)?\r?$', source, re.M))
    found = {}
    for section in SECTIONS:
        matches = [(i, m) for i, m in enumerate(headers) if m.group(1).strip() == section]
        if len(matches) != 1:
            raise ValueError('Ожидается ровно один раздел [' + section + '] в printer.cfg.')
        i, match = matches[0]
        end = headers[i + 1].start() if i + 1 < len(headers) else len(source)
        block = source[match.end():end]
        for key in KEYS[section]:
            rows = list(re.finditer(r'^([ \t]*' + re.escape(key) + r'[ \t]*:[ \t]*)([^#;\r\n]*)([^\r\n]*)\r?$', block, re.M))
            if not rows and key == PRELOAD:
                continue
            if len(rows) != 1:
                raise ValueError('Неоднозначное поле ' + key + ' в [' + section + '].')
            row = rows[0]
            raw = row.group(2).rstrip()
            found[(section, key)] = (raw, match.end() + row.start(2), match.end() + row.start(2) + len(raw))
    return source, found


def preload_value(value):
    if type(value) not in (int, float) or not PRELOAD_MIN <= value <= PRELOAD_MAX:
        raise ValueError(f'Длина предварительной подачи должна быть от {PRELOAD_MIN} до {PRELOAD_MAX} мм.')
    return value


def inspect(data):
    _, found = entries(data)
    value = lambda section, key: found[(section, key)][0]
    try:
        modules = ast.literal_eval(value(SECTIONS[2], 'variable_module_sequence'))
        sequence = ast.literal_eval(value(SECTIONS[2], 'variable_channel_sequence'))
        left = tuple(int(value(SECTIONS[0], key)) for key in ('filament_ch_1', 'filament_ch_2'))
        right = tuple(int(value(SECTIONS[1], key)) for key in ('filament_ch_1', 'filament_ch_2'))
    except (ValueError, SyntaxError, TypeError) as error:
        raise ValueError('Неверный формат схемы податчиков.') from error
    if tuple(modules) != ('left', 'left', 'right', 'right') or left not in ((1, 0), (0, 1)) or right not in ((2, 3), (3, 2)):
        raise ValueError('Обнаружена неподдерживаемая схема U1. Автоматическая запись остановлена.')
    expected = left + ((0, 1) if right == (2, 3) else (1, 0))
    if tuple(sequence) != expected or any(type(x) is not int for x in sequence):
        raise ValueError('filament_ch и variable_channel_sequence не согласованы. Запись остановлена.')
    preload = {}
    for field, section in PRELOAD_FIELDS.items():
        entry = found.get((section, PRELOAD))
        preload[field] = preload_value(float(entry[0])) if entry else None
    return {'swap12': left == (0, 1), 'swap34': right == (3, 2), **preload, 'hash': sha(data)}

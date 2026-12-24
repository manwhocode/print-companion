const labels = {
  ru: {
    one:'Одна головка',auto:'Авто · до 4',stock:'По файлу',live:'Подача',saved:'Разница ≈',projected:'за всю печать ≈',
    hint:'Выберите головки с проверенными профилями. При каждой смене инструмента действует его лимит. Остальные печатают по файлу.',
    confirm:'Проверил выбранные катушки, сопла и температуры. Включить для этой печати.',
    notInFile:'Нет подходящего профиля в файле',low:'Лимит катушки не выше лимита файла',
    material:'Проверьте назначение, материал и цвет катушки',temp:'Буст снят или недоступен. Проверьте температуру сопла.',
    last:'Последнее задание с бустом',estimate:'Подача рассчитана по скорости экструдера. Разница времени оценочная, без разгона. Прогноз предполагает тот же темп до конца.',
    diag:'Диагностика',ram:'Оперативная память',disk:'Хранилище',free:'свободно',read:'Только чтение',core:'Службы',err:'Нет ответа',
    feed:'Податчики и тихое движение',available:'Доступно',dryer:'Сушка',magnets:'Паузы для магнитов'
  },
  en: {
    one:'Single head',auto:'Auto · up to 4',stock:'File speed',live:'Flow',saved:'Difference ≈',projected:'projected total ≈',
    hint:'Choose heads with verified profiles. Tool changes select the corresponding limit. Other heads keep file speed.',
    confirm:'I checked these spools, nozzles and temperatures. Enable for this print.',
    notInFile:'No compatible profile in file',low:'Spool limit at or below file limit',
    material:'Check spool assignment, material and colour',temp:'Boost off or unavailable. Check nozzle temperature.',
    last:'Last boosted job',estimate:'Flow is calculated from extruder velocity. Times exclude acceleration. Projection assumes the current pace continues.',
    diag:'Diagnostics',ram:'Memory',disk:'Storage',free:'free',read:'Read only',core:'Services',err:'No response',
    feed:'Feeders and quiet motion',available:'Available',dryer:'Drying',magnets:'Magnet pauses'
  },
  de: {
    one:'Ein Kopf',auto:'Auto · bis zu 4',stock:'Dateivorgabe',live:'Volumenstrom',saved:'Differenz ≈',projected:'insgesamt ≈',
    hint:'Köpfe mit geprüften Profilen wählen. Beim Wechsel gilt der Grenzwert des jeweiligen Kopfes. Andere Köpfe folgen der Datei.',
    confirm:'Spulen, Düsen und Temperaturen geprüft. Für diesen Druck aktivieren.',
    notInFile:'Kein passendes Profil in der Datei',low:'Spulenlimit nicht höher als Dateilimit',
    material:'Zuordnung, Material und Farbe prüfen',temp:'Boost aus oder nicht verfügbar. Düsentemperatur prüfen.',
    last:'Letzter Druck mit Boost',estimate:'Volumenstrom aus der Extrudergeschwindigkeit. Schätzung ohne Beschleunigung bei gleichbleibendem Drucktempo.',
    diag:'Diagnose',ram:'Arbeitsspeicher',disk:'Speicher',free:'frei',read:'Nur Lesen',core:'Dienste',err:'Keine Antwort',
    feed:'Filamentzufuhr und leise Bewegung',available:'Verfügbar',dryer:'Trocknung',magnets:'Magnetpausen'
  }
}
export const plus = (locale: string) => labels[locale.split('-')[0] as keyof typeof labels] || labels.en

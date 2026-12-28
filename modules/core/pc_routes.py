"""Only the explicit operation names below can load feature handlers."""
from importlib import import_module

GROUPS = {
    'pc_core_api': (
        'companion_info diagnostics_state models_state models_save models_delete models_stats '
    ).split(),
    'pc_speedtest_api': (
        'internet_speed '
    ).split(),
    'pc_telegram_api': (
        'telegram_link_status telegram_control '
    ).split(),
    'pc_profiles_api': (
        'flow_state flow_save flow_boost '
    ).split(),
    'pc_models_api': (
        'tower_packs ready_model_find ironing_save ready_model '
    ).split(),
    'pc_camera_api': (
        'camera_session '
    ).split(),
    'pc_logs_api': (
        'logs_export logs_prepare_clear logs_clear '
    ).split(),
    'pc_drying_api': (
        'dryer_notifications dryer_state dryer_profiles dryer_profile_save dryer_action '
    ).split(),
    'pc_unload_api': ('filament_unload_state filament_unload_prepare filament_unload_start').split(),
    'pc_calibration_api': (
        'bed_calibration_prepare bed_calibration_start vibration_calibration_prepare '
        'vibration_calibration_start calibration_run_state calibration_run_prepare '
        'calibration_run_start calibration_run_stop '
    ).split(),
    'pc_feeders_api': (
        'quiet_state quiet_apply quiet_restart_check feeder_state feeder_prepare feeder_apply '
        'feeder_restart_check '
    ).split(),
    'pc_night_api': (
        'night_state night_configure '
    ).split(),
    'pc_player_api': ('print_player_state print_player_action print_player_prepare print_player_start').split(),
    'pc_schedule_api': (
        'timed_pause_state timed_pause_prepare timed_pause_arm timed_pause_cancel schedule_state '
        'schedule_prepare schedule_arm schedule_cancel '
    ).split(),
    'pc_magnets_api': (
        'magnet_state magnet_prepare magnet_arm magnet_action '
    ).split(),
    'pc_recovery_api': (
        'recovery_state recovery_prepare recovery_resume '
    ).split(),
    'pc_maintenance_api': (
        'maintenance_state maintenance_change '
    ).split(),
    'pc_backups_api': (
        'export backups load_backup preview import '
    ).split(),
    'pc_inventory_api': (
        'calibration_mode library inventory calibration review snapmaker_catalog '
    ).split(),
}
ROUTES = {op: module for module, ops in GROUPS.items() for op in ops}
if len(ROUTES) != sum(map(len, GROUPS.values())):
    raise RuntimeError('Duplicate Companion operation')
INTERNAL = frozenset({'telegram_control'})
WEB = frozenset(ROUTES) - INTERNAL


def dispatch(store, ident, operation, payload):
    if not isinstance(operation, str) or operation not in ROUTES:
        raise ValueError('Неизвестная операция с данными.')
    from pc_services import ROUTE_OWNER
    name = ROUTES[operation]
    owner = ROUTE_OWNER.get(name)
    key = owner or {'pc_camera_api':'camera','pc_telegram_api':'telegram'}.get(name)
    features = getattr(store, 'features', None)
    if key and features and hasattr(features, 'refresh_packages'):
        features.refresh_packages(key)
    if ((key and features and not features.enabled(key)) or
            (owner and hasattr(store, 'installed_services') and owner not in store.installed_services)):
        # Stop heat through an already loaded controller even if its package
        # disappeared. Do not import code from the replacement.
        if (operation == 'dryer_action' and payload.get('action') in ('cancel','pause')
                and getattr(store, 'dryer', None) is not None):
            return store.dryer.action(store, payload)
        raise ValueError('Module unavailable: '+key)
    from pc_interlocks import require_allowed
    require_allowed(store, operation, payload)
    try:
        handler = import_module(name)
    except ModuleNotFoundError as e:
        if e.name != name:
            raise
        raise ValueError('Module unavailable: '+name[3:-4]) from None
    return handler.dispatch(store, ident, operation, payload)

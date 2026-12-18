# Draft for discussion with the u1-base maintainers

This local proposal has no assigned owner, upstream issue or compatibility guarantee. The name `pc_print_events` and version 1 identify a test double. Agree the real service names, callbacks, arguments and failure policy with the owners before proposing a change against `dev`. Each owner would be a base plugin. Companion would declare each service it consumes.

## Callbacks required by the managed adapters

| Registration | Required behaviour |
| --- | --- |
| `register_start_guard(owner, check)` | Consult every guard before a file can start or resume, including M24, SDCARD_PRINT_FILE and recovery. Reject before motion or heating when a dryer interlock is active. |
| `register_before_resume(owner, fn)` | After guard approval, before reading any lines, provide a stable file and offset at both initial start and resume. Allow profile validation and magnet parking checks. Notify aborted starts to release resources. |
| `register_line_filter(owner, fn)` | Call once per SD line after stock file accounting and before interpretation. Preserve byte offsets and comments for role tracking. Exclude manual commands. Never convert shutdown or heater-off commands into heating requests. |
| `register_motion_filter(owner, fn)` | Pass the originating line, physical origin, target and speed after extrusion multipliers. Only speed is returned. Preserve modal feed rate, planner limits, positions and extrusion. Skip ambiguous lines, macro expansions, moves outside the SD task and unsupported arcs. |
| `register_after_layer`, `register_after_pause`, `register_after_resume` | Send one event per successful transition, including native pause, RESUME_BASE, and SET_PRINT_STATS_INFO paths. Keep failed resumes parked. |
| `register_temperature_observer(owner, sensor, fn)` | Report accepted chamber samples with monotonic time. Deny dryer heat without fresh samples and the start guard. |
| `register_end(owner, fn)` | Deliver exactly once on completion, cancellation, failure or aborted start. Release K suppression and pending overrides. Queue photos asynchronously. No HTTP, disk or lighting waits on PRINT_END. |

Use the existing print-task-config owner for `suppress_pressure_advance_reset` and `resume_pressure_advance_reset`. Preserve the native calibration choice. Manual global speed and flow use M220 and M221. A global multiplier cannot preserve first layers, bridges, outer walls and travel like selective boost does.

## Failure handling in the local adapter

A subscriber preflights every required registration method. Each registration may return an unsubscribe function. Explicit rejection or an exception rolls back earlier registrations in reverse order. Older ports without an unsubscribe function retain inert callbacks. Filters then return the unchanged line or speed. The group becomes active only once all registrations succeed. Snapmaker already provides new-task and stop events. The completion photo and magnet cleanup consume those events directly, with no stock-command wrapper or synchronous camera calls.

## Independent capabilities in the local prototype

The integration tests exercise partial support so maintainers can review the callbacks in stages.

| Available callbacks | Behaviour |
| --- | --- |
| Missing initial start/resume, line filtering or end notification | No profile hooks. Keep manual M220 and M221. |
| Complete lifecycle and line filtering | Allow temperature profiles. Preserve tower steps and heater-off commands. |
| Lifecycle and both reset operations | Also allow stored K. Native calibration takes priority. Release suppression on error and on every terminal path. |
| Lifecycle and motion filtering | Allow selective speed control on compatible files even when K suppression is unavailable. |

The three flags report integration support. Job eligibility still depends on the active printer state, matching material and the file. The proposed port name and signatures are local to the test harness and development adapter.

## Acceptance

With zero subscribers, stock behaviour must be identical. Define duplicate-owner rejection, callback order, exceptions, cleanup, conflicts and restart behaviour. Test two independent consumers, invalid files, double resume, pause on a layer, canceled and completed jobs, failed cameras, stale samples, tool swaps and unsubscribe. Validate command signatures on supported U1 firmware before enabling any new registrations. Request a separate klipper-dynamic-config service for feeder and motion settings. Only ship .dcfg files once the provider exists and removal is tested.

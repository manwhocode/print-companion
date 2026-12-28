# Draft for discussion with the u1-base maintainers

The local extension in the sibling u1-base checkout targets the dev branch and exact firmware 2.1.2.159. Five new patch owners are proposed. Their names and interfaces have not been accepted upstream. No install dependency on an unreleased service is published.

The managed adapter looks up `virtual_sdcard.print_hooks` at Klipper ready. It requires API version 1 and checks each registration it uses. No Companion module assigns a Klipper method or replaces a stock command in this edition.

| Feature | Proposed services |
| --- | --- |
| Profiles | u1-base-virtual-sdcard, existing u1-base-print-task-config for K |
| Selective maximum boost | Profiles plus u1-base-gcode and u1-base-gcode-move |
| Magnet pauses | u1-base-virtual-sdcard, u1-base-gcode, u1-base-pause-resume |
| Drying | u1-base-virtual-sdcard, u1-base-pause-resume, u1-base-temperature-sensor |
| End photo | Existing print_stats events, asynchronous work |

## Callbacks required by the managed adapters

| Registration | Required behaviour |
| --- | --- |
| `register_start_guard(owner, check)` | Consult every guard before a file can start or resume, including M24, SDCARD_PRINT_FILE and recovery. Reject before motion or heating when a dryer interlock is active. |
| `register_before_resume(owner, fn)` | After guard approval, before reading any lines, provide a stable file and offset at both initial start and resume. Prepare profiles and notify subscribers on an aborted initial start. |
| `register_before_resume_without_move(owner, check)` | Refuse M24 or RESUME_BASE MOVE=0 while a magnet pause has lowered the bed. The managed magnet feature requires this check. |
| `register_before_restore(owner, check)` | Validate magnet parking before restoring motion. An interlock can be consulted multiple times on one resume. |
| `register_line_filter(owner, fn)` | Call once per SD line after stock file accounting and before interpretation. Preserve byte offsets and comments for role tracking. Exclude manual commands. Never convert shutdown or heater-off commands into heating requests. |
| `register_motion_filter(owner, interested, fn)` | Select eligible lines before copying positions. Pass the originating line, physical origin, target and speed after extrusion multipliers. Only speed is returned. Preserve modal feed rate, planner limits, positions and extrusion. Skip ambiguous lines, macro expansions, moves outside the SD task and unsupported arcs. |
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

The three flags report integration support. Job eligibility still depends on the active printer state, matching material and the file. The proposed base services are gated by firmware and are outside the default Collection.

## Reproduce the offline integration

From the Companion root use Python 3.11 with GNU patch in PATH.

```sh
python tests/u1_base_runtime.py ../companion-builds/0.2.0-pre.12 ../u1-base
```

This loads the built Companion modules directly from .b3 archives. The base harness applies the proposed diffs to firmware sources and runs the SD loop, parser, coordinate transforms up to the motion sink, print stats and pause logic. The test substitutes inert hardware. Checks cover optional dependencies, overrides, power-loss offsets, temperature drift, M220, M221, tool changes, nested moves and cleanup. The speed example uses synthetic inputs and says nothing about a particular spool's safe maximum or total print duration.

## Local validation of the integration

The pre.12 Companion client passed 15 isolated cases against the base hooks. The four-tool case uses four distinct spool limits and checks the first layer, tool switches, internal and external moves, atomic rejection of invalid profiles and cleanup. A second case checks that a cold tool loses its own override while other tools continue using their selected profiles. These policy choices belong in the client.

On one U1 with firmware 2.1.2.159 the development packages loaded on Staging. Read-only queries confirmed the hooks. The printer also ran 14 isolated Python checks with simulated heaters and a motion sink. These checks do not qualify real motion, extrusion or power-loss recovery. No new firmware is claimed.

## Staging review

See [u1-base issue 10](https://github.com/Bespok3d/u1-base/issues/10). The managed camera can only stage a recent frame. It never schedules a move or a dwell. Only the CLI adapter can request the separate photo pose.

## Before publishing

Agree the five source owners and the registration API with the u1-base maintainers. Submit changes to dev. Add the corresponding require entries to the managed packages only after the services ship. Check the real machine's installation, cold boot, print, pause, recovery and uninstall paths before promoting this version.

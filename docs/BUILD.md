# Build both editions

Python 3.11+, Node 24, npm and the Bespok3d builder at commit `6a3c75ed4c743dbb0277c2bdf3fcf2067534305f` are used for development. See the pinned build workflow. Use a fresh output directory for each build. Set `PC_BUILDER` to the absolute path of the compiled builder's `dist/cli/main.js` when packaging Bespok3d. The Linux Node binary used on the printer and its runtime modules are archived under vendor, separate from the UI build. The builder checks their SHA-256 before extraction.

```sh
cd frontend
npm ci
node node_modules/vitest/vitest.mjs run
npm run build
cd ..
python3 -B tools/check_channel.py
python3 -B build.py --edition both --pack --out out
python3 -B tests/test_modular.py out
python3 -B tests/test_integration.py out
python3 -B tests/test_cli.py out
python3 -B tests/test_cli.py out --core
python3 -B tests/managed_direct.py out
python3 -B out/standalone/install.py verify
python3 -B out/standalone-core/install.py verify
python3 -B tools/check_channel.py out
```

Omit `--edition both` to use the branch default in EDITION. Both targets use the same modules and Vite assets. Only the matching adapter is linked into a package. A managed installation mounts modules only from the allowed plugin paths and checks versions at startup. Use the complete collection during testing. The suite descriptor is a separate manifest, not an additional executable package. Home is optional.

For the offline regression suite install Tornado in the test interpreter and set PC_TOWER_PACKS to a checkout of the tower ZIPs at commit 658da85b0d241eb2de7bc8fcc770ecc9087b2948. Run `python3 -B tests/legacy_suite.py out/standalone`. The suite validates pack checksums and checks all slices and native flow motion against independent SHA-256 references in tests/legacy/slice-reference.json. COMPANION_FIXTURES and PC_READY_DIR enable additional byte comparisons with the original local slices if present. No printer connection is required.

Run `node tools/release.mjs --self-test out` with PC_BUILDER_ROOT set to the pinned builder checkout. This creates a disposable test identity in memory, verifies the signature and checks rejection of a modified manifest. No test release leaves the temporary directory.

## Shared modules

Companion views use `u1PrinterApi.ts` for direct printer calls, file reads, local RPC and database reads. The existing Fluidd subscription forwards accepted initial state and updates to `u1Live.ts`. Do not subscribe a second time on the same connection. Read-only displays can follow partial updates. Commands must validate current preconditions separately. The service retains the job and command checks.

The player reconciles after job changes and periodically while visible. With current telemetry the normal intervals after a response are 10 seconds during a job and 20 seconds while idle. Missing telemetry falls back to 1.5 and 3.5 seconds respectively. The mounted-player test in `u1Live.spec.ts` exercises both the active feed and a disconnect without sending real printer commands.

Add a feature handler to its owning folder under `modules/`. Register its operations in `core/pc_routes.py` and explicitly classify internal-only operations. Keep common exclusions in `core/pc_interlocks.py`. The HTTP and voice transports share the dispatch queue. The accounting service is the single writer. Drain queued commands only between transactions. Keep the expiry, recovery and revision checks in place.

The player uses `print_player_state` with `{panel:true}` to read display and profile data together. Mutations always recheck printer state. Use `u1Polling.ts` for visible panels, `u1ItemReads.ts` for revision-checked reads and `u1PrintControls.ts` for speed and heat commands. Load optional views only when needed. Test both packaged entry pages for unwanted model preloads.

## Source and release policy

Maintain shared changes on main. Merge them to bespok3d via tools/sync-editions.ps1. Do not copy built files between checkouts. Both branches build both packages for checks. The default edition and the public update channel are chosen separately. Tag the CLI as standalone-vVERSION and each plugin as plugin-NAME-vVERSION. The development workflow does not publish artifacts to a catalog or touch a printer. Rebuild and sign on Linux only after approval and device qualification. Never sign a development package in place.

After hardware qualification dispatch the build manually against one plugin tag on the bespok3d revision, selecting the sign option. Restrict the bespok3d-release environment to approved plugin tags and reviewers. The signing step consumes B3D_SIGNING_KEY from the protected environment and checks it against keys/manwhocode-publisher.pub.asc. The release job rebuilds the selected package on Linux and compares the full manifest to the checked package before signing. It verifies the signature, publisher, paths, modes and file digests. The only output is a review artifact with one archive and its checksum. This workflow does not update the public catalog. The collection is assembled separately from qualified versions.

See [review follow-up](u1-base-proposal.md), [module status](STATUS.ru.md), [license](../LICENSE) and [notices](../NOTICE.md).

## Integration checks

Each build produces a full CLI archive, a CLI Core archive and 20 managed packages when both editions are selected and packaging is enabled. The suite contains 19 packages. Home is separate. CLI Core and the minimal managed set use core, inventory, usage and profiles. Only the full CLI archive and the managed runtime package ship the Node executable and its license. Keep its file mode 755. Managed Alexa and Telegram require the runtime. Neither camera nor GPT needs it.

Keep the machine module keys aligned across pc_services.py, modules.json, u1Modules.ts and the API routing table. The accounting worker validates a batch of switches before persisting any of them. The printer probe boots both CLI layouts, the managed base and each machine module in isolation. It checks guarded shutdown and persistence without hardware. The test_cli.py --core run checks the minimal hook list during the simulated install and rollback.

The managed camera, Telegram, voice and assistant packages require the core. The optional module tests run each combination in a fresh interpreter, with external network, real clients and printer commands disabled. Browser tests check preset changes, the common session and the HTTP read-only boundary.

On HTTP-only installations the existing private SSH helper accepts an additional command. From the installed files directory, run python3 -I -B pair.py modules and pick one installed service. The helper uses the same validated state change as the HTTPS settings panel. Changing switches leaves pairing records intact. Automatic notifications pause separately from bot and voice control.

## Startup and job profile measurements

Run `python3 -B tools/profile_footprint.py out` on each unpacked full CLI build using the same interpreter. The script counts the entry JS and CSS and static JS imports, both raw and with gzip level 6. It measures Python allocations during PrintPlan construction with one assigned spool, 100 spools, 100 colors and 2,000 usage records already loaded. Finally it counts attempted integration thread starts with all five switches off and the pairing socket and workers mocked. These figures exclude actual device boot time, total process memory and browser network timing.

The profile sources in `modules/profiles/policies` share the namespace of one Klipper extra. Build both targets before testing. The builder includes pressure, temperature, boost and motion definitions in dependency order, then attaches the selected edition adapter. No runtime source loader is needed on the printer.

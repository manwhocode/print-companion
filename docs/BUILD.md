# Build both editions

Python 3.11+, Node 24, npm and the Bespok3d builder at commit `6a3c75ed4c743dbb0277c2bdf3fcf2067534305f` are used for development. See the pinned build workflow. Use a fresh output directory for each build. Set `PC_BUILDER` to the absolute path of the compiled builder's `dist/cli/main.js` when packaging Bespok3d. The Linux Node binary used on the printer and its runtime modules are archived under vendor, separate from the UI build. The builder checks their SHA-256 before extraction.

```sh
cd frontend
npm ci
node node_modules/vitest/vitest.mjs run src/utils/u1UpdateClient.spec.ts
npm run build
cd ..
python3 -B tools/check_channel.py
python3 -B build.py --edition both --pack --out out
python3 -B tests/test_modular.py out
python3 -B tests/test_cli.py out
python3 -B tests/managed_direct.py out
python3 -B out/standalone/install.py verify
python3 -B tools/check_channel.py out
```

Omit `--edition both` to use the branch default in EDITION. Both targets use the same modules and Vite assets. Only the matching adapter is linked into a package. A managed installation mounts modules only from the allowed plugin paths and checks versions at startup. Use the complete collection during testing. The suite descriptor is a separate manifest, not an additional executable package. Home is optional.

For additional regression tests, set COMPANION_FIXTURES to the local reference outputs (including test-deps) and PC_READY_DIR to the reference tower set, then run `python3 -B tests/legacy_suite.py out/standalone`. Those machine-specific fixtures are not published. No test should need printer access.

## Source and release policy

Maintain shared changes on main. Merge them to bespok3d via tools/sync-editions.ps1. Do not copy built files between checkouts. Both branches build both packages for checks. The default edition and the public update channel are chosen separately. Tag the CLI as standalone-vVERSION and each plugin as plugin-NAME-vVERSION. The development workflow does not publish artifacts to a catalog or touch a printer. Rebuild and sign on Linux only after approval and device qualification. Never sign a development package in place.

See [review follow-up](u1-base-proposal.md), [module status](STATUS.ru.md), [license](../LICENSE) and [notices](../NOTICE.md).

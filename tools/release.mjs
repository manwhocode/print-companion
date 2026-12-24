// Prepare exactly one qualified plugin from source. No upload or catalog edits.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { copyFileSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const root = resolve(process.env.PC_BUILDER_ROOT || '.builder')
const load = createRequire(join(root,'package.json'))
const Zip = load('adm-zip')
const builder = await import(pathToFileURL(join(root,'dist/core/index.js')))
const read = file => readFileSync(file, 'utf8').trim()
const hash = data => createHash('sha256').update(data).digest('hex')
const version = read('VERSION')
const modules = Object.keys(JSON.parse(read('modules.json')))
const plugins = modules.map(key => key === 'core' ? 'print-companion' : 'print-companion-' + key)
const testing = process.argv[2] === '--self-test'
const out = resolve(process.argv[testing ? 3 : 2] || 'out')
const tag = process.env.GITHUB_REF
const plugin = testing ? 'print-companion-speedtest' : plugins.find(p => tag === 'refs/tags/plugin-' + p + '-v' + version)
assert(plugin, 'Select one matching plugin release tag')
const source = join(out,'bespok3d',plugin)
const manifest = JSON.parse(read(join(source,'manifest.json')))
assert.equal(manifest.name,plugin)
assert.equal(manifest.version,version)
const file = plugin + '-' + version + '.b3'
const checked = new Zip(join(out,'packages',file))
const expected = JSON.parse(checked.readAsText('manifest.json'))
const trusted = read('keys/manwhocode-publisher.pub.asc')
let publicKey = trusted
let privateKey
if (testing) {
  // A throwaway key only exercises the signing code. No test archive is exported.
  assert(!process.env.B3D_SIGNING_KEY)
  const openpgp = await import(pathToFileURL(load.resolve('openpgp')))
  const keys = await openpgp.generateKey({type:'ecc',curve:'curve25519Legacy',
    userIDs:[{name:'Ephemeral integration test'}],format:'armored'})
  publicKey = keys.publicKey
  privateKey = keys.privateKey
  assert.notEqual(await builder.publicKeyFingerprint(trusted),await builder.publicKeyFingerprint(publicKey))
} else {
  assert.equal(process.platform,'linux')
  assert.equal(read('EDITION'),'bespok3d')
  privateKey = process.env.B3D_SIGNING_KEY
  assert(privateKey,'Missing protected release key')
}
const publisher = await builder.publicKeyFingerprint(publicKey)
assert.equal(await builder.signingKeyFingerprint(privateKey),publisher,'Unexpected publisher key')
const work = mkdtempSync(join(tmpdir(),'pc-release-'))
try {
  const packed = builder.packIfChanged(manifest,source,work,builder.builderVersion())
  assert.equal(packed.filename,file)
  const unsigned = new Zip(packed.path)
  const fresh = JSON.parse(unsigned.readAsText('manifest.json'))
  if (testing && process.platform === 'win32') {
    for (const row of fresh.files) row.path = row.path.replaceAll('\\','/')
  }
  assert.deepEqual(fresh,expected,'Rebuilt manifest differs from QA')
  for (const row of fresh.files) {
    if (row.path === 'files/runtime/node') assert.equal(row.mode,'755')
    assert.equal(hash(unsigned.readFile(row.path)), row.sha256)
  }
  await builder.stampManifestPublisherInPlace(packed.path,publisher)
  await builder.signManifestInPlace(packed.path,privateKey)
  const signed = new Zip(packed.path)
  const raw = signed.readFile('manifest.json')
  const signature = signed.readAsText('manifest.json.sig')
  assert(await builder.verifyDetached(raw,signature,publicKey))
  const final = JSON.parse(raw)
  if (testing && process.platform === 'win32') {
    for (const row of final.files) row.path = row.path.replaceAll('\\','/')
  }
  assert.deepEqual(final,{...expected,publisher})
  const names = signed.getEntries().map(entry=>entry.entryName).sort()
  assert.deepEqual(names,['manifest.json','manifest.json.sig',...final.files.map(f=>f.path)].sort())
  for (const row of final.files) assert.equal(hash(signed.readFile(row.path)),row.sha256)
  if (testing) {
    assert.equal(await builder.verifyDetached(Buffer.concat([raw,Buffer.from(' ')]),signature,publicKey),false)
    console.log('Isolated signing, fingerprint and rejection of changed bytes passed')
  } else {
    const dest = join(out,'release')
    mkdirSync(dest)
    copyFileSync(packed.path,join(dest,file))
    writeFileSync(join(dest,'SHA256SUMS'),hash(readFileSync(packed.path))+'  '+file+'\n')
    console.log('Verified',file,publisher)
  }
} finally {
  rmSync(work,{recursive:true,force:true})
}

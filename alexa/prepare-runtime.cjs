'use strict'
// Match the release builder: Amazon login must use our capability-gated proxy.
// A dependency upgrade needs review instead of silently restoring upstream code.
const fs = require('node:fs')
const path = require('node:path')
const folder = path.dirname(require.resolve('alexa-cookie2/package.json'))
if (JSON.parse(fs.readFileSync(path.join(folder, 'package.json'), 'utf8')).version !== '5.0.6') {
  throw new Error('Review Alexa login security patches before changing alexa-cookie2')
}
fs.copyFileSync(path.join(__dirname, 'cookie.vendor.cjs'), path.join(folder, 'alexa-cookie.js'))
fs.copyFileSync(path.join(__dirname, 'proxy.vendor.cjs'), path.join(folder, 'lib/proxy.js'))
console.log('Applied Print Companion Alexa login security patches')

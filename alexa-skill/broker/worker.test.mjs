import { timingSafeEqual } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { DatabaseSync } from 'node:sqlite'
import assert from 'node:assert/strict'
import { test } from 'node:test'
import worker, { PrinterConnection } from './worker.mjs'

crypto.subtle.timingSafeEqual ??= (a, b) => timingSafeEqual(Buffer.from(a), Buffer.from(b))
const skill = 'amzn1.ask.skill.test'
const secret = 'a'.repeat(64)
const tokenA = 'b'.repeat(64)
const tokenB = 'c'.repeat(64)

function fixture(t) {
    const sql = new DatabaseSync(':memory:')
    t.after(() => sql.close())
    sql.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'))
    const DB = {
        prepare: query => ({ bind: (...args) => {
            const statement = sql.prepare(query)
            return {
                first: async () => statement.get(...args) ?? null,
                run: async () => ({ meta: statement.run(...args) }),
                all: async () => ({ results: statement.all(...args) }),
            }
        } }),
        batch: ops => Promise.all(ops.map(op => op.run())),
    }
    const seen = []
    const env = {
        DB, SKILL_ID: skill, SKILL_TOKEN: secret,
        CLAIMS: { limit: async () => ({ success: true }) },
        REGISTRATIONS: { limit: async () => ({ success: true }) },
        PRINTERS: {
            idFromName: device => device,
            get: device => ({ fetch: async req => {
                if (typeof req === 'string') return Response.json({})
                const data = await req.json()
                seen.push({ device, data })
                return Response.json({ device })
            } }),
        },
    }
    const raw = (path, token, body) => worker.fetch(new Request('https://worker/' + path, {
        method: 'POST', headers: { authorization: 'Bearer ' + token, 'content-type': 'application/json' },
        body: JSON.stringify(body),
    }), env)
    const call = async (path, token, body = {}) => (await raw(path, token, body)).json()
    const voice = (owner, intent = 'StatusIntent', code, type = 'IntentRequest') => call('alexa', secret, {
        context: { System: { application: { applicationId: skill }, user: { userId: owner } } },
        session: { application: { applicationId: skill } },
        request: { type, requestId: crypto.randomUUID(), timestamp: new Date().toISOString(),
            intent: { name: intent, slots: { code: { value: code } } } },
    })
    return { call, raw, voice, seen, sql, env }
}

test('two Alexa accounts address only their individually approved printer', async t => {
    const { call, raw, voice, seen } = fixture(t)
    assert.ok((await call('pair', tokenA, { code: '12345678' })).expires)
    assert.ok((await call('pair', tokenB, { code: '87654321' })).expires)
    assert.equal((await voice('A')).state, 'pair')
    const claimA = await voice('A', 'LinkPrinterIntent', '12.345.678')
    assert.equal(claimA.state, 'approve')
    assert.equal((await voice('A')).state, 'pair')
    assert.equal((await voice('B', 'LinkPrinterIntent', '12345678')).state, 'badcode')
    const localA = await call('status', tokenA)
    assert.equal(localA.verification, claimA.verification)
    assert.equal((await raw('approve', tokenB, localA)).status, 409)
    assert.equal((await call('approve', tokenA, localA)).state, 'linked')
    assert.equal((await call('approve', tokenA, localA)).state, 'linked')
    assert.equal((await voice('A', 'LinkPrinterIntent', '87654321')).state, 'linked')
    await voice('B', 'LinkPrinterIntent', '87,654,321')
    const localB = await call('status', tokenB)
    assert.equal((await call('approve', tokenB, localB)).state, 'linked')
    const first = await voice('A')
    const second = await voice('B')
    assert.notEqual(first.device, second.device)
    assert.deepEqual(seen.map(event => event.data.context.System.user.userId), [localA.owner, localB.owner])
    assert.equal((await call('disconnect', tokenA)).state, 'disconnected')
    assert.equal((await voice('A')).state, 'pair')
    assert.equal((await voice('B')).device, second.device)
    await voice('B', undefined, undefined, 'AlexaSkillEvent.SkillDisabled')
    assert.equal((await voice('B')).state, 'pair')
})

test('expiry, collision, one account on two devices and authentication fail closed', async t => {
    const { call, raw, voice, seen, sql, env } = fixture(t)
    assert.equal((await raw('alexa', tokenA, {})).status, 403)
    await call('pair', tokenA, { code: '12345678' })
    assert.equal((await raw('pair', tokenB, { code: '12345678' })).status, 409)
    await call('pair', tokenB, { code: '87654321' })
    await voice('A', 'LinkPrinterIntent', '١٢٬٣٤٥٬٦٧٨')
    await voice('A', 'LinkPrinterIntent', '８７６５４３２１')
    const results = await Promise.all([tokenA, tokenB].map(async token =>
        (await raw('approve', token, await call('status', token))).status))
    assert.deepEqual(results.sort(), [200, 409])
    sql.exec('UPDATE printer SET expires = 1 WHERE owner IS NULL')
    await worker.scheduled({}, env)
    assert.equal(sql.prepare('SELECT count(*) AS count FROM printer').get().count, 1)
    assert.equal((await voice('B', 'LinkPrinterIntent', '87654321')).state, 'badcode')
    assert.deepEqual(seen, [])
})

test('each socket can return only its own response and offline commands are never queued', async () => {
    let deliver
    const sent = new Promise(resolve => { deliver = resolve })
    const live = { readyState: 1, send: deliver }
    const sockets = []
    const connection = new PrinterConnection({ getWebSockets: () => sockets })
    const command = () => new Request('https://room/dispatch', { method: 'POST', body: '{}' })
    assert.equal((await (await connection.fetch(command())).json()).state, 'offline')
    sockets.push(live)
    const pending = connection.fetch(command())
    const { id } = JSON.parse(await sent)
    assert.equal((await (await connection.fetch(command())).json()).state, 'offline')
    const result = { version: '1.0', response: {
        outputSpeech: { type: 'PlainText', text: 'Ready' }, shouldEndSession: true, directives: ['unsafe'],
    } }
    connection.webSocketMessage({}, JSON.stringify({ id, result }))
    assert.ok(connection.pending)
    connection.webSocketMessage(live, JSON.stringify({ id, result }))
    assert.deepEqual((await (await pending).json()).response, {
        outputSpeech: { type: 'PlainText', text: 'Ready' }, shouldEndSession: true,
    })
})

test('local Cloudflare runtime pairs and routes two actual WebSockets', {
    skip: process.env.U1_LOCAL_WORKER_TEST !== '1',
    timeout: 20000,
}, async t => {
    const url = 'http://127.0.0.1:8791'
    const skillId = 'amzn1.ask.skill.01548e4e-74bd-4bb6-96cd-3f3499e83757'
    const key = () => Buffer.from(crypto.getRandomValues(new Uint8Array(32))).toString('hex')
    async function request(path, token, body) {
        const response = await fetch(url + '/' + path, {
            method: 'POST', headers: { authorization: 'Bearer ' + token, 'content-type': 'application/json' },
            body: JSON.stringify(body ?? {}), signal: AbortSignal.timeout(6000),
        })
        assert.ok(response.ok, path + ' returned HTTP ' + response.status)
        return response.json()
    }
    const voice = (owner, intent, code) => request('alexa', secret, {
        context: { System: { application: { applicationId: skillId }, user: { userId: owner } } },
        session: { application: { applicationId: skillId } },
        request: { type: 'IntentRequest', requestId: crypto.randomUUID(), timestamp: new Date().toISOString(),
            intent: { name: intent, slots: { code: { value: code } } } },
    })
    for (const status of ['Printer A is ready', 'Printer B is paused']) {
        const token = key()
        const code = String(10000000 + (crypto.getRandomValues(new Uint32Array(1))[0] % 90000000))
        const owner = crypto.randomUUID()
        assert.ok((await request('pair', token, { code })).expires)
        t.after(() => request('disconnect', token))
        assert.equal((await voice(owner, 'StatusIntent')).state, 'pair')
        const claim = await voice(owner, 'LinkPrinterIntent', code)
        const local = await request('status', token)
        assert.equal(claim.verification, local.verification)
        assert.equal((await request('approve', token, local)).state, 'linked')
        const socket = new WebSocket(url.replace('http:', 'ws:') + '/socket', ['u1-voice', 'token.' + token])
        t.after(() => socket.close())
        await new Promise((resolve, reject) => {
            socket.addEventListener('open', resolve, { once: true })
            socket.addEventListener('error', () => reject(new Error('WebSocket handshake failed')), { once: true })
        })
        const heartbeat = new Promise(resolve => socket.addEventListener('message', event => resolve(event.data), { once: true }))
        socket.send('ping')
        assert.equal(await heartbeat, 'pong')
        socket.addEventListener('message', event => {
            const { id, envelope } = JSON.parse(event.data)
            assert.equal(envelope.context.System.user.userId, local.owner)
            socket.send(JSON.stringify({ id, result: { version: '1.0', response: {
                outputSpeech: { type: 'PlainText', text: status }, shouldEndSession: true,
            } } }))
        })
        assert.equal((await voice(owner, 'StatusIntent')).response.outputSpeech.text, status)
    }
})

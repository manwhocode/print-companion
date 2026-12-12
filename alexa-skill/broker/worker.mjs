const HEX = /^[0-9a-f]{64}$/
const PIN = /^\d{8}$/
const CHECK = /^[1-9]\d{3}$/
const encoder = new TextEncoder()
const paths = new Set(['/pair', '/status', '/approve', '/disconnect', '/socket', '/alexa'])

function json(body, status = 200) {
    return Response.json(body, { status, headers: { 'cache-control': 'no-store' } })
}

function randomBetween(min, max) {
    const span = max - min + 1
    const range = 0x100000000
    const value = new Uint32Array(1)
    do crypto.getRandomValues(value)
    while (value[0] >= range - (range % span))
    return min + (value[0] % span)
}

async function digest(value, secret) {
    const bytes = encoder.encode(value)
    const result = secret
        ? await crypto.subtle.sign('HMAC', await crypto.subtle.importKey(
            'raw', encoder.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']), bytes)
        : await crypto.subtle.digest('SHA-256', bytes)
    return Array.from(new Uint8Array(result), byte => byte.toString(16).padStart(2, '0')).join('')
}

async function readJson(request) {
    if (request.headers.get('content-type')?.split(';')[0] !== 'application/json' || !request.body) {
        throw new Error('Invalid request body')
    }
    const reader = request.body.getReader()
    const decoder = new TextDecoder('utf-8', { fatal: true })
    let bytes = 0
    let raw = ''
    try {
        for (;;) {
            const { done, value } = await reader.read()
            if (done) return JSON.parse(raw + decoder.decode())
            bytes += value.byteLength
            if (bytes > 65536) throw new Error('Invalid request size')
            raw += decoder.decode(value, { stream: true })
        }
    } finally {
        await reader.cancel().catch(() => {})
    }
}

function setting(env, sql, ...values) {
    return env.DB.prepare(sql).bind(...values)
}

async function getOwner(env, userId) {
    return digest('alexa-user:' + userId, env.SKILL_TOKEN)
}

function room(env, device) {
    return env.PRINTERS.get(env.PRINTERS.idFromName(device))
}

async function fromAlexa(request, env) {
    const token = request.headers.get('authorization')?.replace(/^Bearer /, '') ?? ''
    if (!HEX.test(token) || !crypto.subtle.timingSafeEqual(encoder.encode(token), encoder.encode(env.SKILL_TOKEN))) {
        return json({}, 403)
    }
    const envelope = await readJson(request)
    const system = envelope.context?.System
    const voice = envelope.request
    const id = system?.user?.userId
    const timestamp = Date.parse(voice?.timestamp)
    const now = Date.now()
    if (system?.application?.applicationId !== env.SKILL_ID || typeof id !== 'string' || id.length < 1 ||
        id.length > 512 || !Number.isFinite(timestamp) || Math.abs(now - timestamp) > 120000 ||
        typeof voice?.requestId !== 'string' || voice.requestId.length > 250 || !voice.requestId ||
        envelope.session?.application?.applicationId !== env.SKILL_ID) {
        return json({}, 400)
    }
    const owner = await getOwner(env, id)
    if (voice.type === 'AlexaSkillEvent.SkillDisabled') {
        const erased = await setting(env, 'DELETE FROM printer WHERE owner = ? OR claimant = ? RETURNING device',
            owner, owner).all()
        await Promise.allSettled(erased.results.map(({ device }) => room(env, device).fetch('https://printer/disconnect', { method: 'POST' })))
        return json({ state: 'disconnected' })
    }
    const linked = await setting(env, 'SELECT device FROM printer WHERE owner = ?', owner).first()
    if (voice.intent?.name === 'LinkPrinterIntent') {
        if (linked) return json({ state: 'linked' })
        if (!(await env.CLAIMS.limit({ key: owner })).success) return json({ state: 'badcode' })
        const spokenCode = voice.intent?.slots?.code?.value
        if (typeof spokenCode !== 'string' || spokenCode.length > 32) return json({ state: 'badcode' })
        const code = spokenCode.normalize('NFKC').replace(/[\s.,٬]+/gu, '')
            .replace(/[٠-٩۰-۹]/gu, digit => {
                const point = digit.codePointAt(0)
                return String(point - (point < 0x06f0 ? 0x0660 : 0x06f0))
            })
        if (!PIN.test(code)) return json({ state: 'badcode' })
        const pairing = await digest('pair:' + code, env.SKILL_TOKEN)
        const claimed = await setting(env, `UPDATE printer SET claimant = ?, verification = ?
            WHERE pairing = ? AND expires > ? AND owner IS NULL AND claimant IS NULL
            RETURNING verification`, owner, String(randomBetween(1000, 9999)), pairing, now).first()
        const pending = claimed ?? await setting(env, `SELECT verification FROM printer
            WHERE claimant = ? AND pairing = ? AND expires > ? AND owner IS NULL`,
        owner, pairing, now).first()
        return pending ? json({ state: 'approve', verification: pending.verification }) : json({ state: 'badcode' })
    }
    if (!linked) return json({ state: 'pair' })
    // The raw Amazon ID ends here. The printer receives only its pseudonym.
    system.user = { userId: owner }
    return room(env, linked.device).fetch(new Request('https://printer/dispatch', {
        method: 'POST', body: JSON.stringify(envelope), headers: { 'content-type': 'application/json' },
    }))
}

async function fromPrinter(request, env, path) {
    const token = path === '/socket'
        ? request.headers.get('sec-websocket-protocol')?.split(',').map(p => p.trim())
            .find(p => p.startsWith('token.'))?.slice(6) ?? ''
        : request.headers.get('authorization')?.replace(/^Bearer /, '') ?? ''
    if (!HEX.test(token)) return json({}, 403)
    const device = await digest('device:' + token)
    const now = Date.now()
    if (path === '/pair') {
        const { code } = await readJson(request)
        if (typeof code !== 'string' || !PIN.test(code)) return json({}, 400)
        if (!(await env.REGISTRATIONS.limit({ key: request.headers.get('CF-Connecting-IP') || 'unknown' })).success) {
            return json({}, 429)
        }
        const pairing = await digest('pair:' + code, env.SKILL_TOKEN)
        const expires = now + 300000
        // A retry with the same code preserves the original claim and expiry.
        const active = await setting(env, 'SELECT pairing, expires, owner FROM printer WHERE device = ?', device).first()
        if (active?.owner) return json({ state: 'linked' }, 409)
        if (active?.pairing === pairing && active.expires > now) return json({ expires: active.expires })
        const result = await env.DB.batch([
            setting(env, 'DELETE FROM printer WHERE pairing = ? AND owner IS NULL AND expires <= ?', pairing, now),
            setting(env, `INSERT OR IGNORE INTO printer (device, pairing, expires) VALUES (?, ?, ?)`, device, pairing, expires),
        ])
        return result[1].meta.changes ? json({ expires }) : json({ state: 'conflict' }, 409)
    }
    if (path === '/disconnect') {
        await setting(env, 'DELETE FROM printer WHERE device = ?', device).run()
        await room(env, device).fetch('https://printer/disconnect', { method: 'POST' }).catch(() => {})
        return json({ state: 'disconnected' })
    }
    const row = await setting(env, 'SELECT expires, claimant, verification, owner FROM printer WHERE device = ?', device).first()
    if (!row) return json({ state: 'disconnected' }, 404)
    if (path === '/socket') {
        if (!row.owner || request.headers.get('upgrade')?.toLowerCase() !== 'websocket') return json({}, 403)
        return room(env, device).fetch(new Request('https://printer/socket', {
            headers: { upgrade: 'websocket' },
        }))
    }
    if (path === '/status') {
        if (row.owner) return json({ state: 'linked', owner: row.owner })
        if (row.expires <= now) return json({ state: 'expired' })
        if (row.claimant) return json({ state: 'approve', owner: row.claimant, verification: row.verification })
        return json({ state: 'waiting' })
    }
    const { owner, verification } = await readJson(request)
    if (typeof owner !== 'string' || !HEX.test(owner) || typeof verification !== 'string' || !CHECK.test(verification)) {
        return json({}, 400)
    }
    if (row.owner === owner) return json({ state: 'linked' })
    // Atomic unique binding. Concurrent approval on a second printer cannot take it over.
    const update = await setting(env, `UPDATE OR IGNORE printer
        SET owner = claimant, pairing = NULL, claimant = NULL, verification = NULL
        WHERE device = ? AND owner IS NULL AND claimant = ? AND verification = ? AND expires > ?
        RETURNING owner`, device, owner, verification, now).first()
    return update ? json({ state: 'linked' }) : json({ state: 'not-approved' }, 409)
}

export default {
    async fetch(request, env) {
        if (!HEX.test(env.SKILL_TOKEN || '') || !env.SKILL_ID) return json({}, 503)
        const path = new URL(request.url).pathname
        if (!paths.has(path)) return json({}, 404)
        if (request.method !== (path === '/socket' ? 'GET' : 'POST')) return json({}, 405)
        try {
            return await (path === '/alexa' ? fromAlexa(request, env) : fromPrinter(request, env, path))
        } catch {
            return json({}, 503)
        }
    },
    async scheduled(_event, env) {
        await setting(env, 'DELETE FROM printer WHERE owner IS NULL AND expires <= ?', Date.now()).run()
    },
}

export class PrinterConnection {
    constructor(state) {
        this.state = state
        this.pending = null
    }

    async fetch(request) {
        const path = new URL(request.url).pathname
        if (path === '/socket') {
            const [client, server] = Object.values(new WebSocketPair())
            for (const old of this.state.getWebSockets()) old.close(1000, 'Reconnected')
            this.state.acceptWebSocket(server)
            this.state.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong'))
            return new Response(null, { status: 101, webSocket: client, headers: {
                'sec-websocket-protocol': 'u1-voice',
            } })
        }
        if (path === '/disconnect') {
            for (const socket of this.state.getWebSockets()) socket.close(1000, 'Disconnected')
            this.finish(json({ state: 'offline' }))
            return json({ state: 'disconnected' })
        }
        if (path !== '/dispatch') return json({}, 404)
        if (this.pending) return json({ state: 'offline' })
        const socket = this.state.getWebSockets().find(ws => ws.readyState === 1)
        if (!socket) return json({ state: 'offline' })
        const envelope = await request.json()
        if (this.pending || socket.readyState !== 1) return json({ state: 'offline' })
        const id = crypto.randomUUID()
        const deadline = Date.now() + 4800
        return new Promise(resolve => {
            const timeout = setTimeout(() => this.finish(json({ state: 'offline' })), 4800)
            this.pending = { socket, id, resolve, timeout }
            try {
                socket.send(JSON.stringify({ id, deadline, envelope }))
            } catch {
                this.finish(json({ state: 'offline' }))
            }
        })
    }

    finish(response) {
        if (!this.pending) return
        const { resolve, timeout } = this.pending
        this.pending = null
        clearTimeout(timeout)
        resolve(response)
    }

    webSocketMessage(socket, message) {
        if (socket !== this.pending?.socket || typeof message !== 'string' || message.length > 65536) return
        try {
            const { id, result } = JSON.parse(message)
            if (id !== this.pending.id) return
            const response = result?.response
            const speech = response?.outputSpeech?.text
            const prompt = response?.reprompt?.outputSpeech?.text
            if (result?.version !== '1.0' || typeof response?.shouldEndSession !== 'boolean' ||
                typeof speech !== 'string' || speech.length > 4000) {
                this.finish(json({ state: 'offline' }))
                return
            }
            const clean = {
                outputSpeech: { type: 'PlainText', text: speech },
                shouldEndSession: response.shouldEndSession,
            }
            if (typeof prompt === 'string' && prompt.length <= 4000) {
                clean.reprompt = { outputSpeech: { type: 'PlainText', text: prompt } }
            }
            this.finish(json({ version: '1.0', response: clean }))
        } catch {
            this.finish(json({ state: 'offline' }))
        }
    }

    webSocketClose(socket) {
        if (socket === this.pending?.socket) this.finish(json({ state: 'offline' }))
    }

    webSocketError(socket) {
        this.webSocketClose(socket)
    }
}

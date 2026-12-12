'use strict'

const { createHmac } = require('node:crypto')
const { readFileSync } = require('node:fs')

const { broker, key } = JSON.parse(readFileSync(0, 'utf8'))
if (!/^https:\/\/[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev$/.test(broker) || !/^[0-9a-f]{64}$/.test(key)) process.exit(1)
const address = broker.replace('https:', 'wss:') + '/socket'
let delay = 1000
let busy = false

async function dispatch(socket, raw) {
    if (busy || typeof raw !== 'string' || Buffer.byteLength(raw) > 65536) return
    let message
    try {
        message = JSON.parse(raw)
    } catch {
        return
    }
    if (typeof message?.id !== 'string' || !Number.isSafeInteger(message.deadline) ||
        message.deadline <= Date.now() || message.deadline > Date.now() + 6000) return
    busy = true
    let result = null
    try {
        const body = JSON.stringify({ ...message.envelope, companionDeadline: message.deadline })
        const signature = createHmac('sha256', key).update(body).digest('hex')
        const response = await fetch('http://127.0.0.1:4547/u1-alexa/public-skill', {
            method: 'POST',
            headers: { 'content-type': 'application/json', 'x-u1-voice-signature': signature },
            body,
            redirect: 'error',
            signal: AbortSignal.timeout(Math.max(1, message.deadline - Date.now())),
        })
        if (response.ok) result = await response.json()
    } catch {
        // A lost response must not trigger another printer command.
    } finally {
        busy = false
    }
    try {
        if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ id: message.id, result }))
    } catch { /* The broker discards results for a closed connection. */ }
}

function connect() {
    const socket = new WebSocket(address, ['u1-voice', 'token.' + key])
    let reconnect
    let keepalive
    let lastPong
    const attemptExpiry = setTimeout(() => socket.close(), 10000)
    function schedule() {
        clearTimeout(attemptExpiry)
        clearInterval(keepalive)
        if (reconnect) return
        reconnect = setTimeout(connect, delay + Math.floor(Math.random() * 500))
        delay = Math.min(delay * 2, 60000)
    }
    socket.addEventListener('open', () => {
        clearTimeout(attemptExpiry)
        delay = 1000
        lastPong = Date.now()
        keepalive = setInterval(() => {
            if (socket.readyState !== WebSocket.OPEN) return
            if (Date.now() - lastPong > 55000) {
                socket.close()
                schedule()
            } else {
                socket.send('ping')
            }
        }, 25000)
    })
    socket.addEventListener('message', event => {
        if (event.data === 'pong') lastPong = Date.now()
        else void dispatch(socket, event.data)
    })
    socket.addEventListener('close', schedule)
    socket.addEventListener('error', schedule)
}

connect()

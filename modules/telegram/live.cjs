// Single outbound socket. The parent owns the camera and verifies Telegram.
const {createHash,createCipheriv,createDecipheriv,randomBytes} = require('node:crypto')
const exit = () => process.exit(0)
process.stdin.on('end',exit)
process.stdout.on('error',exit)
const input = process.stdin[Symbol.asyncIterator]()
let pending = Buffer.alloc(0)
async function read() {
  async function fill(size) {
    while (pending.length < size) {
      const {value,done} = await input.next()
      if (done) exit()
      pending = Buffer.concat([pending,value])
    }
  }
  await fill(4)
  const n = pending.readUInt32BE()
  if (n > 4194560) exit()
  await fill(n+4)
  const data = pending.subarray(4,n+4)
  pending = pending.subarray(n+4)
  return data
}
const tell = obj => process.stdout.write(JSON.stringify(obj)+'\n')
let timer
const timeout = ms => { clearTimeout(timer); timer = setTimeout(exit,ms) }
timeout(10000)
async function main() {
  const [origin,secret] = JSON.parse((await read()).toString())
  const key = Buffer.from(secret,'hex')
  const sid = createHash('sha256').update(key).digest('hex')
  const socket = new WebSocket(origin.replace(/^http/,'ws')+'/send/'+sid)
  socket.binaryType = 'arraybuffer'
  socket.onclose = socket.onerror = exit
  socket.onopen = () => { timeout(300000); tell('ready') }
  let seq=0, busy=false, next=0
  socket.onmessage = async ({data}) => {
    if (busy || !(data instanceof ArrayBuffer) || data.byteLength>9000 || data.byteLength<28) exit()
    busy=true
    timeout(15000)
    try {
      const bytes=Buffer.from(data)
      const open=createDecipheriv('aes-256-gcm',key,bytes.subarray(0,12))
      open.setAAD(Buffer.from('view:'+seq))
      open.setAuthTag(bytes.subarray(-16))
      const request=Buffer.concat([open.update(bytes.subarray(12,-16)),open.final()]).toString()
      if (seq===0) {
        tell({auth:request})
        if ((await read()).toString()!=='ok') exit()
        setTimeout(exit,1800000)
      } else if (!['next','light:on','light:off'].includes(request)) exit()
      if (Date.now()<next) await new Promise(resolve=>setTimeout(resolve,next-Date.now()))
      tell(!seq || request==='next' ? 'frame' : request)
      const jpeg=await read()
      next=Date.now()+Math.max(500,Math.ceil(jpeg.length/1024)) // ~1 MiB/s maximum
      const iv=randomBytes(12)
      const seal=createCipheriv('aes-256-gcm',key,iv)
      seal.setAAD(Buffer.from('frame:'+seq++))
      socket.send(Buffer.concat([iv,seal.update(jpeg),seal.final(),seal.getAuthTag()]))
      busy=false
      timeout(15000)
    } catch {exit()}
  }
}
main().catch(exit)

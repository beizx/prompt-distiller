import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { existsSync } from 'node:fs'

const local = fileURLToPath(new URL('./core/pd.py', import.meta.url))
const cli = existsSync(local) ? local : fileURLToPath(new URL('../plugins/prompt-distiller/core/pd.py', import.meta.url))
export function run(cmd, input = {}) {
  return new Promise((resolve,reject) => {
    const proc = execFile('python',['-X','utf8',cli,cmd],{ windowsHide:true,timeout:12000 },
      (err,out,stderr) => err ? reject(new Error(stderr.trim() || err.message)) : resolve(out.trim()))
    proc.stdin.on('error', () => {})
    proc.stdin.end(JSON.stringify(input))
  })
}

export function intercept(createUserMessage) {
  const seen = new WeakSet()
  let lastId
  return async ({messages},next) => {
    const result = await next()
    if (result.kind !== 'enter') return result
    const msg = messages?.findLast(m => m.source?.kind === 'user')
    if (!msg || seen.has(msg) || (msg.id && lastId === msg.id)) return result
    const first = msg.content?.find(c => c.type === 'text')
    const tag = first?.text?.match(/^[ \t]*#(文本|小说|图片|视频)#(?=\s|$)/u)
    if (!tag) return result
    seen.add(msg)
    lastId = msg.id
    try {
      // Only the command line, never the rest of a pasted document.
      const line = first.text.slice(tag[0].length,tag[0].length+1000).split(/[\r\n]/,1)[0].trim()
      const text = await run('hook',{prompt:tag[0]+' '+line})
      if (!text) return result
      const hint = createUserMessage({content:[{type:'text',text}],source:{kind:'prompt-distiller'}})
      return { ...result, messages:[...result.messages,hint] }
    } catch (err) {
      console.error('[提示词蒸馏器]',err.message)
      return result
    }
  }
}

export async function handle(req,res) {
  const host = req.headers.host || ''
  const send = (status,data) => {
    res.writeHead(status,{'content-type':'application/json; charset=utf-8','cache-control':'no-store'})
    res.end(JSON.stringify(data))
  }
  if (!/^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$/.test(host) ||
      !['127.0.0.1','::1','::ffff:127.0.0.1'].includes(req.socket.remoteAddress) ||
      req.headers['x-distiller']!=='settings' ||
      (req.headers.origin && !['http://'+host,'https://'+host].includes(req.headers.origin))) {
    return send(403,{error:'仅允许本地同源请求'})
  }
  try {
    if (req.method==='GET') return send(200,JSON.parse(await run('settings')))
    if (req.method!=='POST') return send(405,{error:'不支持该方法'})
    let body = ''
    req.setEncoding('utf8')
    for await (const part of req) {
      body += part
      if (body.length>8192) return send(413,{error:'请求过长'})
    }
    return send(200,JSON.parse(await run('configure',JSON.parse(body))))
  } catch (err) { send(400,{error:err.message}) }
}

import {intercept} from '../dsh/bridge.js'
import assert from 'node:assert/strict'
const check=intercept(x=>x)
const user=text=>({source:{kind:'user'},content:[{type:'text',text}]})
const enter=async messages=>(await check({messages},async()=>({kind:'enter',messages}))).messages
const msg=user('#小说# 介绍')
assert.equal((await enter([user('#文本# 对话')])).length,2)
assert.equal((await enter([user('提到 #文本#')])).length,1)
assert.equal((await enter([user('提到了 #图片#')])).length,1)
assert.equal((await enter([{...msg,source:{kind:'attachment'}}])).length,1)
assert.equal((await enter([msg,user('普通聊天')])).length,2)
assert.equal((await enter([msg])).length,2)
assert.equal((await enter([msg])).length,1)
assert.equal((await enter([user('#视频#')])).length,2)
assert.equal((await enter([user('#图片#')])).length,2)
console.log('DSH bridge passed')

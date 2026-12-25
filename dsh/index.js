import { createUserMessage } from '@deepseek-ai/dsh-llm'
import { intercept, handle } from './bridge.js'

export const name = 'dsh-prompt-distiller'
export const inject = ['agents']
export function apply(ctx) {
  ctx.on('agent/created',({agent}) => {
    agent.ctx.effect(() => agent.ctx.on('agent/pre-step',intercept(createUserMessage)),name)
  })
  ctx.inject(['webServer'],web => {
    web.effect(() => web.webServer.register({kind:'exact',path:'/plugins/'+name+'/settings',handler:handle}))
  })
}

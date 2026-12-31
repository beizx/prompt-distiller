window.__ModuleLoader__.load({
  id:'dsh-prompt-distiller',
  factory(require) {
    const React=require('react'), h=React.createElement, id='dsh-prompt-distiller'
    const url='/plugins/'+id+'/settings'
    const headers={'x-distiller':'settings','content-type':'application/json'}
    const title=()=>'提示词蒸馏器'
    function Icon({size=18}) {
      return h('svg',{width:size,height:size,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.8,strokeLinejoin:'round'},
        h('path',{d:'M3 4h18l-7 9v6l-4 2v-8z'}))
    }
    function Panel({close}={}) {
      const [data,set]=React.useState(null), [msg,tell]=React.useState('读取中…')
      const [pending,busy]=React.useState(false)
      async function sync(save) {
        busy(true)
        try {
          const res=await fetch(url,{headers,...(save?{method:'POST',body:JSON.stringify(data)}:{})})
          const obj=await res.json()
          if (!res.ok) throw Error(obj.error||res.status)
          set(obj)
          tell(save?'已保存，下次触发时生效。':'')
        } catch (err) {tell('设置读取或保存失败 · '+err.message)}
        finally {busy(false)}
      }
      React.useEffect(()=>{sync(false)},[])
      const field=(label,key,min,max)=>h('label',{style:{display:'grid',gap:7,fontSize:14,marginBottom:18}},label,
        h('input',{type:min?'number':'text',min,max,value:data[key],disabled:pending,
          onChange:e=>{set({...data,[key]:min?Number(e.target.value):e.target.value});tell('尚未保存')},
          style:{border:'1px solid #8887',padding:'10px 12px',borderRadius:8,background:'transparent',color:'inherit',font:'inherit',width:'100%',boxSizing:'border-box'}}))
      const toggle=(key,label)=>h('label',{style:{display:'flex',gap:8,marginBottom:14,cursor:'pointer'}},
          h('input',{type:'checkbox',checked:!!data[key],disabled:pending,onChange:e=>{set({...data,[key]:e.target.checked});tell('尚未保存')}}),label)
      const choice=(label,key,items)=>h('label',{style:{display:'flex',gap:12,marginBottom:14}},label,
        h('select',{value:data[key],disabled:pending,onChange:e=>{set({...data,[key]:e.target.value,...(key==='review_provider'?{review_model:'',bailian_review:false,text_review:false,video_review:false}:{})});tell('尚未保存')}},
          Object.entries(items).map(([value,text])=>h('option',{key:value,value},text))))
      const section=name=>h('h3',{style:{fontSize:15,fontWeight:650,borderTop:'1px solid #8884',padding:'17px 0 12px',margin:0}},name)
      return h('div',{style:{height:'100%',overflow:'auto',color:'inherit'}},
        h('div',{style:{maxWidth:600,margin:'0 auto',padding:'22px 22px 0'}},
          close&&h('button',{type:'button',onClick:close,'aria-label':'关闭蒸馏设置',style:{float:'right',fontSize:20}},'×'),
          h('h2',{style:{fontWeight:680,fontSize:20}},title()),h('p',{style:{opacity:.7,fontSize:13,margin:'6px 0 20px'}},'与 Codex 共用设置 · 可在口令后写「相似 90%」，只说「和原图相似」会先询问比例。'),
          data&&h('div',null,
            h('label',{style:{display:'flex',gap:8,marginBottom:22}},h('input',{type:'checkbox',checked:data.enabled,disabled:pending,onChange:e=>{set({...data,enabled:e.target.checked});tell('尚未保存')}}),'启用三个口令'),
            field('默认根目录 · 下方独立目录留空时使用','output'),
            section('#文本#　人格与表达风格'),
            field('文本保存目录 · 可留空','text_output'),
            choice('文本目标','text_goal',{"auto": "按本次要求", "persona": "人物与关系", "style": "文风仿写", "dialogue": "对白与语气", "outline": "叙事结构"}),
            field('提取维度','novel'),
            h('label',{style:{display:'flex',gap:16,marginBottom:18}},'文本采样',
              h('select',{value:data.mode,style:{background:'Canvas',color:'CanvasText',borderRadius:6,padding:4},disabled:pending,onChange:e=>{set({...data,mode:e.target.value});tell('尚未保存')}},
                h('option',{value:'auto'},'自动（长篇自适应）'),h('option',{value:'adaptive'},'自适应深度'),h('option',{value:'staged'},'固定分期'),h('option',{value:'flat'},'普通采样'))),
            field('每人首轮取样 · 三期共用（400 至 6000）','budget',400,6000),
            section('#图片#　画风与构图'),
            field('图片保存目录 · 可留空','image_output'),
            choice('目标模型','target_model',{auto:'通用',krea2:'Krea 2',moss:'MOSS Image',sdxl:'SDXL',anima:'Anima'}),
            choice('提取范围','image_scope',{auto:'按本次要求',match:'贴近原图',style:'纯画风',character:'纯角色',replace:'替换主体或场景'}),
            choice('多图处理','multi_image',{"auto": "按本次要求", "separate": "逐张独立提取", "common": "只取共同画风", "mix": "分图指定角色和画风"}),
            data.target_model==='anima' && data.image_scope!=='character' && choice('画师模式','artist_mode',{auto:'自动匹配并融合',description:'仅画风描述',tag:'仅画师标签',hybrid:'标签与画风融合'}),
            data.target_model==='anima' && data.image_scope!=='character' && field('画师标签 · 留空自动匹配，最多 3 个，用逗号分隔','artist_names'),
            toggle('local_loras','按底模筛选本地 LoRA'),
            toggle('metadata','读取生成参数和工作流提示词'),toggle('palette','提取五种主色'),
            field('图片提取维度','image'),
            section('#视频#　动作与镜头'),
            field('视频保存目录 · 可留空','video_output'),
            choice('视频目标','video_goal',{"full": "动作、镜头与画风", "motion": "主体动作", "camera": "运镜与构图", "shots": "逐镜分镜"}),
            toggle('contact_sheet','生成带时间码的抽帧总览'),
            toggle('smart_frames','优先画面变化，跳过重复帧'),
            field('视频提取维度','video'),
            field('每段抽帧上限（2 至 24）','frames',2,24),
            section('三级复核'),
            h('p',{style:{marginBottom:14}},'当前对话提炼，外部模型校对文字，当前对话回看原素材。每份发送一次草稿，可能计费。关闭时可在口令中指定本次三级复核。'),
            choice('复审服务','review_provider',{"bailian": "阿里百炼", "openai": "OpenAI", "anthropic": "Claude", "gemini": "Gemini", "deepseek": "DeepSeek 官方", "zhipu": "智谱", "moonshot": "Kimi", "doubao": "豆包 / 火山方舟", "siliconflow": "硅基流动", "openrouter": "OpenRouter", "custom": "自定义兼容接口"}),
            field('模型 ID · '+({"bailian": "deepseek-v4.1-flash-1214 · DASHSCOPE_API_KEY", "openai": "gpt-4.1-mini · OPENAI_API_KEY", "anthropic": "claude-sonnet-4-6 · ANTHROPIC_API_KEY", "gemini": "gemini-2.5-flash · GEMINI_API_KEY", "deepseek": "deepseek-chat · DEEPSEEK_API_KEY", "zhipu": "glm-4-flash · ZHIPU_API_KEY", "moonshot": "moonshot-v1-8k · MOONSHOT_API_KEY", "doubao": "必填 · ARK_API_KEY", "siliconflow": "Qwen/Qwen3-32B · SILICONFLOW_API_KEY", "openrouter": "openai/gpt-4.1-mini · OPENROUTER_API_KEY", "custom": "必填 · PD_REVIEW_API_KEY + PD_REVIEW_URL"})[data.review_provider],'review_model'),
            toggle('text_review','文本自动复核'),
            toggle('bailian_review','图片自动复核'),
            toggle('video_review','视频自动复核')),
          h('div',{style:{position:'sticky',bottom:0,padding:'12px 0',backdropFilter:'blur(20px)',display:'flex',alignItems:'center',gap:10}},
            h('button',{type:'button',disabled:pending,onClick:()=>sync(!!data),style:{border:0,padding:'10px 20px',borderRadius:8,background:'#20675c',color:'white',cursor:'pointer',flexShrink:0}},data?'保存设置':'重新加载'),
            h('span',{role:'status',style:{fontSize:13}},msg))))
    }
    function SideButton() {
      const [show,open]=React.useState(false)
      const drawer=React.useRef(null)
      React.useEffect(()=>{
        if (!show) return
        const node=drawer.current
        document.body.appendChild(node)
        const esc=e=>{ if(e.key==='Escape')open(false) }
        window.addEventListener('keydown',esc)
        return ()=>{window.removeEventListener('keydown',esc);node.remove()}
      },[show])
      if(!drawer.current) drawer.current=document.createElement('div')
      const portal=require('react-dom').createPortal
      return h(React.Fragment,null,
        h('button',{type:'button',title:'蒸馏设置','aria-label':'蒸馏设置',onClick:()=>open(!show),style:{cursor:'pointer',display:'inline-flex',alignItems:'center',padding:6}},h(Icon,{})),
        show&&portal(h('aside',{'aria-label':'提示词蒸馏设置',style:{position:'fixed',right:0,top:0,bottom:0,width:'min(394px,100vw)',zIndex:10000,background:'Canvas',color:'CanvasText',boxShadow:'-8px 0 38px #0002'}},h(Panel,{close:()=>open(false)})),drawer.current))
    }
    function apply(ctx) {
      function add(name,props,component) {
        ctx.slots.inject(name,()=>ctx.slots.register({name,...props},component))
      }
      add('main',{key:id,inject:()=>({})},Panel)
      add('sidebar.panellist',{id,order:62,label:title},Icon)
      add('settings.section',{id,order:62,label:title,inject:()=>({})},Panel)
      add('settings.section.icon',{id},Icon)
      add('conversation.input.left',{id,key:id,order:70,inject:()=>({})},SideButton)
    }
    return {name:id,inject:['slots'],apply}
  }
})

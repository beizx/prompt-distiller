codexPlus.extension((ctx) => {
  const title = '提示词蒸馏器';
  const icon = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="M8 3h8M10 3v6L4 18a2 2 0 0 0 2 3h12a2 2 0 0 0 2-3l-6-9V3M8 13h8M10 17h1"/></svg>';
  const key = 'prompt-distiller.sidebar.v1';
  const rail = '[data-codex-plus-ext-rail]';
  const custom = '[data-codex-plus-customize]';
  const nav = '#codex-plus-sidebar-nav';

  function readState() {
    let value;
    try { value = JSON.parse(localStorage.getItem(key)); } catch {}
    return { hidden: value?.hidden === true, slot: Number.isInteger(value?.slot) ? Math.max(0,value.slot) : 3 };
  }

  // 2.9.19 的内置拖动按 children 下标写回。新增行始终放在 DOM 末尾，
  // 仅记录插入位置，内置项之间换位仍交给原处理器保存。
  function mountGroup(group, state, save) {
    const rows = [...group.children];
    const handlers = new Map(rows.map(r => [r.lastElementChild, r.lastElementChild?.__codexPlusMove]));
    if (!rows.length || [...handlers.values()].some(fn => typeof fn !== 'function')) return;
    const row = document.createElement('div');
    row.dataset.pdRow = '';
    row.innerHTML = `<button type="button" role="checkbox" aria-label="提示词蒸馏器">
      <span class="flex min-w-0 items-center gap-nav-row-content text-base flex-1">
        <span class="codex-plus-sidebar-nav-icon" aria-hidden="true">`+icon+`</span>
        <span class="truncate">提示词蒸馏器</span>
      </span></button><button type="button" aria-label="调整顺序 提示词蒸馏器">⠿</button>`;
    const toggle = row.firstElementChild;
    toggle.className = rows[0].firstElementChild.className;
    for (const node of [row, ...row.children]) node.dataset.codexPlusExt = 'sidebar';
    toggle.onclick = event => {
      event.stopPropagation();
      state.hidden = !state.hidden;
      save();
    };
    group.append(row);
    const slot = () => Math.min(rows.length, state.slot);
    function visual() {
      const result = [...group.children].filter(r => r !== row);
      result.splice(slot(), 0, row);
      return result;
    }
    function move(item, target) {
      const all = visual();
      const index = all.indexOf(item);
      if (index < 0 || index === target || target < 0 || target >= all.length) return;
      all.splice(target, 0, ...all.splice(index, 1));
      if (item !== row) {
        const grip = item.lastElementChild;
        const delta = all.filter(r => r !== row).indexOf(item) - [...group.children].indexOf(item);
        for (let i=0; i<Math.abs(delta); i++) {
          handlers.get(grip)(new KeyboardEvent('keydown', {key: delta < 0 ? 'ArrowUp' : 'ArrowDown'}));
        }
      }
      state.slot = all.indexOf(row);
      save();
    }
    for (const item of [...rows, row]) {
      const grip = item.lastElementChild;
      grip.__codexPlusMove = event => {
        if (!['ArrowUp','ArrowDown'].includes(event.key)) return;
        event.preventDefault();
        event.stopPropagation();
        move(item, visual().indexOf(item) + (event.key === 'ArrowUp' ? -1 : 1));
        grip.focus();
      };
    }
    let drag;
    const down = e => {
      const item = visual().find(r => r.lastElementChild.contains(e.target));
      if (!item || e.button !== 0 || drag) return;
      e.stopPropagation();
      group.setPointerCapture(e.pointerId);
      drag = {item, id:e.pointerId};
    };
    const slide = e => {
      if (drag?.id !== e.pointerId) return;
      const target = visual().findIndex(r => r.getBoundingClientRect().bottom > e.clientY);
      move(drag.item, target < 0 ? rows.length : target);
    };
    const release = e => { if (drag?.id === e.pointerId) drag = null; };
    group.addEventListener('pointerdown',down,true);
    group.addEventListener('pointermove',slide);
    group.addEventListener('lostpointercapture',release);
    return {
      group, row,
      update() {
        const value = String(!state.hidden);
        if (toggle.getAttribute('aria-checked') !== value) toggle.setAttribute('aria-checked',value);
      },
      dispose() {
        group.removeEventListener('pointerdown',down,true);
        group.removeEventListener('pointermove',slide);
        group.removeEventListener('lostpointercapture',release);
        for (const [grip,fn] of handlers) grip.__codexPlusMove = fn;
        row.remove();
      }
    };
  }

  function integrate() {
    const state = readState();
    const style = document.createElement('style');
    style.dataset.codexPlusExt = 'prompt-distiller';
    document.head.append(style);
    let mounted, frame;
    function save() {
      try { localStorage.setItem(key, JSON.stringify(state)); }
      catch { ctx.toast('无法保存侧栏偏好，本次设置仅当前窗口有效'); }
      sync();
    }
    function sync() {
      const group = document.querySelector(custom);
      if (mounted && (mounted.group !== group || !mounted.row.isConnected)) {
        mounted.dispose();
        mounted = null;
      }
      if (group && !mounted) mounted = mountGroup(group, state, save);
      mounted?.update();
      const count = document.querySelectorAll(nav+' > [data-codex-plus-sidebar-entry][style*="order"]').length || 3;
      const pos = Math.min(count,state.slot);
      const own = rail+':is([aria-label="'+title+'"],:has(> [aria-label="'+title+'"]))';
      const hiddenByOther = document.getElementById('codex-plus-ext-hide-codexpp-sidebar')?.textContent.includes(nav);
      // 相同的 order 按 DOM 顺序排列，拓展入口排在同值的内置项后。
      let css = own+'{order:'+(pos-count-1)+'!important;'+(state.hidden?'display:none!important;':'')+'}'+
        '.sidebar-navigation[style*="--codex-plus-sidebar-rows"]:has([data-pd-row]){--sidebar-customization-row-count:calc(var(--codex-plus-sidebar-rows) + 1)!important}'+
        custom+':has(>[data-pd-row]){display:flex;flex-direction:column}'+
        custom+' > [data-pd-row]{order:-1}'+
        custom+':has(>[data-pd-row]) > :nth-child(-n+'+pos+'):not([data-pd-row]){order:-2}';
      if (hiddenByOther && !state.hidden) {
        css += nav+':has(>'+rail+' > [aria-label="'+title+'"]){display:flex!important}'+nav+':has(>'+rail+' > [aria-label="'+title+'"]) > :not('+own+'){display:none!important}';
      }
      if (style.textContent !== css) style.textContent = css;
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(() => { frame = 0; sync(); });
    }
    function storage(e) {
      if (!e.key || e.key === key) { Object.assign(state,readState()); schedule(); }
    }
    const observer = new MutationObserver(schedule);
    observer.observe(document.body,{childList:true,subtree:true});
    observer.observe(document.head,{childList:true,subtree:true});
    window.addEventListener('storage',storage);
    sync();
    return () => {
      observer.disconnect();
      window.removeEventListener('storage',storage);
      cancelAnimationFrame(frame);
      mounted?.dispose();
      style.remove();
    };
  }

  async function render({container}) {
    const root = document.createElement('div');
    root.className = 'pd-view';
    root.innerHTML = `<style>
      .pd-view {--pd-line:color-mix(in srgb,currentColor 14%,transparent);--pd-tint:color-mix(in srgb,currentColor 4%,transparent);max-width:760px;margin:auto;padding:24px clamp(16px,4vw,46px) 60px;font-size:14px;line-height:1.55;user-select:text}
      .pd-view :is(input,select,button){font:inherit;color:inherit;accent-color:#1780dc}
      .pd-view :is(h2,h3,p){margin:0}
      .pd-view h2 {font-size:23px;font-weight:600;letter-spacing:-.03em}
      .pd-view h3 {font-size:15px;font-weight:600;margin:24px 0 10px}
      .pd-view small,.pd-view p{font-size:13px;opacity:.72}
      .pd-view .pd-line,.pd-view header {display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
      .pd-view .pd-line {padding:12px 0}
      .pd-view .pd-switch {display:flex;align-items:center;gap:8px;cursor:pointer}
      .pd-view input[type=checkbox]{width:16px;height:16px;margin:0}
      .pd-view input:not([type=checkbox]),.pd-view select{box-sizing:border-box;display:block;border:1px solid var(--pd-line);background:var(--pd-tint);border-radius:8px;width:100%;padding:8px 10px;margin-top:6px}
      .pd-view select option {background:Canvas;color:CanvasText}
      .pd-view .pd-pair {display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-bottom:14px}
      .pd-view button {cursor:pointer;border-radius:8px;padding:7px 14px;background:var(--pd-tint)}
      .pd-view button:hover{filter:brightness(.93)}
      .pd-view button[aria-pressed=true]{background:var(--pd-line);font-weight:600}
      .pd-view button[type=submit]{background:#126cc5;color:white;font-weight:500}
      .pd-view button:disabled {opacity:.5;cursor:default}
      .pd-view form {margin-top:22px}
      .pd-view fieldset {margin:0;padding:0;border:0;min-width:0}
      .pd-view .pd-tabs {display:flex;gap:6px;margin:22px 0 16px;border-top:1px solid var(--pd-line);padding-top:20px;flex-wrap:wrap}
      .pd-view .pd-tabs button {flex:auto}
      .pd-view [hidden] {display:none!important}
      .pd-view footer {display:flex;align-items:center;justify-content:flex-end;gap:14px;border-top:1px solid var(--pd-line);margin-top:18px;padding:16px 0}
      .pd-view [role=status]{font-size:13px;overflow-wrap:anywhere}
      .pd-view details{border-top:1px solid var(--pd-line);padding:12px 0}
      .pd-view summary{cursor:pointer;overflow-wrap:anywhere}
      .pd-view details div{white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}
    </style>
    <form>
      <fieldset disabled>
        <header><h2>蒸馏设置</h2><label class="pd-switch"><input name="enabled" type="checkbox">启用聊天口令</label></header>
        <p>在消息开头输入口令，空一格后附上文件路径或上传附件。可写「画风相似 90%」。只说「和原图相似」时会先询问比例。</p>
        <h3><label for="pd-output">默认根目录</label></h3>
        <input id="pd-output" name="output" maxlength="300" required>
        <small>各类型可单独设置保存目录。留空时使用默认根目录下的分类文件夹。</small>
        <div class="pd-tabs">
          <button type="button" data-kind="novel">#文本#</button>
          <button type="button" data-kind="image">#图片#</button>
          <button type="button" data-kind="video">#视频#</button>
          <button type="button" data-kind="review">三级复核</button>
        </div>
        <section data-for="novel">
          <label style="display:block;margin-bottom:14px">文本保存目录<input name="text_output" maxlength="300" placeholder="留空使用默认根目录下的「人格」"></label>
          <label style="display:block;margin-bottom:14px">文本目标<select name="text_goal"><option value="auto">按本次要求</option><option value="persona">人物与关系</option><option value="style">文风仿写</option><option value="dialogue">对白与语气</option><option value="outline">叙事结构</option></select></label>
          <div class="pd-pair"><label>人格蒸馏模式<select name="mode"><option value="auto">自动 · 长篇加深</option><option value="adaptive">自适应深度</option><option value="staged">固定分期</option><option value="flat">普通采样</option></select></label>
          <label>每人首轮取样字数<input name="budget" type="number" min="400" max="6000" required></label></div>
          <label>文本提取重点<input name="novel" maxlength="300" required></label>
          <div class="pd-line"><small>支持粘贴、TXT、Markdown、EPUB、DOCX、文字 PDF、SRT 和 VTT。提取人物时可分期选人。</small></div>
        </section>
        <section data-for="image" hidden>
          <label style="display:block;margin-bottom:14px">图片保存目录<input name="image_output" maxlength="300" placeholder="留空使用默认根目录下的「图片」"></label>
          <div class="pd-pair">
            <label>目标模型<select name="target_model"><option value="auto">通用 · 按本次要求</option><option value="krea2">Krea 2</option><option value="moss">MOSS Image</option><option value="sdxl">SDXL</option><option value="anima">Anima</option></select></label>
            <label>提取范围<select name="image_scope"><option value="auto">按本次要求</option><option value="match">贴近原图</option><option value="style">纯画风</option><option value="character">纯角色</option><option value="replace">替换主体或场景</option></select></label>
          </div>
          <div class="pd-artists" hidden>
            <div class="pd-pair">
              <label>画师模式<select name="artist_mode"><option value="auto">自动匹配并融合</option><option value="description">仅画风描述</option><option value="tag">仅画师标签</option><option value="hybrid">标签与画风融合</option></select></label>
              <label>指定画师 · 可留空<input name="artist_names" maxlength="240" autocomplete="off" placeholder="@fuzichoco, @teffish"></label>
            </div>
            <small>留空按画风匹配。最多 3 个标签，用逗号分隔。候选只表示风格接近。</small>
          </div>
          <label style="display:block;margin-bottom:14px">多图处理<select name="multi_image"><option value="auto">按本次要求</option><option value="separate">逐张独立提取</option><option value="common">只取共同画风</option><option value="mix">分图指定角色和画风</option></select></label>
          <div class="pd-line"><label class="pd-switch"><input name="local_loras" type="checkbox">按底模筛选本地 LoRA</label>
          </div>
          <label style="display:block;margin-top:14px">图片提取重点<input name="image" maxlength="300" required></label>
          <small>把 ComfyUI.md 交给 AI，替换主体或场景生成同风格图片。</small><div class="pd-line"><label class="pd-switch"><input name="palette" type="checkbox">统计主色</label>
          <label class="pd-switch"><input name="metadata" type="checkbox">读取内嵌生成参数</label></div>
        </section>
        <section data-for="video" hidden>
          <label style="display:block;margin-bottom:14px">视频保存目录<input name="video_output" maxlength="300" placeholder="留空使用默认根目录下的「视频」"></label>
          <label style="display:block;margin-bottom:14px">视频目标<select name="video_goal"><option value="full">动作、镜头与画风</option><option value="motion">主体动作</option><option value="camera">运镜与构图</option><option value="shots">逐镜分镜</option></select></label>
          <div class="pd-pair"><label>抽帧上限（2 至 24）<input type="number" name="frames" min="2" max="24" required></label>
          <label class="pd-switch"><input name="smart_frames" type="checkbox">智能选帧</label></div>
          <label class="pd-switch" style="margin-bottom:14px"><input name="contact_sheet" type="checkbox">生成带时间码的抽帧总览</label>
          <label>视频提取重点<input name="video" maxlength="300" required></label><small>可附 SRT 或 VTT 字幕。提供分镜时间段时另存分镜表和 SRT 镜头说明。</small>
        </section>
        <section data-for="review" hidden>
          <h3>自动复核哪些内容</h3>
          <small>当前对话提炼 → 所选模型校对文字 → 当前对话回看原素材。每份发送一次提示词草稿，可能计费。关闭时仍可在口令中指定「本次三级复核」。</small>
          <div class="pd-line">
            <label class="pd-switch"><input name="text_review" type="checkbox">文本</label>
            <label class="pd-switch"><input name="bailian_review" type="checkbox">图片</label>
            <label class="pd-switch"><input name="video_review" type="checkbox">视频</label>
          </div>
          <div class="pd-pair"><label>复审服务<select name="review_provider"><option value="bailian" data-model="deepseek-v4.1-flash-1214" data-key="DASHSCOPE_API_KEY">阿里百炼</option><option value="openai" data-model="gpt-4.1-mini" data-key="OPENAI_API_KEY">OpenAI</option><option value="anthropic" data-model="claude-sonnet-4-6" data-key="ANTHROPIC_API_KEY">Claude</option><option value="gemini" data-model="gemini-2.5-flash" data-key="GEMINI_API_KEY">Gemini</option><option value="deepseek" data-model="deepseek-chat" data-key="DEEPSEEK_API_KEY">DeepSeek 官方</option><option value="zhipu" data-model="glm-4-flash" data-key="ZHIPU_API_KEY">智谱</option><option value="moonshot" data-model="moonshot-v1-8k" data-key="MOONSHOT_API_KEY">Kimi</option><option value="doubao" data-model="" data-key="ARK_API_KEY">豆包 / 火山方舟</option><option value="siliconflow" data-model="Qwen/Qwen3-32B" data-key="SILICONFLOW_API_KEY">硅基流动</option><option value="openrouter" data-model="openai/gpt-4.1-mini" data-key="OPENROUTER_API_KEY">OpenRouter</option><option value="custom" data-model="" data-key="PD_REVIEW_API_KEY">自定义兼容接口</option></select></label>
          <label>模型 ID<input name="review_model" maxlength="128" autocomplete="off"></label></div>
          <small class="pd-key-info"></small>
          <small style="display:block;margin-top:8px">切换服务会关闭三个开关。完成后在本机提示词库展开「复核记录」，可查看依据、原文与改动。</small>
        </section>
      </fieldset>
      <footer><span role="status">正在读取…</span><button type="button" class="pd-retry" hidden>重新读取</button><button type="submit" disabled>保存设置</button></footer>
    </form>
    <div class="pd-line"><strong>本机提示词库</strong><button type="button" class="pd-load">查看最近记录</button></div>
    <div class="pd-pair">
      <label>搜索标题或中英文内容<input type="search" class="pd-query" maxlength="100" placeholder="输入关键词后按回车"></label>
      <label>分类<select class="pd-category"><option value="">全部</option><option>文本</option><option>图片</option><option>视频</option></select></label>
    </div>
    <div class="pd-history"></div>
    <div class="pd-line pd-pages" hidden><button class="pd-prev" type="button">上一页</button><button class="pd-next" type="button">下一页</button></div>`;
    container.replaceChildren(root);
    const $ = s => root.querySelector(s);
    const form = $('form'), status = $('[role=status]'), submit = $('[type=submit]');
    const retry = $('.pd-retry');
    retry.onclick = () => apply();
    const message = err => String(err.message || err).split(/\n|\s+at (?:file:|ChildProcess\.|node:)/)[0].replace(/^(Error: )+/, '');
    const controls = [...form.querySelectorAll('[name]')];
    const tabs = [...root.querySelectorAll('[data-kind]')];
    function choose(kind) {
      for (const t of tabs) t.setAttribute('aria-pressed',String(t.dataset.kind === kind));
      for (const s of root.querySelectorAll('[data-for]')) s.hidden = s.dataset.for !== kind;
    }
    for (const t of tabs) t.onclick = () => choose(t.dataset.kind);
    choose('novel');
    form.addEventListener('invalid',e => {
      const panel = e.target.closest('[data-for]');
      if (panel && form.querySelector(':invalid:not(fieldset)') === e.target) choose(panel.dataset.for);
    },true);
    function showArtists() {
      $('.pd-artists').hidden = form.elements.target_model.value !== 'anima' || form.elements.image_scope.value === 'character';
    }
    form.elements.target_model.onchange = form.elements.image_scope.onchange = showArtists;
    const provider = form.elements.review_provider;
    const model = form.elements.review_model;
    function showProvider() {
      const opt = provider.selectedOptions[0];
      if (!opt) return;
      model.placeholder = opt.dataset.model || '必填 · 模型或接入点 ID';
      model.required = !opt.dataset.model;
      $('.pd-key-info').textContent = provider.value === 'bailian' ?
        '可沿用百炼联网插件的加密凭据，或配置 DASHSCOPE_API_KEY。' :
        provider.value === 'custom' ? '环境变量 PD_REVIEW_URL 填完整接口地址，PD_REVIEW_API_KEY 填密钥。本机可免密。' :
        '密钥使用环境变量 ' + opt.dataset.key + '，请勿填入模型 ID。';
    }
    provider.onchange = () => {
      model.value = '';
      for (const key of ['text_review','bailian_review','video_review']) form.elements[key].checked = false;
      showProvider();
    };
    form.oninput = () => { status.textContent = '有未保存的更改'; };
    async function apply(data) {
      retry.hidden = true;
      if (!data) status.textContent = '正在读取…';
      submit.disabled = $('fieldset').disabled = true;
      try {
        const result = data ? await ctx.backend.call('configure',data) : await ctx.backend.call('settings');
        for (const el of controls) {
          if (el.type === 'checkbox') el.checked = result[el.name];
          else el.value = result[el.name];
        }
        showArtists();
        showProvider();
        status.textContent = data ? '已保存，下次提取生效' : '';
        $('.pd-history').replaceChildren();
        $('.pd-pages').hidden = true;
      } catch (err) {
        status.textContent = message(err);
        if (!data) {
          retry.hidden = false;
          return;
        }
      }
      submit.disabled = $('fieldset').disabled = false;
    }
    form.onsubmit = e => {
      e.preventDefault();
      const data = {};
      for (const el of controls) data[el.name] = el.type === 'checkbox' ? el.checked :
        el.type === 'number' ? el.valueAsNumber : el.value.trim();
      status.textContent = '正在保存…';
      apply(data);
    };
    const load = $('.pd-load'), history = $('.pd-history');
    const query=$('.pd-query'), filter=$('.pd-category');
    let page=1, request=0;
    function copyButton(text, label) {
      const btn=document.createElement('button');
      btn.type='button';
      btn.textContent=label;
      btn.onclick=async () => {
        try {
          await navigator.clipboard.writeText(text);
          btn.textContent='已复制';
        } catch {
          const area=document.createElement('textarea');
          area.readOnly=true;
          area.value=text;
          btn.after(area);
          area.focus();
          area.select();
          area.onblur=()=>area.remove();
          btn.textContent='已选中，按 Ctrl+C';
        }
        setTimeout(()=>{btn.textContent=label;},1600);
      };
      return btn;
    }
    function addTemplate(block,card) {
      // Only expose editable content slots. User-supplied values are always plain text.
      const pattern=/\{\{\s*([\w.-]+)\s*\}\}/g;
      const keys=[...new Set([...(card.template||'').matchAll(pattern)].map(m=>m[1]))];
      const names=new Map([['subject','主体'],['action','动作'],['scene','场景']]);
      const modes={tag:'仅画师标签',description:'仅画风描述',hybrid:'标签与画风融合'};
      const options=Object.keys(modes).filter(k=>typeof card.variants?.[k]==='string');
      if ((!keys.length && !options.length) || keys.some(k=>!names.has(k))) return;
      const selector=document.createElement('select');
      if (options.length) {
        selector.className='pd-variant';
        selector.setAttribute('aria-label','Anima 提示词方案');
        for (const k of options) selector.add(new Option(modes[k],k));
        selector.value=options.includes(card.mode)?card.mode:options[0];
        selector.onchange=sync;
        const note=document.createElement('small');
        note.textContent='Anima · '+card.hint;
        block.append(note,selector);
      }
      const fields=new Map(), group=document.createElement('div');
      group.className='pd-pair';
      const out=document.createElement('div'), actions=document.createElement('div');
      const reset=document.createElement('button');
      reset.type='button';
      reset.textContent='还原变量';
      function sync() {
        const complete=keys.every(k=>fields.get(k).value.trim());
        const template=options.length?card.variants[selector.value]:card.template;
        out.textContent=template.replace(pattern,(_,k)=>fields.get(k)?.value.trim() || '{{'+k+'}}');
        actions.replaceChildren();
        if (keys.length) actions.append(reset);
        if (complete && !out.textContent.includes('{{')) actions.append(copyButton(out.textContent,'复制新提示词'));
      }
      for (const k of keys) {
        const label=document.createElement('label'),input=document.createElement('input');
        label.textContent=names.get(k)+' · 英文';
        input.type='text';
        input.autocomplete='off';
        input.oninput=sync;
        fields.set(k,input);
        label.append(input);
        group.append(label);
      }
      reset.onclick=()=>{
        for (const [k,field] of fields) field.value=card.values?.[k]||'';
        sync();
      };
      reset.onclick();
      const note=document.createElement('small');
      note.textContent='试换英文模板变量，仅更新下方预览，原记录不变。';
      out.className='pd-rendered';
      if (keys.length) block.append(note,group);
      block.append(out,actions);
    }
    async function search(next=1) {
      const id=++request;
      load.disabled=true;
      $('.pd-pages').hidden=true;
      history.textContent='正在读取…';
      try {
        const options={query:query.value,category:filter.value,page:next};
        const cards=await ctx.backend.call('recent',options);
        if (id!==request) return;
        page=next;
        history.textContent=cards.length ? '第 '+page+' 页 · '+cards.length+' 份，展开可复制全文' : '没有匹配记录。';
        for (const c of cards) {
          const block=document.createElement('details');
          const heading=document.createElement('summary');
          heading.textContent=c.date+' · '+c.category+'　'+c.title+
            (Number.isFinite(c.similarity)?' · 目标 '+c.similarity+'%':'');
          block.append(heading);
          const row=document.createElement('div');
          row.className='pd-line';
          for (const [label,value] of [['复制中文',c.zh],['复制英文',c.en],['复制画风',c.style],['复制短版',c.short],['复制负向词',c.negative]]) {
            if (value) row.append(copyButton(value,label));
          }
          block.append(row);
          if (c.audit) {
            const review=document.createElement('details');
            const label=document.createElement('summary');
            const content=document.createElement('div');
            label.textContent='复核记录';
            content.textContent=c.audit;
            review.append(label,content);
            block.append(review);
          }
          addTemplate(block,c);
          for (const value of [c.zh,c.en]) {
            const node=document.createElement('div');
            node.textContent=value;
            block.append(node);
          }
          history.append(block);
        }
        $('.pd-pages').hidden=page===1 && cards.length<30;
        $('.pd-prev').disabled=page===1;
        $('.pd-next').disabled=cards.length<30;
        load.textContent='刷新记录';
      } catch (err) { if (id===request) history.textContent=message(err); }
      finally { if (id===request) load.disabled=false; }
    }
    load.onclick=()=>search();
    filter.onchange=()=>search();
    query.onkeydown=e=>{ if(e.key==='Enter' && !e.isComposing) search(); };
    query.onsearch=()=>{ if(!query.value) search(); };
    $('.pd-prev').onclick=()=>search(page-1);
    $('.pd-next').onclick=()=>search(page+1);
    await apply();
  }

  ctx.registerPage({title,icon,render}, {navLabel:title,icon});
  ctx.effect(integrate);
});

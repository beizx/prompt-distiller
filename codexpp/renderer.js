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
        <p>在消息开头输入口令，空一格后附上文件路径或上传附件。</p>
        <h3><label for="pd-output">默认根目录</label></h3>
        <input id="pd-output" name="output" maxlength="300" required>
        <small>各类型可单独设置保存目录。留空时使用默认根目录下的分类文件夹。</small>
        <div class="pd-tabs">
          <button type="button" data-kind="novel">#文本#</button>
          <button type="button" data-kind="image">#图片#</button>
          <button type="button" data-kind="video">#视频#</button>
        </div>
        <section data-for="novel">
          <label style="display:block;margin-bottom:14px">文本保存目录<input name="text_output" maxlength="300" placeholder="留空使用默认根目录下的「人格」"></label>
          <div class="pd-pair"><label>人格蒸馏模式<select name="mode"><option value="auto">自动 · 长篇加深</option><option value="adaptive">自适应深度</option><option value="staged">固定分期</option><option value="flat">普通采样</option></select></label>
          <label>每人首轮取样字数<input name="budget" type="number" min="400" max="6000" required></label></div>
          <label>文本提取重点<input name="novel" maxlength="300" required></label>
          <div class="pd-line"><small>支持粘贴、TXT、Markdown 和 EPUB。多人文本先选人，普通文本可提取表达风格。</small></div>
        </section>
        <section data-for="image" hidden>
          <label style="display:block;margin-bottom:14px">图片保存目录<input name="image_output" maxlength="300" placeholder="留空使用默认根目录下的「图片」"></label>
          <div class="pd-pair">
            <label>目标模型<select name="target_model"><option value="auto">通用 · 按本次要求</option><option value="krea2">Krea 2</option><option value="moss">MOSS Image</option><option value="sdxl">SDXL</option></select></label>
            <label>提取范围<select name="image_scope"><option value="auto">按本次要求</option><option value="match">贴近原图</option><option value="style">纯画风</option><option value="character">纯角色</option><option value="replace">替换主体或场景</option></select></label>
          </div>
          <div class="pd-line"><label class="pd-switch"><input name="local_loras" type="checkbox">按底模筛选本地 LoRA</label>
          <label class="pd-switch"><input name="bailian_review" type="checkbox">百炼复审文字</label></div>
          <small>当前对话负责看图。开启复审后，每次将中英文提示词发给 DeepSeek 1214，可能计费。原图不发给百炼。</small>
          <label style="display:block;margin-top:14px">图片提取重点<input name="image" maxlength="300" required></label>
          <small>把 ComfyUI.md 交给 AI，替换主体或场景生成同风格图片。</small><div class="pd-line"><label class="pd-switch"><input name="palette" type="checkbox">统计主色</label>
          <label class="pd-switch"><input name="metadata" type="checkbox">读取内嵌生成参数</label></div>
        </section>
        <section data-for="video" hidden>
          <label style="display:block;margin-bottom:14px">视频保存目录<input name="video_output" maxlength="300" placeholder="留空使用默认根目录下的「视频」"></label>
          <div class="pd-pair"><label>抽帧上限（2 至 24）<input type="number" name="frames" min="2" max="24" required></label>
          <label class="pd-switch"><input name="smart_frames" type="checkbox">智能选帧</label></div>
          <label>视频提取重点<input name="video" maxlength="300" required></label><small>ComfyUI.md 可携带动作时间轴和运镜说明。</small>
        </section>
      </fieldset>
      <footer><span role="status">正在读取…</span><button type="button" class="pd-retry" hidden>重新读取</button><button type="submit" disabled>保存设置</button></footer>
    </form>
    <div class="pd-line"><strong>本机提示词库</strong><button type="button" class="pd-load">查看最近记录</button></div>
    <div class="pd-history"></div>`;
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
        status.textContent = data ? '已保存，下次提取生效' : '';
        $('.pd-history').replaceChildren();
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
    load.onclick = async () => {
      load.disabled = true;
      history.textContent = '正在读取…';
      try {
        const cards = await ctx.backend.call('recent');
        history.textContent = cards.length ? '最近 30 份的中英文预览，每种语言最多 4000 字' : '已保存的目录中还没有记录。';
        for (const c of cards) {
          const block = document.createElement('details');
          for (const [tag,text] of [['summary',c.date+' · '+c.category+'　'+c.title],['div',c.en],['div',c.zh]]) {
            const node = document.createElement(tag);
            node.textContent = text;
            block.append(node);
          }
          history.append(block);
        }
        load.textContent = '刷新记录';
      } catch (err) { history.textContent = message(err); }
      finally { load.disabled = false; }
    };
    await apply();
  }

  ctx.registerPage({title,icon,render}, {navLabel:title,icon});
  ctx.effect(integrate);
});

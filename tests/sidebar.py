"""Edge acceptance test with Codex++ v2.9.19 sidebar functions (see README)."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
ext = Path(os.getenv('PD_TEST_EXTENSION', root/'codexpp'))
fixture = Path(os.getenv('PD_HOST_FIXTURE',gettempdir()))
if os.getenv('CODEXPP_SOURCE'):
    src = Path(os.environ['CODEXPP_SOURCE'])/'assets/inject/renderer-inject'
    settings = (src/'40-backend-settings.js').read_text('utf8')
    host = (src/'92-extension-host.js').read_text('utf8')
    js = settings[settings.index('  function codexPlusNavEntrySpecs()'):settings.index('  function installCodexPlusSidebarNavigation()')]
    js += host[host.index('  const codexPlusExtensionRailAttribute'):host.index('  /**',host.index('    return true;',host.index('  function refreshCodexPlusRailNavigation()')))]
    css = '\n'.join((src/'10-style.js').read_text('utf8').splitlines()[419:452]).replace('${codexPlusSidebarNavId}','codex-plus-sidebar-nav')
else:
    js = (fixture/'pd-cpp-2919.js').read_text('utf-8-sig')
    css = (fixture/'pd-cpp-2919.css').read_text('utf-8-sig')
html = '''<!DOCTYPE html><meta charset=utf-8><style>body{font:14px sans-serif;display:flex}
aside{width:300px}main{flex:1}button{border:0;cursor:pointer;background:none;display:flex;align-items:center;gap:6px;height:32px}
.flex{display:flex;gap:6px;align-items:center}.flex-1{flex:1}span{display:inline-flex}
.sidebar-navigation{margin-top:20px}''' + css + '''</style><body><aside><div id="codex-plus-sidebar-nav"></div>
<div class="sidebar-navigation" style="--sidebar-customization-row-count:7"><div role=list></div></div></aside><main></main>
<script>
const codexPlusSidebarNavId='codex-plus-sidebar-nav',codexPlusRailSelector='[data-rail]',
codexPlusRailNavId='home',codexPlusRailTasksId='tasks',codexPlusRailExtensionsId='extensions',codexPlusRailSponsorId='sponsor',
codexPlusPageIcons=()=>({}),openCodexPlusPage=()=>{},openCodexPlusTaskBoardPage=()=>{},openCodexPlusExtensions=()=>{},
openCodexPlusSponsor=()=>{},escapeHtml=t=>t,codexPlusBackendStatus={},codexPlusInjectionStillCurrent=()=>true,
codexPlusRegistry={navEntries:[],pages:new Map()},codexPlusExtensionItems=x=>x,codexPlusExtensionIconMarkup=e=>e.icon,
markCodexPlusExtensionNode=()=>{},openCodexPlusExtensionPage=id=>codexPlusRegistry.pages.get(id).render({container:document.querySelector('main')});
''' + js + '''
const side=document.getElementById(codexPlusSidebarNavId);
for(const spec of codexPlusNavEntrySpecs()){
 const btn=createCodexPlusSidebarButton(spec);btn.dataset.codexPlusSidebarEntry=spec.id;side.append(btn);
}
const refresh=()=>{syncCodexPlusSidebarCustomization(side,document);refreshCodexPlusRailNavigation()};
refresh();
const codexPlus={extension(fn){fn({
 effect(cb){window.dispose=cb()},backend:{call:window.bridge},registerPage(def,opts){
 codexPlusRegistry.pages.set('pd',def);
 codexPlusRegistry.navEntries.push({id:'user:prompt-distiller',pageId:'pd',label:opts.navLabel,icon:def.icon});refresh();
 }})}};
</script>'''

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    tmp = Path(tmp)
    pagefile = tmp/'sidebar.html'
    pagefile.write_text(html,encoding='utf8')
    env = dict(os.environ, PROMPT_DISTILLER_HOME=str(tmp/'preferences'))
    import shutil
    env['CODEX_HOME']=str(tmp/'codex')
    plugin=root/'plugins/prompt-distiller'
    version=json.loads((plugin/'.codex-plugin/plugin.json').read_text('utf8'))['version']
    shutil.copytree(plugin,tmp/'codex/plugins/cache/distiller-local/prompt-distiller'/version)
    def bridge(method, data=None):
        assert method in ('configure','settings','recent')
        script = """import api from './backend/main.mjs';import fs from 'node:fs';
        const [method,params]=JSON.parse(fs.readFileSync(0,'utf8'));
        console.log(JSON.stringify(await api()[method](params)));"""
        result = subprocess.run(['node','--input-type=module','-e',script],input=json.dumps([method,data]),
            capture_output=True, encoding='utf8', cwd=ext, env=env)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return json.loads(result.stdout)
    bridge('configure',{'output':str(tmp/'提示词库')})
    browser = pw.chromium.launch(channel='msedge', headless=True)
    p = browser.new_page()
    p.set_default_timeout(4000)
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.expose_function('bridge',bridge)
    p.goto(pagefile.as_uri())
    def start():
        p.add_script_tag(path=str(ext/'renderer.js'))
        assert not errors,errors
        expect(p.locator('[data-pd-row]')).to_have_count(1)
    start()
    title='提示词蒸馏器'
    row=p.get_by_role('checkbox',name=title)
    nav=p.locator('aside > div:first-child').get_by_role('button',name=title,exact=True)
    def order(selector):
        return p.locator(selector).evaluate_all("""els=>els.filter(el=>el.offsetWidth)
          .sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top).map(el=>el.ariaLabel)""")
    def check(names):
        assert order('[role=checkbox]')==names,order('[role=checkbox]')
        assert order('#codex-plus-sidebar-nav button')==names+['推荐内容'],order('#codex-plus-sidebar-nav button')
    def grip(label):
        return p.get_by_role('button',name='调整顺序 '+label)
    def drag(a,b):
        start,end=grip(a).bounding_box(),grip(b).bounding_box()
        p.mouse.move(start['x']+8,start['y']+12)
        p.mouse.down()
        p.mouse.move(end['x']+8,end['y']+12,steps=14)
        p.mouse.up()
    check(['Codex++','任务面板','拓展',title])
    assert p.locator('.sidebar-navigation').evaluate("e=>getComputedStyle(e).getPropertyValue('--sidebar-customization-row-count')").strip()=='calc(10 + 1)'
    drag(title,'Codex++')
    check([title,'Codex++','任务面板','拓展'])
    grip(title).press('ArrowDown')
    check(['Codex++',title,'任务面板','拓展'])
    drag('拓展','Codex++')
    check(['拓展','Codex++',title,'任务面板'])
    drag(title,'任务面板')
    check(['拓展','Codex++','任务面板',title])
    drag(title,'任务面板')
    check(['拓展','Codex++',title,'任务面板'])
    row.click()
    expect(nav).to_be_hidden()
    p.reload()
    start()
    expect(row).to_have_attribute('aria-checked','false')
    expect(nav).to_be_hidden()
    row.click()
    check(['拓展','Codex++',title,'任务面板'])
    p.evaluate("document.querySelector('[data-codex-plus-customize]').remove();refresh();refresh()")
    expect(row).to_be_visible()
    check(['拓展','Codex++',title,'任务面板'])
    p.get_by_role('checkbox',name='任务面板').click()
    expect(p.locator('[data-codex-plus-sidebar-entry=tasks]')).to_be_hidden()
    p.evaluate("""const hide=document.createElement('style');hide.id='codex-plus-ext-hide-codexpp-sidebar';
      hide.textContent='#codex-plus-sidebar-nav { display:none!important }';document.head.append(hide)""")
    expect(nav).to_be_visible()
    assert order('#codex-plus-sidebar-nav button')==[title]
    row.click()
    expect(nav).to_be_hidden()
    row.click()
    nav.click()
    expect(p.locator('[name=budget]')).to_be_enabled()
    if os.getenv('PD_PREVIEW'):
        p.locator('.pd-view').screenshot(path=os.environ['PD_PREVIEW'])
    p.locator('[name=text_output]').fill(str(tmp/'文本 存放'))
    p.locator('[name=budget]').fill('1250')
    p.locator('[name=mode]').select_option('adaptive')
    p.locator('[name=text_goal]').select_option('dialogue')
    p.get_by_text('#图片#').click()
    if os.getenv('PD_IMAGE_PREVIEW'):
        p.locator('.pd-view').screenshot(path=os.environ['PD_IMAGE_PREVIEW'])
    p.locator('[name=image_output]').fill(str(tmp/'图片 存放'))
    expect(p.locator('.pd-artists')).to_be_hidden()
    p.locator('[name=target_model]').select_option('anima')
    expect(p.locator('.pd-artists')).to_be_visible()
    p.locator('[name=artist_mode]').select_option('hybrid')
    p.locator('[name=artist_names]').fill('@fuzichoco')
    p.locator('[name=image_scope]').select_option('character')
    expect(p.locator('.pd-artists')).to_be_hidden()
    p.locator('[name=target_model]').select_option('krea2')
    p.locator('[name=multi_image]').select_option('common')
    p.locator('[name=image_scope]').select_option('style')
    p.get_by_text('三级复核',exact=True).click()
    for key in ('text_review','video_review','bailian_review'):
        control=p.locator('[name='+key+']')
        assert not control.is_checked()
        control.check()
    p.locator('[name=review_model]').fill('qwen-plus')
    p.locator('[name=review_provider]').select_option('openai')
    assert not p.locator('[name=bailian_review]').is_checked()
    assert not p.locator('[name=review_model]').input_value()
    expect(p.locator('.pd-key-info')).to_contain_text('OPENAI_API_KEY')
    p.locator('[name=review_model]').fill('gpt-4.1')
    p.locator('[name=bailian_review]').check()
    assert not p.locator('[name=text_review]').is_checked()
    assert not p.locator('[name=video_review]').is_checked()
    p.locator('[name=text_review]').check()
    p.locator('[name=video_review]').check()
    p.get_by_text('#图片#').click()
    p.locator('[name=palette]').uncheck()
    p.get_by_text('#视频#').click()
    p.locator('[name=video_output]').fill(str(tmp/'视频 存放'))
    p.locator('[name=frames]').fill('12')
    p.locator('[name=video_goal]').select_option('shots')
    p.locator('[name=contact_sheet]').uncheck()
    p.get_by_text('保存设置',exact=True).click()
    expect(p.get_by_role('status')).to_have_text('已保存，下次提取生效')
    conf=bridge('settings')
    assert (conf['review_provider'],conf['review_model'])==('openai','gpt-4.1')
    assert conf['text_review'] and conf['video_review']
    assert (conf['artist_names'],conf['artist_mode'])==('@fuzichoco','hybrid')
    assert (conf['target_model'],conf['image_scope'],conf['bailian_review'])==('krea2','style',True)
    assert (conf['text_goal'],conf['multi_image'],conf['video_goal'],conf['contact_sheet'])==('dialogue','common','shots',False)
    assert (conf['mode'],conf['budget'],conf['palette'],conf['frames'])==('adaptive',1250,False,12)
    nav.click()
    expect(p.locator('[name=budget]')).to_have_value('1250')
    file=tmp/'input.json'
    file.write_text(json.dumps(dict(title='测试',scope='match',en='<b>sample</b>',zh='预览',similarity=90)),encoding='utf8')
    subprocess.run([sys.executable,'-B',root/'plugins/prompt-distiller/core/pd.py','save','novel',file],
                   check=True,env=env,stdout=subprocess.DEVNULL)
    for k,label in [('text','文本'),('image','图片'),('video','视频')]:
        assert conf[k+'_output']==str(tmp/(label+' 存放'))
        if k!='text':
            subprocess.run([sys.executable,'-B',root/'plugins/prompt-distiller/core/pd.py','save',k,file],
                           check=True,env=env,stdout=subprocess.DEVNULL)
    text_dir=next((tmp/'文本 存放').iterdir())
    (text_dir/'复核记录.md').write_text('已对照素材 <b>建议</b>','utf8')
    cards=bridge('recent')
    assert sorted(c['category'] for c in cards)==sorted(['文本','图片','视频'])
    assert all(c['similarity']==90 for c in cards)
    assert next(c for c in cards if c['category']=='文本')['audit'].startswith('已对照素材')
    p.locator('.pd-load').click()
    expect(p.locator('.pd-history > details > summary').first).to_contain_text('目标 90%')
    p.locator('.pd-history > details').filter(has_text='复核记录').locator('summary').first.click()
    p.locator('details details summary').click()
    expect(p.locator('details details')).to_contain_text('已对照素材 <b>建议</b>')
    expect(p.locator('details').first).to_contain_text('<b>sample</b>')
    assert p.locator('details b').count()==0
    file.write_text(json.dumps(dict(title='可替换',scope='match',en='A {{subject}} at dusk',zh='晚霞下的猫',
                                   variables={'subject':'cat'},target_model='anima',style='ink wash',style_zh='水墨',negative='blur',negative_zh='模糊')),encoding='utf8')
    subprocess.run([sys.executable,'-B',root/'plugins/prompt-distiller/core/pd.py','save','image',file],
                   check=True,env=env,stdout=subprocess.DEVNULL)
    p.locator('.pd-category').select_option(label='图片')
    expect(p.locator('details')).to_have_count(2)
    p.locator('.pd-query').fill('INK WASH')
    p.locator('.pd-query').press('Enter')
    expect(p.locator('details')).to_have_count(1)
    p.locator('summary').click()
    expect(p.locator('.pd-rendered')).to_contain_text('A cat at dusk')
    variant=p.locator('.pd-variant')
    expect(variant).to_have_value('hybrid')
    expect(p.locator('.pd-rendered')).to_contain_text('@fuzichoco')
    variant.select_option('tag')
    expect(p.locator('.pd-rendered')).not_to_contain_text('ink wash')
    variant.select_option('description')
    expect(p.locator('.pd-rendered')).not_to_contain_text('@fuzichoco')
    expect(p.locator('.pd-rendered')).to_contain_text('ink wash')
    p.locator('details input').fill('bird <b>$&</b>')
    expect(p.locator('.pd-rendered')).to_contain_text('bird <b>$&</b>')
    assert p.locator('details b').count()==0
    p.get_by_text('还原变量',exact=True).click()
    expect(p.locator('.pd-rendered')).to_contain_text('A cat at dusk')
    expect(p.get_by_text('复制新提示词',exact=True)).to_be_visible()
    p.evaluate('dispose()')
    expect(p.locator('[data-pd-row]')).to_have_count(0)
    assert not errors,errors
    browser.close()
    print('PASS: toggle, drag both directions, keyboard, reload, rebuild, visibility conflict, settings, history, cleanup')

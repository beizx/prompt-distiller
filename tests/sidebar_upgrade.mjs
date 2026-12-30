import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, rename, rm, cp, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import extension from '../codexpp/backend/main.mjs';

const root = await mkdtemp(join(tmpdir(),'pd-upgrade-'));
const source = fileURLToPath(new URL('../plugins/prompt-distiller/',import.meta.url));
process.env.CODEX_HOME = join(root,'Codex 用户');
process.env.APPDATA = join(root,'roaming');
process.env.PROMPT_DISTILLER_HOME = join(root,'settings');
const cache = join(process.env.CODEX_HOME,'plugins/cache/distiller-local/prompt-distiller');
const app = join(process.env.APPDATA,'Codex++');
const dest = join(app,'user_scripts/prompt-distiller');
const manifest = join(dest,'codexpp.json');
const config = join(app,'user_scripts.json');
async function installCore(version, name='prompt-distiller') {
  const dir = join(cache,version);
  await mkdir(join(dir,'.codex-plugin'),{recursive:true});
  await writeFile(join(dir,'.codex-plugin/plugin.json'),JSON.stringify({name,version}));
  await cp(join(source,'core'),join(dir,'core'),{recursive:true});
  // Identify the selected core using its default budget.
  const pd = join(dir,'core/pd.py');
  await writeFile(pd,(await readFile(pd,'utf8')).replace('budget=1800,','budget='+ (1800+Number(version.split('.')[2])) +','));
}
function update() {
  const result = spawnSync('python',['-B','-X','utf8',fileURLToPath(new URL('../install_sidebar.py',import.meta.url)),'--update-existing'],{encoding:'utf8'});
  assert.equal(result.status,0,result.stderr);
}
try {
  const api = extension();
  await assert.rejects(api.settings(),/未找到可用/);
  await installCore('0.3.2');
  assert.equal((await api.settings()).budget,1802);
  await rename(join(cache,'0.3.2'),join(root,'old'));
  await installCore('0.3.9');
  await installCore('0.3.10');
  await installCore('0.3.11','unrelated');
  await installCore('0.3.12');
  await rename(join(cache,'0.3.12/core/book.py'),join(root,'book.py'));
  assert.equal((await api.settings()).budget,1810);
  await api.configure({text_output:join(root,'库')});
  assert.equal((await api.settings()).text_output,join(root,'库'));
  const imageDir = join(root,'图片','20261225-110000-cat-abcdef');
  await mkdir(imageDir,{recursive:true});
  await api.configure({output:root,image_output:join(root,'图片')});
  const card = {kind:'image',title:'cat',en:'{{subject}}',zh:'猫',chat_en:'Generate a cat.',chat_zh:'画一只猫。'};
  await writeFile(join(imageDir,'prompt.json'),JSON.stringify(card));
  const [recent] = await api.recent();
  assert.equal(recent.en,card.chat_en);
  assert.equal(recent.zh,card.chat_zh);
  for (let i=0;i<31;i++) {
    const d=join(root,'图片','20261226-110000-demo-'+i.toString().padStart(6,'0'));
    await mkdir(d,{recursive:true});
    await writeFile(join(d,'prompt.json'),JSON.stringify({...card,title:'demo-'+i,chat_zh:'测试记录',chat_en:'x'.repeat(4200)+'late keyword'}));
  }
  assert.equal((await api.recent({page:2})).length,2);
  assert.equal((await api.recent({query:'一只猫'})).length,1);
  assert.equal((await api.recent({query:'late keyword',category:'图片'})).length,30);
  assert.equal((await api.recent({category:'视频'})).length,0);
  await mkdir(join(app,'user_scripts'),{recursive:true});
  const prefs = JSON.stringify({enabled:true,scripts:{'user:prompt-distiller':false}});
  await writeFile(config,prefs);
  update();
  await assert.rejects(readFile(manifest),{code:'ENOENT'});
  await mkdir(dest);
  await writeFile(manifest,JSON.stringify({id:'prompt-distiller',version:'0.3.1'}));
  update();
  assert.equal(await readFile(config,'utf8'),prefs);
  assert.equal(await readFile(manifest,'utf8'),await readFile(new URL('../codexpp/codexpp.json',import.meta.url),'utf8'));
  console.log('PASS: missing cache, live upgrade, numeric versions, invalid installs, save and sidebar preferences');
} finally {
  await rm(root,{recursive:true,force:true});
}

import { execFile } from 'node:child_process';
import { readdir, readFile, lstat } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';

const missingCore = '未找到可用的提示词蒸馏器核心。请在安装目录执行 .\\install.ps1 -Target codex，完成后点「重新读取」。';

// Codex replaces its version directory while this Node process can stay alive.
async function findCore() {
  const root = join(process.env.CODEX_HOME || join(homedir(), '.codex'),
    'plugins', 'cache', 'distiller-local', 'prompt-distiller');
  const entries = await readdir(root, {withFileTypes:true}).catch(e => {
    if (e.code === 'ENOENT') return [];
    throw e;
  });
  const versions = entries.filter(d => d.isDirectory() && /^\d+\.\d+\.\d+$/.test(d.name))
    .map(d => d.name).sort((a,b) => b.localeCompare(a,'en',{numeric:true}));
  for (const version of versions) {
    const dir = join(root, version);
    try {
      const meta = JSON.parse(await readText(join(dir,'.codex-plugin','plugin.json')));
      if (meta?.name !== 'prompt-distiller' || meta.version !== version) continue;
      const core = join(dir, 'core');
      if (!(await lstat(core)).isDirectory()) continue;
      const script = join(core, 'pd.py');
      if ((await lstat(script)).isFile() && (await lstat(join(core,'book.py'))).isFile()) return script;
    } catch (e) {
      if (!['ENOENT','ENOTDIR'].includes(e.code) && !(e instanceof SyntaxError)) throw e;
    }
  }
  throw new Error(missingCore);
}

async function run(action, data) {
  const core = await findCore();
  return new Promise((resolve, reject) => {
    const child = execFile('python', ['-X','utf8','-B',core,action],
      { windowsHide: true, timeout: 12000, maxBuffer: 65536, encoding: 'utf8' },
      (error, stdout, stderr) => {
        if (error?.code === 'ENOENT') return reject(new Error('找不到 Python，请检查 Python 3.10+ 和 PATH。'));
        if (error && stderr.includes("can't open file")) return reject(new Error(missingCore));
        if (error) return reject(new Error(stderr.trim().split('\n').at(-1) || '无法运行蒸馏器。'));
        try { resolve(JSON.parse(stdout)); } catch { reject(new Error('蒸馏器返回格式异常')); }
      });
    child.stdin.on('error', reject);
    child.stdin.end(data ? JSON.stringify(data) : '');
  });
}

async function readText(file) {
  const stat = await lstat(file);
  if (!stat.isFile() || stat.size > 256 * 1024) throw new Error('Invalid prompt file');
  return readFile(file, 'utf8');
}

async function readCard(dir) {
    try {
      const zh = await readText(join(dir, '中文.md'));
      const en = await readText(join(dir, 'English.md'));
      const title = zh.match(/^# ([^\r\n]+)/)?.[1];
      const target=zh.match(/^(?:指定范围|文风|语气|人物|叙事|对白)目标相似度 (\d+(?:\.\d+)?)%。/m);
      return { title, zh, en, kind: 'text',similarity:target?Number(target[1]):undefined };
    } catch (e) {
      if (e.code !== 'ENOENT') throw e;
    }
  const card = JSON.parse(await readText(join(dir, 'prompt.json')));
  if (card.kind === 'image') {
    card.en = card.chat_en ?? card.resolved_positive ?? card.en;
    card.zh = card.chat_zh ?? card.zh;
  } else if (card.kind==='video' && card.similarity_target) {
    card.en=card.similarity_target.en+'\n\n'+card.en;
    card.zh=card.similarity_target.zh+'\n\n'+card.zh;
  }
  return card;
}

async function recent(options) {
  const {query='',category:filter='',page=1} = options || {};
  if (typeof query !== 'string' || query.length>100 || !Number.isSafeInteger(page) || page<1)
    throw new Error('无效检索条件');
  const needle = query.trim().toLowerCase();
  const { output, text_output, image_output, video_output } = await run('settings');
  const files = [];
  const locations = [text_output || join(output, '人格'), image_output || join(output, '图片'), video_output || join(output, '视频')];
  const labels = new Map([['novel','文本'],['text','文本'],['image','图片'],['video','视频']]);
  const scanned = new Set();
  for (const base of locations) {
    const id = process.platform === 'win32' ? base.toLowerCase().replace(/[\\/]+$/, '') : base;
    if (scanned.has(id)) continue;
    scanned.add(id);
    try {
      if (!(await lstat(base)).isDirectory()) continue;
      for (const d of await readdir(base, { withFileTypes: true })) {
        if (!d.isDirectory() || !/^\d{8}-\d{6}-.+-[a-f0-9]{6}$/.test(d.name)) continue;
        files.push({ name: d.name, dir: join(base, d.name) });
      }
    } catch (e) { if (!['ENOENT','EACCES','EPERM'].includes(e.code)) throw e; }
  }
  const cards = [];
  let skip=(page-1)*30;
  for (const { name, dir } of files.sort((a,b) => b.name.localeCompare(a.name))) {
    try {
      const {title,en,zh,kind,style,negative,short_prompt,variables,editable_positive,similarity,artist_match,prompt_variants} = await readCard(dir);
      const category = labels.get(kind);
      if (!category || (filter && category !== filter) || ![title,en,zh].every(t => typeof t === 'string')) continue;
      const variants={};
      if (kind==='image' && artist_match) {
        for (const k of ['tag','description','hybrid']) if (typeof prompt_variants?.[k]==='string') variants[k]=prompt_variants[k];
      }
      const hint=artist_match?.selected?.map(a=>a.tag+'（'+a.role+'）').join('、') || artist_match?.note || '';
      if (needle && ![title,en,zh,style,negative,hint].some(t => typeof t==='string' && t.toLowerCase().includes(needle))) continue;
      if (skip>0) { skip--; continue; }
      const template=typeof editable_positive==='string'?editable_positive:'';
      const values={};
      for (const key of ['subject','action','scene']) {
        if (typeof variables?.[key]==='string') values[key]=variables[key];
      }
      let audit='';
      try { audit=await readText(join(dir,'复核记录.md')); } catch { /* Legacy cards have no review. */ }
      cards.push({ audit,similarity,template,values,variants,mode:artist_match?.mode,hint,short:typeof short_prompt==='string'?short_prompt:'',category,date:name.slice(0,8),title:title.slice(0,150),en,zh,
        style:typeof style==='string'?style:'',negative:typeof negative==='string'?negative:'' });
      if (cards.length>=30) break;
    } catch { /* A partially written or damaged card must not block the library. */ }
  }
  return cards;
}

export default () => ({
  settings: () => run('settings'),
  configure: (data) => run('configure', data),
  recent
});

"""Small companion panel for hosts without an embedded settings slot."""
import ctypes
from ctypes.wintypes import RECT
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pd import configure,settings
import material,collection_tools,storyboard

user=ctypes.windll.user32
user.SetProcessDPIAware()
root=tk.Tk()
root.title('提示词蒸馏器 · 1.4.0')
root.configure(bg='#f5f6f7')
root.resizable(True,True)
rect=RECT()
user.SystemParametersInfoW(48,0,ctypes.byref(rect),0)
w=min(rect.right-rect.left-32,470)
h=min(rect.bottom-rect.top-56,870)
def dock(small=False):
    width=192 if small else w
    height=54 if small else h
    root.geometry(f'{width}x{height}+{rect.right-width-16}+{rect.top+40}')
dock()
s=settings()
fields={k:(tk.BooleanVar(value=v) if type(v) is bool else tk.StringVar(value=v)) for k,v in s.items()}
modes={'auto':'自动 · 长篇自适应','adaptive':'自适应深度','staged':'固定分期','flat':'普通采样'}
style=ttk.Style()
style.theme_use('clam')
style.configure('.',font=('Microsoft YaHei UI',10),background='#f5f6f7',foreground='#16312e')
style.configure('TButton',padding=(8,6),borderwidth=0,background='#e3ebe9')
style.configure('Save.TButton',foreground='white',background='#176655')
style.map('Save.TButton',background=[('active','#114d40')])
style.configure('TNotebook.Tab',padding=(6,7))
style.map('TNotebook.Tab',background=[('selected','#d1e9e1')])
style.configure('TEntry',padding=6)
style.configure('TCombobox',padding=6)
bar=ttk.Frame(root,padding=(8,9))
bar.pack(fill='x')
main=ttk.Frame(root,padding=(16,4,16,16))
main.pack(fill='both',expand=True)
def fold():
    if main.winfo_manager():
        main.pack_forget()
        collapse.config(text='展开')
        dock(True)
    else:
        main.pack(fill='both',expand=True)
        collapse.config(text='收起')
        dock()
ttk.Label(bar,text='提示词蒸馏器',font=('Microsoft YaHei UI',12,'bold')).pack(side='left')
collapse=ttk.Button(bar,text='收起',width=5,command=fold)
collapse.pack(side='right')
ttk.Checkbutton(main,text='启用聊天口令',variable=fields['enabled']).pack(anchor='w',pady=(2,10))
footer=ttk.Frame(main)
footer.pack(side='bottom',fill='x',pady=(12,0))
def choose(key):
    folder=filedialog.askdirectory(parent=root)
    if folder:
        fields[key].set(folder)
def save():
    try:
        obj={k:v.get() for k,v in fields.items()}
        obj['mode']=list(modes)[mode.current()]
        for k in ('budget','frames'):
            obj[k]=int(obj[k])
        configure(obj)
        status.set('设置已保存')
    except Exception as err:
        messagebox.showerror('无法保存',str(err),parent=root)
status=tk.StringVar(value='Codex 与 DSH 共用')
ttk.Label(footer,textvariable=status).pack(side='left')
ttk.Button(footer,text='保存设置',style='Save.TButton',command=save).pack(side='right')
def directory(frame,key,label):
    ttk.Label(frame,text=label).pack(anchor='w')
    path=ttk.Frame(frame)
    path.pack(fill='x',pady=(4,10))
    ttk.Button(path,text='选择',width=5,command=lambda:choose(key)).pack(side='right',padx=(5,0))
    ttk.Entry(path,textvariable=fields[key]).pack(side='left',fill='x',expand=True)
directory(main,'output','默认根目录')
tabs=ttk.Notebook(main)
tabs.pack(fill='both',expand=True)
def page(name):
    panel=ttk.Frame(tabs)
    tabs.add(panel,text=name)
    canvas=tk.Canvas(panel,highlightthickness=0,width=1,height=1,bg='#f5f6f7')
    scroll=ttk.Scrollbar(panel,command=canvas.yview)
    canvas.configure(yscrollcommand=scroll.set)
    frame=ttk.Frame(canvas,padding=9)
    item=canvas.create_window(0,0,anchor='nw',window=frame)
    def resize(event):
        canvas.itemconfigure(item,width=canvas.winfo_width())
        canvas.configure(scrollregion=canvas.bbox('all'))
        if frame.winfo_reqheight()>canvas.winfo_height():
            if not scroll.winfo_manager():
                scroll.pack(side='right',fill='y',before=canvas)
        else:
            scroll.pack_forget()
            canvas.yview_moveto(0)
    def wheel(event):
        if (str(event.widget).startswith(str(canvas)) and scroll.winfo_manager()
                and not isinstance(event.widget,ttk.Combobox)):
            canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
    canvas.bind('<Configure>',resize)
    frame.bind('<Configure>',resize)
    root.bind('<MouseWheel>',wheel,add='+')
    canvas.pack(fill='both',expand=True)
    return frame
def entry(frame,label,key):
    ttk.Label(frame,text=label).pack(anchor='w')
    ttk.Entry(frame,textvariable=fields[key]).pack(fill='x',pady=(4,12))
def tip(frame,text):
    ttk.Label(frame,text=text,wraplength=295,foreground='#526961').pack(anchor='w',pady=6)
novel=page('#文本#')
directory(novel,'text_output','文本目录 · 留空使用默认分类')
mode=ttk.Combobox(novel,state='readonly',values=list(modes.values()))
mode.set(modes[s['mode']])
mode.pack(fill='x',pady=(0,14))
entry(novel,'每人首轮取样 · 三期共用（400–6000）','budget')
entry(novel,'文本提取重点','novel')
tip(novel,'可粘贴或导入 TXT、Markdown、EPUB、DOCX、文字 PDF、SRT 和 VTT。')
image=page('#图片#')
directory(image,'image_output','图片目录 · 留空使用默认分类')
entry(image,'图片提取维度','image')
def choice(label,key,items,parent=image):
    row=ttk.Frame(parent)
    row.pack(fill='x',pady=3)
    ttk.Label(row,text=label).pack(side='left')
    box=ttk.Combobox(row,state='readonly',values=list(items.values()))
    box.set(items[s[key]])
    box.pack(side='right')
    box.bind('<<ComboboxSelected>>',lambda event: fields[key].set(list(items)[box.current()]))
choice('提取目标','text_goal',material.GOALS,novel)
choice('多图处理','multi_image',collection_tools.STRATEGIES)
choice('目标模型','target_model',dict(auto='通用',krea2='Krea 2',moss='MOSS Image',sdxl='SDXL',anima='Anima'))
choice('提取范围','image_scope',dict(auto='按本次要求',match='贴近原图',style='纯画风',character='纯角色',replace='替换主体或场景'))
import artists
choice('Anima 画师模式','artist_mode',artists.MODES)
entry(image,'Anima 画师 · 留空自动匹配，最多 3 个，用逗号分隔','artist_names')
tip(image,'只对 Anima 画风生效。匹配结果是风格建议，不代表原图作者。')
ttk.Checkbutton(image,text='按底模筛选本地 LoRA',variable=fields['local_loras']).pack(anchor='w')
import reviewer
api=page('三级复核')
tip(api,'当前对话提炼 → 外部模型校对文字 → 当前对话回看原素材。每份发送一次草稿，可能计费。')
providers=list(reviewer.PROVIDERS)
picker=ttk.Combobox(api,state='readonly',values=[v[0] for v in reviewer.PROVIDERS.values()])
picker.current(providers.index(s['review_provider']))
picker.pack(fill='x',pady=8)
entry(api,'模型 ID · 留空使用默认值，不要输入密钥','review_model')
hint=ttk.Label(api,wraplength=295)
hint.pack(anchor='w',pady=8)
def update_provider(event=None):
    provider=providers[picker.current()]
    if event:
        fields['review_provider'].set(provider)
        fields['review_model'].set('')
        for key in ('text_review','bailian_review','video_review'):
            fields[key].set(False)
    _,model,key,_=reviewer.PROVIDERS[provider]
    hint.config(text='默认模型 '+(model or '需填写模型 ID')+' · 环境变量 '+key+(' 和 PD_REVIEW_URL' if provider=='custom' else ''))
picker.bind('<<ComboboxSelected>>',update_provider)
update_provider()
for k,label in [('text_review','文本'),('bailian_review','图片'),('video_review','视频')]:
    ttk.Checkbutton(api,text=label+'自动复核',variable=fields[k]).pack(anchor='w')
tip(api,'三个口令均可写「相似 90%」。只说相似但没给比例时，会先询问。')
tip(api,'切换服务会关闭自动复核。关闭时仍可在口令中指定本次三级复核。')
for k,label in [('palette','提取五种主色'),('metadata','读取生成参数与工作流提示词')]:
    ttk.Checkbutton(image,text=label,variable=fields[k]).pack(anchor='w',pady=6)
tip(image,'没有生成记录时，视觉提示词会标记为推测。')
video=page('#视频#')
directory(video,'video_output','视频目录 · 留空使用默认分类')
entry(video,'视频提取维度','video')
entry(video,'每段抽帧上限（2–24）','frames')
choice('视频目标','video_goal',storyboard.GOALS,video)
ttk.Checkbutton(video,text='生成带时间码的抽帧总览',variable=fields['contact_sheet']).pack(anchor='w')
ttk.Checkbutton(video,text='优先画面变化，跳过重复帧',variable=fields['smart_frames']).pack(anchor='w')
tip(video,'可附 SRT / VTT 字幕。关闭智能选帧后按时间均匀抽帧。')
def mark(*args):
    status.set('尚未保存')
for value in fields.values():
    value.trace_add('write',mark)
mode.bind('<<ComboboxSelected>>',mark)
if __name__=='__main__':
    root.mainloop()

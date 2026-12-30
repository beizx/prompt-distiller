# 提示词蒸馏器 · Prompt Distiller

[下载 Windows 安装包](https://github.com/beizx/prompt-distiller/releases/latest/download/Prompt-Distiller-Windows.zip) · [SHA-256 校验值](https://github.com/beizx/prompt-distiller/releases/latest/download/SHA256SUMS.txt) · [v1.3.0 版本说明](CHANGELOG.md) · [历史版本](https://github.com/beizx/prompt-distiller/releases)

在聊天消息开头输入 `#文本#`、`#图片#` 或 `#视频#`，从作品中提取人物性格、画面风格或动作与运镜，保存中英文提示词。支持 Codex、Codex++ 侧栏和 DeepSeek Harness（DSH）。

**v1.3.0** 可以从 DOCX、文字 PDF 和字幕提炼文风，组合多张参考图的画法与构图，按片段导出双语分镜。Codex++ 侧栏可搜索旧提示词、修改英文模板变量并复制预览。需要第二个模型校对时，可在 10 个服务预设和自定义接口中选择。

[首次安装](#首次安装) · [更新已有安装](#更新已有安装) · [口令示例](#口令示例) · [可切换复审服务](#可切换复审服务) · [命令行示例](#命令行示例) · [文件和隐私](#文件和隐私)

当前对话负责理解素材、撰写提示词。插件在本机读取、测量、抽帧和归档。**外部复审默认关闭**，启用后会把提炼的文字草稿发给所选服务，可能产生费用。宿主本身的文件上传、权限和计费规则照常生效。

## 生成的文件

| 口令 | 示例 | 每次保存的内容 |
|---|---|---|
| `#文本#` | `#文本# @访谈.md 提取受访者的表达风格` | 每个人物或文风一份 `中文.md` 和一份 `English.md`，分期变化与原文定位合并在文档内 |
| `#图片#` | `#图片# @参考.png 保留画风，主体可替换` | `ComfyUI.md`、`en.txt`、`zh.txt`、`prompt.json` |
| `#视频#` | `#视频# @片段.mp4 分析动作和运镜` | 同图片，分镜包含有效时间和双语描述时另存 `分镜.md` 和 `分镜说明.srt` |

## 首次安装

需要 Windows、Python 3.10+ 和能运行本地命令的 Codex 或 DeepSeek Harness。使用图片和视频时，宿主模型还需能看图。

1. 下载页首的 Windows ZIP 和校验文件，运行 `Get-FileHash .\Prompt-Distiller-Windows.zip -Algorithm SHA256`，确认结果与 `SHA256SUMS.txt` 一致。解压到 `%LOCALAPPDATA%\Programs\Prompt-Distiller`，确保该目录下直接包含 `install.ps1` 和 `.agents`。注册后保留此目录。

   也可保存并检查[下载脚本](https://raw.githubusercontent.com/beizx/prompt-distiller/main/download.ps1)，运行 `.\download.ps1` 自动完成上一步。该脚本遇到已有安装会停止。GitHub 自动生成的 Source code 压缩包需要先运行 `python -X utf8 build.py` 才能安装 DSH。
2. 在解压后的目录打开 PowerShell，按下表选择一条命令。安装 DSH 桌面版前，请先启动过一次 DSH，再完全退出，包括托盘。

| 已安装的宿主 | 安装命令 |
|---|---|
| Codex 或 Codex++ | `.\install.ps1 -Target codex` |
| DSH 桌面版 | `.\install.ps1 -Target desktop` |
| DSH 网页版 | `.\install.ps1 -Target web` |
| Codex 和 DSH 桌面版 | `.\install.ps1 -Target both` |

Codex++ 如需侧栏，再运行 `python -X utf8 install_sidebar.py`，按下文说明热重载拓展。

`both` 依次安装两个宿主，第二步出错时只需重试对应目标。若终端限制执行脚本，可在此目录逐条执行所需命令。

```powershell
codex plugin marketplace add .
codex plugin add prompt-distiller@distiller-local
dsh plugin --profile desktop add (Resolve-Path '.\dist\dsh-prompt-distiller-1.3.0.tgz').Path --ignore-scripts
```

Codex 重新打开会话，在 CLI 输入 `/hooks`，检查 prompt-distiller 的 UserPromptSubmit 命令。按 [官方说明](https://developers.openai.com/codex/hooks) 审阅并信任后自动口令才会工作。命令从插件的 core 目录运行 pd.py hook，检查当前用户文本开头。未信任时只能依赖技能是否被选中。若宿主要求对项目目录外的输出授权，请选一个允许写入的保存路径或按宿主提示授权。

DSH 重新打开后检查插件是否启用，点左侧的「提示词蒸馏器」。Codex 版用随包的 Settings.cmd 打开本地设置窗口，两个入口共用同一份设置。

### 依赖和验证

- 读取 TXT、Markdown、EPUB、DOCX 和字幕只需 Python 标准库。图片和视频使用 `python -m pip install pillow opencv-python`，读取文字 PDF 使用 `python -m pip install pymupdf`。
- 在安装目录运行 `python -X utf8 -B .\plugins\prompt-distiller\core\pd.py scan .\示例小说.txt`，应返回 4 名候选。打开新会话，附上同一文件并发送 `#文本# 列出人物`，再发送 `#文本# 选 1`。
- 查看启用状态时，Codex 用 `codex plugin list --marketplace distiller-local`，DSH 桌面版用 `dsh plugin --profile desktop list`。

## 更新已有安装

1. 先关闭 DSH（包括托盘）和独立设置窗口。下载并校验新版 Windows ZIP，暂存到空目录，确认其中的 Codex、Codex++ 和 DSH 均为 1.3.0。
2. 备份原安装目录。将新版文件合并到原安装位置，保留旧版 DSH 安装包直到升级完成。请勿将 ZIP 覆盖到开发用的 Git 仓库。下载脚本遇到已有目录会退出。
3. 在原安装位置重新执行上方对应的安装命令。使用安装脚本更新 Codex 时，已有的旧版蒸馏器侧栏会同步更新，保留原开关状态。更新后在 Codex++ 中热重载拓展。重开宿主，检查插件版本、口令和保存位置。
4. 设置和提示词库独立于安装包。新版本默认沿用旧路径，修改保存位置前无需迁移历史记录。

## Codex++ 侧栏（可选）

安装上面的 Codex 插件 1.3.0 后，运行 `python -X utf8 install_sidebar.py`。在 Codex++ 管理页点「热重载拓展」。打开「自定义侧边栏」，在下方 Codex++ 分组勾选「提示词蒸馏器」，拖动右侧手柄或聚焦后按上下键。勾选状态与组内位置在当前客户端本地保存。隐藏入口不会关闭聊天口令。

点击入口编辑三类提取设置，保存后与原独立窗口共用配置。点击「查看最近记录」、选择分类或输入关键词按回车后读取本地归档。若安装了「隐藏 Codex++ 侧栏按钮」，只对蒸馏器入口单独放行。可在拓展管理器停用或移除「提示词蒸馏器」，不会删除本地提示词库。

侧栏适配 Codex++ 2.9.19 的自定义分组，升级后若分组结构有变化，可用 Settings.cmd。复测需要本机 Edge、Node、Python Playwright 和本项目源码。将环境变量 CODEXPP_SOURCE 指向 BigPizzaV3/CodexPlusPlus v2.9.19 源码目录，运行 `python -X utf8 -B tests/sidebar.py`。测试在独立页面加载该版本侧栏函数，模拟页面注册和消息桥接，使用真实后端与临时配置。

如果设置页空白或提示找不到 pd.py，请先确认 Codex 插件已安装并启用。在解压目录运行 `python -X utf8 install_sidebar.py --update-existing`，然后在 Codex++ 管理页点「热重载拓展」，重新打开蒸馏器。原设置和提示词库无需搬动。

## 换电脑时发给 AI

> 请从 https://github.com/beizx/prompt-distiller 下载最新版提示词蒸馏器，按 README 校验并解压到 Windows 当前用户的固定目录。检查已有的 Codex、Codex++ 和 DeepSeek Harness，只给已安装的宿主安装对应插件。保留已有设置和提示词库，用示例小说验证，告诉我还需要手动确认的步骤。

换机后如需沿用旧数据，请单独迁移 `%USERPROFILE%\.prompt-distiller\settings.json` 和原提示词库，重新检查保存路径。公开下载包不含个人数据。

## 口令示例

口令写在第一行开头，后接空格、换行或直接结束。每次只用一种口令。附件不可直接访问时请给出对应的本地文件路径，路径包含空格时用引号。优先用文件路径处理长书，避免宿主在插件运行前把附件全文放入会话。

| 想做的事 | 附上对应文件，发送以下口令 |
|---|---|
| 提炼写作手法 | `#文本# 提炼这份 DOCX 的视角、句式和转折，给出可直接使用的双语写作规则` |
| 核对人物差异 | `#文本# 分析人物对不同对象的称呼、底线和触发反应，保留出处` |
| 对话风格 | `#文本# 从字幕提炼对白节奏与潜台词，不根据字幕猜动作` |
| 多图画风 | `#图片# 只取这三张图共同的画法，排除各自的角色和道具` |
| 分图取材 | `#图片# 第一张取角色，第二张取笔触，第三张取构图` |
| 局部细节 | `#图片# 只分析左上四分之一画面的线条和用色` |
| 运镜拆解 | `#视频# 只看第 5 到 12 秒，区分人物位移和镜头变化` |
| 导出分镜 | `#视频# 结合所附字幕按镜头整理动作、景别和连续性，导出双语分镜与 SRT 镜头说明` |

设置页可以分别指定文本目标、多图处理方式和视频目标。当次明确要求优先。对文本和视频的外部文字复审需本次明确指定，例如“请用已选的百炼服务复审这份双语草稿”。图片自动复审开关不会开启其他类型的复审。复审可能计费，提交前请确认提炼内容可以与该服务共享。

### 文件与分析范围

- 文本支持 TXT、Markdown、EPUB、DOCX 正文与表格、文字 PDF、SRT 和 WebVTT。PDF 功能可选安装 `python -m pip install pymupdf`。扫描件需先 OCR。句段长度和引号占比是观察线索，不能确定说话人。偏移从归一化正文的 0 开始，PDF 页码按取样起点标记。
- 多图对照一次 2–8 张。按图统计明暗和色彩，近似共有色取各图占比至少 3% 且 RGB 距离不超过 38 的主色。局部范围按左、上、右、下百分比指定。透明图忽略透明度通道小于 16/255 的像素。
- 视频可关闭带时间码的抽帧总览。按特征点跟踪估计的只是画面特征位移与缩放，快速动作、遮挡、闪光或长间隔都会影响结果。可附 SRT/VTT，按原片时间对齐，每次至多 120 条、6000 字，超出时分段读取。不会自动转写音轨。草稿含有效的 `shots` 数组时额外生成 `分镜.md` 和 `分镜说明.srt`，时间从原片起点计算。SRT 内容为中文镜头说明。
- Codex++ 的本机提示词库可按分类与关键词检索，每页 30 份，单文件上限 256 KiB。展开后可复制中英文、画风、短版或负向词。新版记录如果有主体、动作、场景变量，可修改英文变量并复制预览。预览不写回原记录，不会同步改写中文。
- 图片和视频保存后检查未填变量与相同的正负短语，警告供人工核对。原有的直用图片提示词仍要求补全变量。

## 可切换复审服务

在图片设置中选择复审服务，独立设置窗口使用「复审」页。当前对话负责看图，外部模型只接收文字草稿。默认沿用百炼，自动复审默认关闭。切换服务时会清除原模型 ID 并关闭自动复审。保存后可用 `#图片# 提取画风，请用已选外部模型复审` 单次调用。失败时不会转发给其他服务。

| 服务 | 默认模型或填写要求 | 密钥环境变量 |
|---|---|---|
| 阿里百炼 | deepseek-v4.1-flash-1214 | DASHSCOPE_API_KEY |
| OpenAI | gpt-4.1-mini | OPENAI_API_KEY |
| Claude | claude-sonnet-4-6 | ANTHROPIC_API_KEY |
| Gemini | gemini-2.5-flash | GEMINI_API_KEY |
| DeepSeek 官方 | deepseek-chat | DEEPSEEK_API_KEY |
| 智谱 | glm-4-flash | ZHIPU_API_KEY |
| Kimi | moonshot-v1-8k | MOONSHOT_API_KEY |
| 豆包 / 火山方舟 | 填写模型或接入点 ID | ARK_API_KEY |
| 硅基流动 | Qwen/Qwen3-32B | SILICONFLOW_API_KEY |
| OpenRouter | openai/gpt-4.1-mini | OPENROUTER_API_KEY |
| 自定义兼容接口 | 填写模型或接入点 ID | PD_REVIEW_API_KEY |

模型名称可换为账号实际开通的文本模型。预设不保证所有区域都能调用。请在系统用户环境变量中设置对应密钥并重启宿主，不要将密钥粘贴到模型 ID。百炼可继续使用现有加密凭据。

自定义服务需另设 `PD_REVIEW_URL`，填写可信的完整 HTTPS Chat Completions 地址。本机服务可用 `http://127.0.0.1:1234/v1/chat/completions`，支持免密。Claude 使用 Messages 接口，其余使用 Chat Completions。使用外部模型前请确认草稿可分享并了解相应费用。

- 百炼使用北京兼容接口 deepseek-v4.1-flash-1214。优先读取 DASHSCOPE_API_KEY 或 BAILIAN_API_KEY，可用 DASHSCOPE_WORKSPACE 指定工作空间。否则在 Windows 使用已开启付费模式的 Codex++ 百炼联网插件本机加密配置。按类型发送提示词草稿，可能包含人物描述、台词示例、场景变量或分镜说明。不会打包原图、工作流或文件名。调用独立计费，联网插件的用量表可能未包含。代金券以百炼账单为准。
- CLI `review 草稿.json --once` 仅在本次明确同意时使用。建议由宿主对照图片确认后再保存。仅执行 save 不会触发网络请求。

## 聊天使用

### 保存位置和口令

在 Codex++、DSH 或 Settings.cmd 的文本、图片、视频页分别设置绝对路径。独立目录直接容纳每次生成的记录文件夹。留空时沿用默认根目录下的「人格」「图片」「视频」。修改目录不搬动旧文件，侧栏读取当前选定的三个位置。

`#文本#` 兼容口令 `#小说#`。可以粘贴文本，也可以附上文档或字幕。多人叙事按人物筛选，访谈、随笔或普通聊天记录可以指定「提取文风」。长文件可用 excerpt 读取首、中、尾三段样本，样本不能代表全文。

### 人物选择与翻页

| 输入 | 处理 |
|---|---|
| `#文本# @示例小说.txt` | 本地扫描支持的文本文件，返回候选表，等待选择 |
| `#文本# 选 1 2` | 分别蒸馏两人 |
| `#文本# 选 1 3+4` | 1 单独一张，确认 3 和 4 是同一人后合并为另一张 |
| `#文本# 下一页` | 在同一会话继续翻页 |
| `#文本# 选 林默 苏晚` | 也能补充未列出的准确姓名 |
| `#图片# @参考图.png` | 读取可用生成元数据，结合视觉分析输出画风及变量模板 |
| `#视频# @片段.mp4 仅分析第 5 至 12 秒` | 分时抽帧，提取动作、节奏、镜头与画面风格 |

人物选择依赖同一会话中的书籍路径、编号和 book 标识，换书或新会话请重扫。样书里的 3 和 4 是一对译名。人物按语言行为线索、提及次数和时间跨度排序，每页 12 人，一批最多 6 人。候选通过中文叙事规则和少量英语动词识别。译名使用常见译字归一、增减字和近距离同场排除规则，结果是待核对建议。可用加号手工指定同人异名。规则会漏人、误判，也无法可靠分辨全书同名的不同人物。

首次扫描只输出候选数据，不给模型整本书。初次概览或单期取样默认每人最多 1800 个归一化正文字符，分时段优先抽取选择、习惯与对话片段。字符数不等于 token 数。短书、稀疏角色、重复段落可能取到更少。偏移从 0 开始，按归一化文本计。TXT 和 Markdown 支持 UTF-8、GB18030、带 BOM 的 UTF-16。EPUB 按 spine 阅读次序解析 UTF-8 章节，暂不支持加密文件。每卷含 EPUB 解压总量上限 64 MiB。

### 图片精细反推

在图片页选择底模和提取范围。默认由当前对话看图，单次文字要求优先。纯画风、纯角色保存独立片段，替换主体或场景时使用完整模板。Krea 2、MOSS Image 和 SDXL 调整 ComfyUI 正向词组织方式，适配效果需实际出图判断。

- `#图片# 只提取画风，用 Krea 2，外部复审` 可单次请求文字校对。常开开关会让宿主每次尝试复审一次，可能计费。宿主必须支持图片和本地命令。失败时继续本地保存。
- `#图片# 第一张是参考，第二张是成图，只修画法` 会引导宿主对照两图与本地测量，记录偏差并另存提示词。不会自动排队生成图片。
- 本地 LoRA 只按文件名筛选候选，不加载、下载或保证兼容。默认目录为用户目录下 ComfyUI/ComfyUI_windows_portable/ComfyUI/models/loras，也可用 COMFYUI_ROOT 指向包含 models 的目录。

### 图片细节与对照

聊天生图时，直接发送图片记录里的 `zh.txt` 或 `en.txt` 任意一份。也可复制全文，再补一句「只把伞换成透明的，保留画法与构图」。两个文件分别包含画法、填好主体的场景描述和需要避开的偏差。贴近原图时还会加入构图和已知画幅。只提取画风时不锁定原构图。旧记录保持原样。

- `#图片# @原图.jpg 尽量贴近原图`。让宿主核对物件数量、主体占比、画面边缘、局部纹理和遮挡。请把原图和 `ComfyUI.md` 一起交给能使用参考图的 AI。只有文字时，布局和笔触的还原能力有限。
- `#图片# @原图.jpg 只提取画风，替换主体`。使用 style 模式，保留光色、用笔、材质，允许新构图。
- `#图片# 对比 @原图.jpg 和 @生成图.png`。先标明哪张是原图。CLI 用 `image "原图" --compare "生成图"` 测量灰度均值、亮暗面积、饱和度和九宫格亮度差。启用取色时，还会分别比较暗部、中间调、亮部的平均 RGB，面积低于 1% 的区间略过。差值为成图减原图，不能用来判断物件语义或画风相似度。
- `save image "临时JSON" --reference "原图"` 将像素统计写入卡片，不复制图片。使用 style / style_zh、composition / composition_zh、negative / negative_zh 分别记录双语画法、构图、排除项。variables 提供英文模板默认值，zh 填写完整中文场景。`prompt.json` 和 `ComfyUI.md` 保留可编辑模板，短提示、位置和细节由能看图的宿主填写。短提示只描述原画面，替换主体时应同步改写。

### 将画风交给 ComfyUI

图片和视频记录中，单独把 `ComfyUI.md` 发给能操作 ComfyUI 的 AI 即可。例如「请保留画风和运镜，主体换成红狐狸，在我连接的 ComfyUI 中生成一段视频」。文件附带英文提示词模板、替换变量和中文对照，可记录固定风格、负向词、原始参数、建议参数和动作时间轴。缺少信息时由接手的 AI 结合本机工作流补全或询问。请保留需要的首帧或参考图，文件中不嵌入原始素材。

此文件用于让 AI 填写已有工作流。ComfyUI 编辑器无法直接导入 Markdown。生成需要已连接的 ComfyUI、兼容模型及节点，插件提取时不会自动启动渲染。

图片和视频分析需要宿主模型能实际看图。普通图片只能估计提示词。PNG 读取 parameters 和部分 ComfyUI prompt 节点，单独存在的 workflow 仅尝试读取 CLIPTextEncode 文本。视频默认抽 8 帧，时间为估算值，可能漏掉短动作。批量渲染由外部 AI 和 ComfyUI 工作流完成。插件本身不训练模型或追踪骨骼。

### 自适应深度蒸馏

DSH 聊天输入框左侧的漏斗按钮打开右侧设置抽屉。也可用侧栏「提示词蒸馏器」。Codex 用 Settings.cmd 启动可收起的独立右侧窗。两端共用设置，改动后请重新打开另一端的设置页读取。启用自动模式时，长篇使用自适应，短篇保留普通采样。选人时也可以指定“自适应深度”“固定分期”或“普通采样”。

人格卡不设成品字数上限。首轮在本地按阶段挑出不同情境的言行，补充爱护、嫉妒、恐惧、掩饰、后悔和日常习惯等线索。自动长篇和自适应模式会提示宿主 AI 按需补读，直到新材料不再改变人物判断。补读和长篇输出会多用 token，实际长度取决于宿主模型。需要节省时可指定“只看首轮”或选择固定分期、普通采样。

可在原 select 命令后加 --at 1200 读关键片段前后文，或加 --focus 道歉 原谅 按字面检索人名附近含任一词的场景。一次只用一种方式。检索每页至多四处，按 --page 2 继续。偏移指向原文定位点，片段包含前文。对话、回忆和旁人猜测都需要核对。关键词只用于筛选，不自动判定感情或动机。

图片可关闭五色提取和元数据读取。视频可启用智能抽帧，先在本地检查上限四倍的缩略帧，保留变化画面和首尾。相似画面可能只给一帧，分析精细动作时请关闭去重并缩短范围。

### 如何选时期

在原聊天中用首行口令回复。AI 会沿用当前书籍和人物编号。

| 你的消息 | 结果 |
|---|---|
| `#文本# 选 1，先列时期` | 查看这个人的时期、原文章段和差异，再决定 |
| `#文本# 选 1，前期和后期，分开保存` | 两个独立目录，每个目录各有中文和英文 Markdown |
| `#文本# 选 1，只用第8章到第12章` | 两端章节都包含，补读也限定在这个范围 |
| `#文本# 选 1，合并版` | 一个目录，单独列出需要切换的设定 |

未指定时期且没有明显变化时直接生成。按人物分别选择不同时间段可以分次发送。遇到倒叙、失忆、平行时间线，优先指定与你需要的状态对应的章节。若要避免剧透，可直接给出截止章节。先前已输入同一对话的内容无法从模型记忆中删除，扮演时建议新开聊天，只复制所选卡的正文。

命令行在原 `select 文件 book值 人物编号` 后追加以下任选一项。

- `--period 前期 后期` 按原文位置选择一个或多个时期。每个时期单独使用一次取样预算。
- `--chapters 第8章 第12章` 使用扫描识别的原章名。单章重复写两次。章名重复或无法识别时用字符范围。
- `--span 1200 3500` 按归一化后的字符位置，从 0 起算，包含起点，排除终点。

返回的 span、anchors 和证据偏移均以全书为准。用 `--focus` 或 `--at` 补读时保留上述范围，偏移回查一次只选一个时期。独立卡使用 profile=persona，period 填返回的时期标签，省略 stages。若没有本人证据，需调整范围或跳过。

### 分阶段人格

在 DSH 侧栏或 Settings.cmd 选择文本采样模式。自动模式遇到归一化后 3600 字符及以上的小说就分期，短文沿用普通采样。也可在选人时写 `#文本# 选 1 5 分阶段` 或 `#文本# 选 1 普通采样`。CLI 的 select 子命令支持 --mode auto、adaptive、staged、flat。

有可靠章节标题时按章数分三段，否则按文本位置三等分。未指定范围时每人共享首轮取样预算，默认每期上限 600 个字符，优先截取本人发言和行动。缺少直接证据的阶段留空。按全书位置分段无法自动定位每个人的转折点，倒叙、转述、同名和多人共用称谓仍需复核。

每个人物的每个选定时期或合并版都只保存两份 Markdown 文档，分别是 `中文.md` 和 `English.md`。开头的纯文本块可以整段复制。先写身份、关系和当前处境，再用关键取舍、称呼、说话习惯与原创台词写出差异。区分角色已经知道的事和仍不知情的事，最后写清底线。缺少依据的栏目省略。分期变化和出处放在复制区外，只在切换时期时采用对应调整。结构参考 [Teasa 人设卡指南](https://teasa.ai/zh-CN/guides/ai-persona-prompt)，不受该站输入框字数限制。

例如输入 `#文本# 选 1，以重逢前为准，不要让角色提前知道结局`。若未指定聊天身份，保留原作人物关系。章号、偏移等原文定位放在文末。侧栏也可读取 JSON 记录。

可用 tests/measure.py 对 Project Gutenberg 第 24264 号《紅樓夢》原始 TXT 复测。参数依次为小说、pd.py、输出 JSON。需另装 tiktoken，使用 o200k_base 统计首屏人物表与两人摘录，不含模型指令和生成。日常插件无需分词器。

## 命令行示例

在项目根目录使用 PowerShell。所有命令只处理指定文件。复用模板的命令从标准输入读取 JSON，不改变原卡。

```powershell
$pd = 'plugins/prompt-distiller/core/pd.py'
python -X utf8 $pd overview 访谈.docx --dialogue --page 1
python -X utf8 $pd overview 小说.txt --focus 决定 拒绝 --span 0 3000
python -X utf8 $pd image 图1.png --more 图2.png 图3.png
python -X utf8 $pd image 参考.png --compare 成图.png --region 0 0 50 50
python -X utf8 $pd video 片段.mp4 --start 5 --end 12 --frames 12 --uniform --subtitles 片段.srt
'{"subject":"a black cat"}' | python -X utf8 $pd render prompt.json
```

`save image` 使用多图或局部时，在 `--reference 图1.png` 后附上同样的 `--more` 或 `--region`。视频草稿的 `shots` 数组每项包含秒数 `start`、`end`、双语描述 `zh`、`en` 和可选的镜头说明 `camera`。时间按先后排列且不可重叠。文本与视频外部复审用 `review 草稿.json --kind text --once` 或 `--kind video --once`，只在同意本次发送草稿时运行。

## 文件和隐私

- 默认输出在用户目录下的 PromptLibrary。文本按人物或文风保存中英两份 Markdown，图片和视频额外生成 ComfyUI.md，并保留 en.txt、zh.txt 和 prompt.json。每次新建目录，保留历史版本。模型用于提交的临时 JSON 放在输出目录以外。
- 用户目录下的 .prompt-distiller 保存 settings.json、index 人物索引和 frames 抽帧缓存。原始书籍不复制。缓存含人名或图像，用完可手工清理。模型会接收候选、选中片段或图像，宿主也可能单独处理上传的文件。
- DSH 的设置接口只接受本机连接和带指定请求头的同源浏览器请求。宿主远程访问模式请改用本机设置窗口。

## 卸载和开发

先退出 DSH。按实际安装目标撤销，素材及设置保留。

```powershell
codex plugin remove prompt-distiller@distiller-local
codex plugin marketplace remove distiller-local
dsh plugin --profile desktop remove dsh-prompt-distiller
dsh plugin --profile web remove dsh-prompt-distiller
```

源码中 plugins/prompt-distiller/core 是唯一核心，dsh 是 DSH 的入口。运行 `python -X utf8 build.py` 生成 DSH 包、Windows 压缩包和校验文件。每次发布正式版都要附上 `Prompt-Distiller-Windows.zip` 和 `SHA256SUMS.txt`，以保持固定下载链接有效。运行 `python -X utf8 -B -m unittest discover -s tests`、`node tests/bridge.mjs` 和 `node tests/sidebar_upgrade.mjs` 做离线测试。

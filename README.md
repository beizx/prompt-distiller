# 提示词蒸馏器 · Prompt Distiller

[下载 Windows 版 v1.4.0](https://github.com/beizx/prompt-distiller/releases/download/v1.4.0/Prompt-Distiller-Windows.zip) · [SHA-256 校验文件](https://github.com/beizx/prompt-distiller/releases/download/v1.4.0/SHA256SUMS.txt) · [使用说明](USAGE.md) · [版本记录](CHANGELOG.md) · [历史版本](https://github.com/beizx/prompt-distiller/releases)

在 Codex 或 DeepSeek Harness（DSH）里附上作品，用一行口令提取人物、画风或运镜。每次生成的中英文提示词单独保存。安装 Codex++ 侧栏后，还能搜索历史记录、替换主体和复制提示词。

**v1.4.0** 新增 [Anima 画师与画风融合](USAGE.md#anima-画师与画风)、[相似度控制](USAGE.md#指定相似度)和[三级复核](USAGE.md#三级复核)。使用 v1.3.0 的用户可以[直接升级](#更新已有安装)。

[首次安装](#首次安装) · [使用示例](#使用示例) · [配置复审服务](#可切换复审服务) · [常见问题](USAGE.md#常见问题) · [文件和隐私](#文件和隐私)

## 使用示例

把口令写在消息第一行开头，标签后留一个空格。附上对应文件后即可试用。

| 提取目标 | 可直接发送的口令 | 主要输出 |
|---|---|---|
| 文本 | `#文本# 提炼这段访谈的说话语气、称呼和句式，七成像` | `中文.md`、`English.md` |
| 图片 | `#图片# 用 Anima，自动匹配画师，画风相似 90%，主角换成黑猫` | `zh.txt`、`en.txt`、`prompt.json`、`ComfyUI.md`，Anima 画风卡另附 `Anima.txt` |
| 视频 | `#视频# 分析第 5 到 12 秒的动作与运镜，给出双语分镜` | 双语提示词、模板和工作流说明，有有效分镜时另附 `分镜.md` 和 `分镜说明.srt` |

选择 Anima 并匹配到画师后，可比较**仅画师标签、仅画风描述、两者融合**三套正向词。匹配依据来自参考图的画风描述。画师标签不能鉴定原作者，相似度目标也不保证实际出图达到指定比例。提取提示词无需安装 ComfyUI，生成图片需要另备模型和工作流。

当前对话负责理解素材和撰写草稿，插件在本机读取、测量、抽帧和归档。**外部复审默认关闭**。启用后，插件会将提炼后的文字发给所选服务，可能产生费用。宿主本身的文件上传、权限和计费规则仍然适用。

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
dsh plugin --profile desktop add (Resolve-Path '.\dist\dsh-prompt-distiller-1.4.0.tgz').Path --ignore-scripts
```

Codex 重新打开会话，在 CLI 输入 `/hooks`，检查 prompt-distiller 的 UserPromptSubmit 命令。按 [官方说明](https://developers.openai.com/codex/hooks) 审阅并信任后自动口令才会工作。命令从插件的 core 目录运行 pd.py hook，检查当前用户文本开头。未信任时只能依赖技能是否被选中。若宿主要求对项目目录外的输出授权，请选一个允许写入的保存路径或按宿主提示授权。

DSH 重新打开后检查插件是否启用，点左侧的「提示词蒸馏器」。Codex 版用随包的 Settings.cmd 打开本地设置窗口，两个入口共用同一份设置。

### 依赖和验证

- 读取 TXT、Markdown、EPUB、DOCX 和字幕只需 Python 标准库。图片和视频使用 `python -m pip install pillow opencv-python`，读取文字 PDF 使用 `python -m pip install pymupdf`。
- 在安装目录运行 `python -X utf8 -B .\plugins\prompt-distiller\core\pd.py scan .\示例小说.txt`，应返回 4 名候选。打开新会话，附上同一文件并发送 `#文本# 列出人物`，再发送 `#文本# 选 1`。
- 查看启用状态时，Codex 用 `codex plugin list --marketplace distiller-local`，DSH 桌面版用 `dsh plugin --profile desktop list`。

## 更新已有安装

1. 先关闭 DSH（包括托盘）和独立设置窗口。下载并校验新版 Windows ZIP，暂存到空目录，确认其中的 Codex、Codex++ 和 DSH 均为 1.4.0。
2. 备份原安装目录。将新版文件合并到原安装位置，保留旧版 DSH 安装包直到升级完成。请勿将 ZIP 覆盖到开发用的 Git 仓库。下载脚本遇到已有目录会退出。
3. 在原安装位置重新执行上方对应的安装命令。使用安装脚本更新 Codex 时，已有的旧版蒸馏器侧栏会同步更新，保留原开关状态。更新后在 Codex++ 中热重载拓展。重开宿主，检查插件版本、口令和保存位置。
4. 设置和提示词库独立于安装包。新版本默认沿用旧路径，修改保存位置前无需迁移历史记录。

升级后可按[使用说明](USAGE.md#第一次使用)试跑示例。若需回退，先退出宿主，恢复备份的安装目录并重新安装对应版本。请保留设置和提示词库备份。

## Codex++ 侧栏（可选）

安装上面的 Codex 插件 1.4.0 后，运行 `python -X utf8 install_sidebar.py`。在 Codex++ 管理页点「热重载拓展」。打开「自定义侧边栏」，在下方 Codex++ 分组勾选「提示词蒸馏器」，拖动右侧手柄或聚焦后按上下键。勾选状态与组内位置在当前客户端本地保存。隐藏入口不会关闭聊天口令。

点击入口编辑三类提取设置，保存后与原独立窗口共用配置。点击「查看最近记录」、选择分类或输入关键词按回车后读取本地归档。若安装了「隐藏 Codex++ 侧栏按钮」，只对蒸馏器入口单独放行。可在拓展管理器停用或移除「提示词蒸馏器」，不会删除本地提示词库。

侧栏适配 Codex++ 2.9.19 的自定义分组，升级后若分组结构有变化，可用 Settings.cmd。复测需要本机 Edge、Node、Python Playwright 和本项目源码。将环境变量 CODEXPP_SOURCE 指向 BigPizzaV3/CodexPlusPlus v2.9.19 源码目录，运行 `python -X utf8 -B tests/sidebar.py`。测试在独立页面加载该版本侧栏函数，模拟页面注册和消息桥接，使用真实后端与临时配置。

如果设置页空白或提示找不到 pd.py，请先确认 Codex 插件已安装并启用。在解压目录运行 `python -X utf8 install_sidebar.py --update-existing`，然后在 Codex++ 管理页点「热重载拓展」，重新打开蒸馏器。原设置和提示词库无需搬动。

## 换电脑时发给 AI

> 请从 https://github.com/beizx/prompt-distiller 下载最新版提示词蒸馏器，按 README 校验并解压到 Windows 当前用户的固定目录。检查已有的 Codex、Codex++ 和 DeepSeek Harness，只给已安装的宿主安装对应插件。保留已有设置和提示词库，用示例小说验证，告诉我还需要手动确认的步骤。

换机后如需沿用旧数据，请单独迁移 `%USERPROFILE%\.prompt-distiller\settings.json` 和原提示词库，重新检查保存路径。公开下载包不含个人数据。

## 可切换复审服务

在「三级复核」中选择服务、模型与需要自动复核的类型。[查看复核流程及单次请求方法](USAGE.md#三级复核)。当前对话负责看图，外部模型只接收文字草稿。默认沿用百炼，自动复审默认关闭。切换服务时会清除原模型 ID 并关闭自动复审。保存后可用 `#图片# 提取画风，请用已选外部模型复审` 单次调用。失败时不会转发给其他服务。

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
- CLI `review 草稿.json --once` 仅在本次明确同意时使用。建议由宿主对照原素材确认后再保存。仅执行 save 不会触发网络请求。

## 文件和隐私

- 复核待办暂存在用户目录的 `.prompt-distiller/reviews`，包含建议和草稿指纹。成功归档后移除对应待办。放弃复核时可手动清理残留记录。

- 默认输出在用户目录下的 PromptLibrary。文本按人物或文风保存中英两份 Markdown，图片和视频保留 `ComfyUI.md`、`en.txt`、`zh.txt` 和 `prompt.json`。Anima 画风卡另附 `Anima.txt`。每次新建目录，保留历史版本。模型用于提交的临时 JSON 放在输出目录以外。
- 用户目录下的 .prompt-distiller 保存 settings.json、index 人物索引和 frames 抽帧缓存。原始书籍不复制。缓存含人名或图像，用完可手工清理。模型会接收候选、选中片段或图像，宿主也可能单独处理上传的文件。
- DSH 的设置接口只接受本机连接和带指定请求头的同源浏览器请求。宿主远程访问模式请改用本机设置窗口。

[命令行示例与复核裁决](USAGE.md#命令行示例)

## 卸载和开发

先退出 DSH。按实际安装目标撤销，素材及设置保留。

```powershell
codex plugin remove prompt-distiller@distiller-local
codex plugin marketplace remove distiller-local
dsh plugin --profile desktop remove dsh-prompt-distiller
dsh plugin --profile web remove dsh-prompt-distiller
```

源码中 plugins/prompt-distiller/core 是唯一核心，dsh 是 DSH 的入口。运行 `python -X utf8 build.py` 生成 DSH 包、Windows 压缩包和校验文件。每次发布正式版都要附上 `Prompt-Distiller-Windows.zip` 和 `SHA256SUMS.txt`，以保持固定下载链接有效。运行 `python -X utf8 -B -m unittest discover -s tests`、`node tests/bridge.mjs` 和 `node tests/sidebar_upgrade.mjs` 做离线测试。

# Edge TTS 汽车质量英文跟读工具

一个面向汽车制造业 / 项目质量英文文章的本地文本转语音工具。它可以把英文文章生成清晰的美式英文 MP3，并尽量同时生成 SRT 字幕，适合听力、影子跟读和项目质量英语训练。

默认配置偏向“培训老师讲解”风格：

- 美式男声：`en-US-AndrewNeural`
- 语速：`-13%`
- 音高：`+1Hz`
- 音量：`+0%`
- 自动优化常见汽车质量缩写读法，例如 `APQP`、`PPAP`、`PFMEA`、`SOP`
- 自动增加部分自然停顿，让长句更适合跟读

> 注意：`edge-tts` 需要联网访问 Microsoft Edge 在线语音服务。不要把公司保密文件、客户敏感资料、内部质量问题报告全文输入或上传到在线 TTS 服务。

## 功能

- 本地 GUI 界面：直接粘贴英文文章，一键生成 MP3 + SRT
- 自动保存文章原文到 `articles`
- 自动输出音频和字幕到 `output`
- 支持自定义文章标题 / 文件名
- 支持切换 Edge TTS 人声
- 支持调整语速、音高、音量
- 自动处理汽车质量英文常见缩写发音
- 保留命令行版，适合脚本化使用

## 项目结构

```text
.
├─ tts_gui.py          # 推荐使用：本地图形界面
├─ run_gui.bat         # Windows 双击启动 GUI
├─ tts_edge.py         # Edge TTS 核心生成逻辑
├─ run_tts.bat         # 命令行版双击运行脚本
├─ tts.py              # 通用命令行 TTS 工具
├─ article.txt         # 命令行版默认输入文章
├─ requirements.txt    # Python 依赖
├─ articles/           # GUI 自动保存的文章原文
└─ output/             # 生成的 MP3 和 SRT
```

## 环境要求

- Windows
- Python 3.10 或更新版本
- 可联网访问 Microsoft Edge TTS 服务

安装 Python 时建议勾选：

```text
Add python.exe to PATH
```

## 安装

进入项目目录：

```powershell
Set-Location E:\AI\TTS
```

如果你想创建虚拟环境：

```powershell
python -m venv .venv
```

安装依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果不使用虚拟环境，也可以运行：

```powershell
python -m pip install -r requirements.txt
```

## 推荐用法：图形界面

双击：

```text
run_gui.bat
```

然后在窗口中：

1. 粘贴英文文章。
2. 填写文章标题 / 文件名。
3. 选择人声，默认 `en-US-AndrewNeural`。
4. 调整语速、音高、音量，默认 `-13%`、`+1Hz`、`+0%`。
5. 点击 `生成 MP3 + SRT`。

生成后会得到：

```text
articles\你的文章标题.txt
output\你的文章标题.mp3
output\你的文章标题.srt
```

如果文件名重复，程序会自动追加 `_02`、`_03`，避免覆盖旧文件。

GUI 按钮说明：

- `加载 TXT`：导入已有英文文章
- `用首行做文件名`：把文章第一行作为文件名
- `清空`：清空当前文本框
- `打开输出文件夹`：打开 `output` 目录

## 命令行用法

如果你想继续使用固定的 `article.txt`：

1. 打开 `article.txt`
2. 粘贴英文文章并保存
3. 双击 `run_tts.bat`

也可以在 PowerShell 中运行：

```powershell
.\.venv\Scripts\python.exe -u .\tts_edge.py
```

默认输出：

```text
output\automotive_article.mp3
output\automotive_article.srt
```

## 默认语音参数

默认参数在 `tts_edge.py` 顶部：

```python
VOICE = "en-US-AndrewNeural"
RATE = "-13%"
PITCH = "+1Hz"
VOLUME = "+0%"
```

可调整建议：

- 更慢：`RATE = "-18%"` 或 `RATE = "-20%"`
- 更接近正常速度：`RATE = "-8%"` 或 `RATE = "+0%"`
- 语气更稳：`PITCH = "+0Hz"`
- 语气更有起伏：`PITCH = "+2Hz"`

常用美式英文声音：

```text
en-US-AndrewNeural
en-US-GuyNeural
en-US-JennyNeural
en-US-AriaNeural
en-US-AndrewMultilingualNeural
```

查看可用声音：

```powershell
.\.venv\Scripts\python.exe .\tts.py --list-voices --language en-US
```

## 汽车质量缩写发音优化

程序会在生成语音前对文本做预处理，让常见缩写尽量逐字母朗读：

| 原文 | 朗读优化 |
| --- | --- |
| SOP | S-O-P |
| APQP | A-P-Q-P |
| PPAP | P-P-A-P |
| PFMEA | P-F-M-E-A |
| DFMEA | D-F-M-E-A |
| FMEA | F-M-E-A |
| MSA | M-S-A |
| SPC | S-P-C |
| Cpk / CPK | C-P-K |
| Ppk / PPK | P-P-K |
| FPY | F-P-Y |
| FTQ | F-T-Q |
| OEM | O-E-M |
| SQE | S-Q-E |
| AQE | A-Q-E |
| PQE | P-Q-E |
| EOL | E-O-L |
| DV | D-V |
| PV | P-V |

如果你需要增加新的缩写，可以修改 `tts_edge.py` 中的 `ACRONYM_REPLACEMENTS`。

## 停顿和跟读优化

`tts_edge.py` 中的 `preprocess_text(text: str) -> str` 会做以下处理：

- 保留段落结构
- 每句话尽量单独处理
- 在长句中对 `because`、`although`、`but`、`while`、`which`、`including` 等位置增加自然停顿
- 对 `however`、`for example`、`in reality`、`ultimately` 等开头短语增加轻微停顿
- 输出字幕时把单条字幕控制得更短，方便跟读

这不是复杂的本地大模型处理，只是稳定可控的文本预处理，适合日常复用。

## 常见问题

### 双击 run_gui.bat 没反应

可以在 PowerShell 中手动运行，查看错误信息：

```powershell
Set-Location E:\AI\TTS
.\.venv\Scripts\python.exe -u .\tts_gui.py
```

如果提示找不到 Python，请重新安装 Python，并勾选 `Add python.exe to PATH`。

### 卡在 Connecting to Microsoft Edge TTS service

通常是网络、VPN、代理、防火墙或 Microsoft Edge TTS 服务访问受限。

可以尝试：

- 确认电脑能正常联网
- 切换网络后重试
- 开启或关闭 VPN / 代理后重试
- 稍等几分钟后再次运行

### pip 不是内部或外部命令

不要直接运行 `pip`，使用：

```powershell
python -m pip install -r requirements.txt
```

或者：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### edge-tts 安装失败

先升级 pip：

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

如果公司网络限制 PyPI 访问，需要切换网络或配置代理。

### MP3 或 SRT 没有生成

请检查：

- 是否已安装依赖
- 是否可以联网
- 文章内容是否为空
- 输出目录是否有写入权限
- 终端或 GUI 日志中是否有错误提示

### 缩写仍然读错

打开 `tts_edge.py`，在 `ACRONYM_REPLACEMENTS` 中添加规则，例如：

```python
(r"ABC", "A-B-C"),
```

保存后重新运行即可。

## 隐私和合规提醒

本工具使用 `edge-tts`，它会联网调用 Microsoft Edge 在线语音服务。请不要输入：

- 公司保密文件全文
- 客户敏感资料
- 内部质量问题报告全文
- 未公开项目数据
- 供应商敏感信息

如果文章涉及真实项目，建议先脱敏后再生成语音。

## 依赖

```text
edge-tts>=7.0.0
```

## 说明

这个项目的目标是简单、稳定、可复用。它不使用 CUDA、本地大模型、Coqui、Tortoise 或 XTTS。

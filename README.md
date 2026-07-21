# make-short-video

> 做一分钟书单视频，最折磨人的往往不是写文案，而是配音、字幕、画面和节奏永远对不上。
>
> `make-short-video` 让你只说一句话，就在 Codex 内得到一条经过研究、配音、对轴、渲染和质检的中文竖屏 MP4。
>
> Turn one sentence into a researched, narrated, captioned, and validated Chinese vertical MP4—entirely inside Codex.

[![GitHub Stars](https://img.shields.io/github/stars/tianyayu6/make-short-video?style=flat-square)](https://github.com/tianyayu6/make-short-video/stargazers)
[![Forks](https://img.shields.io/github/forks/tianyayu6/make-short-video?style=flat-square)](https://github.com/tianyayu6/make-short-video/forks)
[![Issues](https://img.shields.io/github/issues/tianyayu6/make-short-video?style=flat-square)](https://github.com/tianyayu6/make-short-video/issues)
[![Last Commit](https://img.shields.io/github/last-commit/tianyayu6/make-short-video?style=flat-square)](https://github.com/tianyayu6/make-short-video/commits/main)
[![License](https://img.shields.io/github/license/tianyayu6/make-short-video?style=flat-square)](LICENSE)

![《活着》示例视频的九帧质检联系表](docs/assets/demo-contact-sheet.jpg)

**[中文](#中文) | [English](#english)**

---

<a name="中文"></a>
## 中文

### 一句话安装

```bash
npx skills add tianyayu6/make-short-video
```

安装后，在 Codex 中直接说：

```text
$make-short-video 用《活着》生成一条视频
```

也可以自然覆盖默认参数：

```text
用《小王子》做一条 35 秒视频，男声，不要 BGM
做一条 30 秒咖啡店开业视频，面向附近上班族
把刚才的视频改成更克制的配音，保留页面和字幕，输出 v2
```

### 你会得到什么

- 9:16、1080×1920、30fps、H.264/AAC 的成片，硬性短于 59 秒。
- 经过可靠来源核对的图书事实与来源记录。
- 三个内容角度、最终逐字稿、6–8 个视觉节拍和原生竖屏画面。
- 本地 Piper 中文连续旁白，最终音频经过 Whisper 对轴和逐字复核。
- 无鼓点、无主旋律抢占的原创氛围 BGM，并在人声出现时自动下沉。
- 字幕、项目清单、草稿、高清成片、媒体参数报告和代表帧联系表。
- `v2/v3` 式版本保留，不覆盖旧成片或已确认素材。

### 前置条件

- [ ] **Windows 10/11 + PowerShell 5.1 或更高。** 运行 `$PSVersionTable.PSVersion` 检查。
- [ ] **Codex Desktop 或具备内置网页研究与生图能力的 Codex。** 本 Skill 不调用第三方生成 API。
- [ ] **Node.js 22+。** 运行 `node --version` 检查；缺少时从 [nodejs.org](https://nodejs.org/) 安装。
- [ ] **Windows Package Manager。** 运行 `winget --version` 检查；它用于首次安装 FFmpeg 和 eSpeak-NG。
- [ ] **约 3–5 GB 可用磁盘空间。** 首次运行会下载本地语音、中文多音字和 Whisper 模型。

### 首次初始化

1. 安装 Skill：

   ```powershell
   npx skills add tianyayu6/make-short-video
   ```

   验证：

   ```powershell
   npx skills add tianyayu6/make-short-video --list
   ```

2. 安装固定的视频运行环境和本地模型：

   ```powershell
   powershell -ExecutionPolicy Bypass -File "$HOME\.agents\skills\make-short-video\scripts\bootstrap.ps1" -InstallSystemDependencies -InstallModels
   ```

   看到 `make-short-video runtime is ready.` 即表示完成。

3. 回到 Codex，用一句自然语言触发。Skill 会在当前工作区创建 `short-video-runs/<时间-主题>/`。

### 工作流

```text
一句话需求
  → 核对事实与选择角度
  → 定稿连续旁白
  → 生成竖屏分镜图
  → 本地 Piper 配音
  → Whisper 强制对轴
  → 克制氛围音乐与自动闪避
  → HyperFrames 草稿检查
  → 高清 MP4 + 质检报告
```

最终旁白是唯一时间轴。画面、字幕、场景、转场与结尾全部跟随最终音频，而不是先猜时长再硬拉素材。

### 本地与隐私

- 配音、转写、BGM 合成、混音和视频渲染都在本机完成。
- 不需要豆包、火山、ElevenLabs、剪映或其他第三方 API Key。
- 只允许 Codex 内置网页研究与生图能力，以及首次下载开源软件和模型。
- 如果本地配音或内置生图不可用，流程会保留检查点并暂停，不会暗中改用收费服务。

### 限制与许可

- 当前自动化脚本面向 Windows；macOS/Linux 尚未提供等价安装脚本。
- 图书模式需要联网核对公开资料；资料不足或书名歧义时会询问一次。
- 内置生图能力是否可用取决于当前 Codex 环境。
- 默认 `zh_CN-xiao_ya-medium` 模型的数据来源标注为非商业用途。商业发布前请自行核对 [模型说明](https://huggingface.co/rhasspy/piper-voices/tree/main/zh/zh_CN/xiao_ya/medium) 及相关数据许可。

### 常见问题

| 问题 | 解决方法 |
|---|---|
| `Missing: ...` | 使用 `-InstallSystemDependencies -InstallModels` 重新运行 `bootstrap.ps1`。 |
| 中文配音模型下载超时 | 保持网络连接后重试；脚本使用较长下载超时，已完成的模型不会重复下载。 |
| 旁白识别低于 90% | 修改容易误读的写法或标点后重新生成，不要手工猜字幕时间。 |
| 成片超过 59 秒 | 缩短 `script.txt`，重新生成整篇连续旁白并重新对轴。 |
| BGM 抢人声 | 降低 `prepare_audio.ps1` 中的 bed 音量，或在需求中直接说“不要 BGM”。 |
| 渲染浏览器缺失 | 再运行首次初始化；它会执行 HyperFrames 的浏览器安装检查。 |

### 致谢

- [HyperFrames](https://www.npmjs.com/package/hyperframes) — HTML/GSAP 视频合成与渲染。
- [GSAP](https://gsap.com/) — 动画时间轴。
- [Piper](https://github.com/OHF-Voice/piper1-gpl) — 本地神经网络语音合成。
- [xiao_ya Mandarin voice](https://huggingface.co/rhasspy/piper-voices/tree/main/zh/zh_CN/xiao_ya/medium) — 默认普通话女声模型。
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — 本地转写和时间戳。
- [FFmpeg](https://ffmpeg.org/) — 音频处理、封装和媒体检查。

### Star History

[![Star History Chart](https://api.star-history.com/svg?repos=tianyayu6/make-short-video&type=Date)](https://star-history.com/#tianyayu6/make-short-video&Date)

---

<a name="english"></a>
## English

### Install

```bash
npx skills add tianyayu6/make-short-video
```

Then ask Codex naturally:

```text
$make-short-video Create a video about The Little Prince
Make a 30-second vertical launch video for a coffee shop, with no BGM
Keep the visuals and captions, but regenerate the narration and deliver v2
```

### What it does

- Produces a validated 9:16 MP4 under 59 seconds.
- Researches book facts from public sources and saves claim-level notes.
- Generates a script, 6–8 visual beats, vertical images, captions, and versioned project files.
- Uses local Piper Mandarin TTS and local Whisper alignment—no third-party generation API or API key.
- Builds a restrained, rhythm-free ambience bed and ducks it under narration.
- Renders a draft and final with HyperFrames, then checks media parameters and representative frames.

### Requirements

- [ ] Windows 10/11 with PowerShell 5.1+
- [ ] Codex with built-in web research and image generation
- [ ] Node.js 22+
- [ ] `winget`
- [ ] About 3–5 GB of free disk space for local dependencies and models

Run the one-time setup:

```powershell
powershell -ExecutionPolicy Bypass -File "$HOME\.agents\skills\make-short-video\scripts\bootstrap.ps1" -InstallSystemDependencies -InstallModels
```

### Limits

- Automation scripts currently target Windows.
- Book mode needs internet access for factual verification.
- Built-in image generation must be available in the active Codex environment.
- The default Mandarin voice model references a non-commercial dataset license; review the [model card](https://huggingface.co/rhasspy/piper-voices/tree/main/zh/zh_CN/xiao_ya/medium) before commercial distribution.

### Troubleshooting

| Problem | Fix |
|---|---|
| Missing local dependency | Re-run `bootstrap.ps1` with both install switches. |
| Voice download timeout | Retry with a stable connection; completed files are cached. |
| Alignment below 90% | Rewrite ambiguous pronunciation and regenerate the full narration. |
| Video exceeds 59 seconds | Shorten the script, regenerate narration, and rebuild timing. |
| Music masks speech | Request “no BGM” or lower the bed level before mixing. |

See the acknowledgements and license notes in the Chinese section above.

# Subtitle Aligner / 字幕对齐工具

A tiny, zero-dependency tool that renames and copies(or moves) external `.ass` subtitle
files to match your `.mkv` filenames, so mpv (and other players) auto-load
them.

一个零依赖的小工具：把字幕组发布的 `.ass` 字幕文件按照集数自动重命名并复制(或者移动)到
你的 `.mkv` 视频文件夹下，让 mpv 等播放器在打开视频时自动加载对应字幕。

> mpv only auto-loads an external subtitle when its filename matches the video's
> stem exactly (e.g. `Show - 01.mkv` ↔ `Show - 01.ass`). When the video and the
> subtitle come from different release groups, the names rarely match — this
> tool fixes that.

> mpv 只有在字幕文件名与视频文件名"主干"完全一致时才会自动加载（例如
> `Show - 01.mkv` ↔ `Show - 01.ass`）。视频组和字幕组通常用不同的命名规则，
> 名字对不上时 mpv 就不会自动加载——这个小工具就是用来解决这个问题的。

---

[English](#english) · [中文](#中文)

---

## English

### Features

- **Zero dependencies** — pure Python standard library (no `pip install`).
- **GUI and CLI** — pick whichever you prefer.
- **Smart matching** — extracts episode numbers from many common anime
  filename styles: `S01E12`, `第12话`, `E12`, ` - 12 `, `[12]`, with `v2`/`v3`
  revisions and resolution/codec noise (`1080p`, `x264`, `10bit`, CRC32) stripped.
- **Works on any file-type pair** — defaults are `.mkv` + `.ass` (the original
  video/subtitle use case), but the extensions are configurable, so the same
  tool works for `.mp4` + `.srt`, `.flac` + `.lrc`, `.mp3` + `.lrc`, or any
  A/B pair that shares an episode/track number.
- **Preview before acting** — see exactly which subtitle will be paired with
  which video, and which existing files would be overwritten, before anything
  is moved or copied.
- **Copy or Move** — non-destructive by default.
- **Optional clean rename** — toggle "Rename to" and both the MKV and the new
  ASS are renamed to `<Title> [EP##]` (e.g. `Guilty Crown [EP01].mkv` +
  `Guilty Crown [EP01].ass`). Title can be typed or auto-detected from the
  first MKV — works for Latin and CJK titles alike.
- **Undo** — every successful copy/move (and any associated MKV renames) is
  recorded; one click (or `--undo`) reverses everything (deletes the copies
  *and* renames the videos back, or moves the originals back to where they
  came from with their original names).
- **GitHub star shortcut** — the GUI includes a **★ Star on GitHub** button
  that opens the project repository directly.

### Install

**Option A — download a prebuilt binary (no Python required)**

Grab the file for your platform from the [Releases page](../../releases):

| Platform | File | How to run |
|---|---|---|
| Windows x86_64 | `AlignSubs-windows-x86_64.exe` | Double-click. |
| macOS Apple Silicon (M-series) | `AlignSubs-macos-arm64.zip` | Unzip → right-click `AlignSubs.app` → **Open** the first time¹. |
| macOS Intel | `AlignSubs-macos-x86_64.zip` | Same as above. |
| Linux x86_64 | `AlignSubs-linux-x86_64` | `chmod +x AlignSubs-linux-x86_64 && ./AlignSubs-linux-x86_64` |

¹ The macOS builds are unsigned (no Apple Developer ID), so Gatekeeper warns
"unidentified developer". Right-click → Open once trusts it for future runs.

**Option B — run from source (any OS with Python ≥ 3.10)**

```bash
git clone https://github.com/xiaolefrank/title-alignment.git
cd title-alignment
python3 align_subs_gui.py     # GUI on macOS/Linux
python3 align_subs.py --help  # CLI on macOS/Linux
py align_subs_gui.py          # GUI on Windows
```

There is nothing to install — both scripts use only the Python standard library.
On Linux, make sure the `tkinter` system package is installed (e.g.
`sudo apt install python3-tk` on Debian/Ubuntu).

### Usage — GUI

1. Click **Browse…** to pick the folder with your `.mkv` files.
2. Click **Browse…** to pick the folder with the `.ass` subtitle files.
3. *(Optional)* Tick **Rename to** to clean up filenames. Type a title or
   click **Auto-detect** to guess it from the first MKV. Result will be
   `<Title> [EP01].mkv` + `<Title> [EP01].ass`.
4. Choose **Copy** (safe) or **Move** (deletes the originals).
5. Click **Scan & Preview**. The Matches table shows each pair; the *Final
   video name* column shows which MKVs will be renamed (blank means no
   change). Destinations that would overwrite an existing file are
   highlighted. The Issues panel lists MKVs with no matching subtitle and
   ASS files whose episode number couldn't be parsed.
6. Click **Apply** to perform the copy/move (and renames, if enabled).
7. Made a mistake? Click **Undo Last…** to reverse the most recent operation
   (deletes the copies and renames the videos back, or moves originals back
   to their source folder with their original names). Or open **History…**
   to revert any past operation.
8. Click **★ Star on GitHub** to open the project repository and star it.

Your last-used folders, mode, and rename settings are remembered in
`~/.align_subs_gui.json`. Operation history is stored in
`~/.align_subs_history.json` (last 20 operations).

### Usage — CLI

```bash
python3 align_subs.py <primary_dir> <secondary_dir> [--move] [--yes]
python3 align_subs.py <primary_dir> <secondary_dir> --rename ["Title"]
python3 align_subs.py --history              # list past operations
python3 align_subs.py --undo [INDEX] [--yes] # undo (default: most recent)
```

- `--move`  Move secondary files instead of copying them.
- `-y`, `--yes`  Skip the confirmation prompt.
- `--primary-ext EXT`  Extension to scan in the primary folder (default `.mkv`).
- `--secondary-ext EXT`  Extension to scan in the secondary folder (default `.ass`).
- `--rename ["Title"]`  Also rename both the primary file and the new
  secondary file to `<Title> [EP##]`. Without a value, the title is
  auto-detected from the first primary file. Works for Latin and CJK titles.
- `--history`  Print all recorded operations (newest first) and exit.
- `--undo [INDEX]`  Reverse a recorded operation. Without an index, undoes the
  most recent one. For Copy, deletes the destination files (and reverses any
  primary-file renames); for Move, moves the secondary files back to their
  original location with the original filename (and reverses any primary
  renames).

Examples:

```bash
# Original use case: anime video + subs
python3 align_subs.py "D:\anime\Show S01\video" "D:\anime\Show S01\subs"

# With clean rename
python3 align_subs.py "D:\anime\Guilty Crown\video" "D:\anime\Guilty Crown\subs" --rename "Guilty Crown"

# MP4 + SRT
python3 align_subs.py "D:\show\mp4" "D:\show\subs" --primary-ext .mp4 --secondary-ext .srt

# Music: FLAC tracks + LRC lyrics
python3 align_subs.py "D:\music\Album" "D:\music\Album\lyrics" --primary-ext .flac --secondary-ext .lrc

python3 align_subs.py --undo          # oops, revert that
```

The CLI prints a preview (matches, skipped MKVs, unmatched ASS), asks for
confirmation, then acts.

> Undo limitations: if a destination overwrote a pre-existing file, the
> overwritten content is not backed up and cannot be restored. The Apply
> confirmation warns when this would happen.

### How matching works

For both the MKV and the ASS filename, the tool strips out common
resolution/codec markers (`1080p`, `x264`, `10bit`, `BDRip`, 8-hex CRC32, …)
and then tries these patterns in priority order:

1. `S01E12` / `s1e12`
2. `第12话` / `第12集` / `第12話`
3. `E12` / `EP12` / `Ep.12`
4. ` - 12 ` / ` - 12 [` / ` - 12v2 [` / ` - 12.ass`
5. `[12]` / `[12v2]`

Whichever pattern matches first wins; videos and subtitles with the same
episode number are paired. A pair is **skipped** (with a clear reason) when
either side can't be parsed or when multiple ASS files share one episode
number.

### Building binaries locally

PyInstaller can't cross-compile — each platform's binary must be built on
that platform. The commands below produce the same artifacts the CI builds:

```bash
pip install pyinstaller

# Windows
pyinstaller --onefile --windowed --name AlignSubs align_subs_gui.py
# → dist\AlignSubs.exe

# macOS (run on the target architecture)
pyinstaller --windowed --name AlignSubs align_subs_gui.py
# → dist/AlignSubs.app  (zip it with `ditto -c -k --keepParent dist/AlignSubs.app AlignSubs.zip`)

# Linux
pyinstaller --onefile --name AlignSubs align_subs_gui.py
# → dist/AlignSubs
```

Easiest path: push a `v*` tag and the GitHub Actions matrix workflow at
[`.github/workflows/release.yml`](.github/workflows/release.yml) builds
binaries for all four targets (Windows, macOS arm64, macOS Intel, Linux)
in parallel and attaches them to the GitHub Release.

### Contributing

PRs welcome. The matching regexes live in `align_subs.py`; if your favorite
release group's naming style isn't handled, send a fixture filename and a
proposed pattern.

### License

MIT — see [LICENSE](LICENSE).

---

## 中文

### 功能特性

- **零依赖**——纯 Python 标准库实现，无需 `pip install` 任何东西。
- **图形界面 + 命令行**——按需选用。
- **智能匹配集数**——能识别常见的番剧文件命名格式：
  `S01E12`、`第12话`、`E12`、` - 12 `、`[12]` 等等，支持 `v2`/`v3` 修正版本，
  并自动忽略 `1080p`、`x264`、`10bit`、CRC32 这类干扰字段。
- **任意 A/B 文件类型都能用**——默认是 `.mkv` + `.ass`（最初的视频+字幕场
  景），但扩展名可以配置，所以同一个工具也适用于 `.mp4` + `.srt`、
  `.flac` + `.lrc`、`.mp3` + `.lrc` 等任何"两类文件按集数/曲号配对"的场景。
- **执行前预览**——清晰展示每个视频会配上哪个字幕、哪些目标文件会被覆盖，
  确认后再动手。
- **复制或移动**——默认复制，安全可逆。
- **可选的整洁重命名**——勾选 "Rename to" 后，MKV 和拷过去的 ASS 会一起被
  重命名为 `<标题> [EP##]`（例如 `Guilty Crown [EP01].mkv` +
  `Guilty Crown [EP01].ass`）。标题可手动输入，也可让程序根据第一个 MKV
  自动识别——中英文标题都支持。
- **撤销/反悔**——每次成功的复制/移动（以及对应的 MKV 重命名）都会被记
  录；一键（或命令行 `--undo`）即可回退（删除拷贝出来的字幕*并*把视频名
  改回去，或者把被移走的原文件按原文件名搬回原文件夹）。
- **GitHub 一键 Star 入口**——图形界面提供 **★ Star on GitHub** 按钮，
  可以直接打开项目仓库。

### 安装

**方式 A——下载预编译的可执行文件（无需 Python）**

到 [Releases 页面](../../releases)下载对应你系统的文件：

| 平台 | 下载文件 | 运行方法 |
|---|---|---|
| Windows x86_64 | `AlignSubs-windows-x86_64.exe` | 双击运行 |
| macOS Apple Silicon (M 系列) | `AlignSubs-macos-arm64.zip` | 解压后右键 `AlignSubs.app` → **打开**（首次需要绕过 Gatekeeper¹） |
| macOS Intel | `AlignSubs-macos-x86_64.zip` | 同上 |
| Linux x86_64 | `AlignSubs-linux-x86_64` | `chmod +x AlignSubs-linux-x86_64 && ./AlignSubs-linux-x86_64` |

¹ macOS 包未签名（没有 Apple 开发者证书），Gatekeeper 会提示"无法验证开发
者"。首次右键 → 打开后即被系统信任，之后双击运行即可。

**方式 B——从源码运行（任意装了 Python ≥ 3.10 的系统）**

```bash
git clone https://github.com/xiaolefrank/title-alignment.git
cd title-alignment
python3 align_subs_gui.py     # macOS/Linux 图形界面
python3 align_subs.py --help  # macOS/Linux 命令行
py align_subs_gui.py          # Windows 图形界面
```

无需安装任何依赖——两个脚本都只用 Python 标准库。Linux 用户请确认系统已安装
`tkinter`（如 Debian/Ubuntu 上 `sudo apt install python3-tk`）。

### 使用方法——图形界面

1. 点击 **Browse…** 选择存放 `.mkv` 视频的文件夹。
2. 点击 **Browse…** 选择存放 `.ass` 字幕的文件夹。
3. *（可选）* 勾选 **Rename to** 启用清理重命名，自行输入标题，或点
   **Auto-detect** 让程序从第一个 MKV 中猜一个。最终文件名形如
   `<标题> [EP01].mkv` + `<标题> [EP01].ass`。
4. 选择 **Copy**（安全，保留原文件）或 **Move**（删除原文件）。
5. 点击 **Scan & Preview**。Matches 表逐行展示配对结果；*Final video name*
   一列显示哪些 MKV 将被改名（空白表示不改）。会覆盖已有文件的目标被高
   亮。Issues 面板列出没有匹配字幕的视频，以及无法识别集数的字幕文件。
6. 点击 **Apply** 执行复制/移动（启用了重命名则一并执行）。
7. 想反悔？点 **Undo Last…** 撤销最近一次操作（删除复制出来的字幕并把视
   频名改回去；移动模式下则把字幕按原文件名搬回原文件夹）。点 **History…**
   可以查看并撤销任何一次历史操作。
8. 点击 **★ Star on GitHub** 打开项目仓库并 Star。

上次使用的文件夹、模式和重命名设置会保存到 `~/.align_subs_gui.json`；
操作历史保存到 `~/.align_subs_history.json`（最多保留最近 20 次）。

### 使用方法——命令行

```bash
python3 align_subs.py <primary_dir> <secondary_dir> [--move] [--yes]
python3 align_subs.py <primary_dir> <secondary_dir> --rename ["标题"]
python3 align_subs.py --history                # 列出历史操作
python3 align_subs.py --undo [INDEX] [--yes]   # 撤销（默认最近一次）
```

- `--move`  移动而不是复制。
- `-y`, `--yes`  跳过确认提示。
- `--primary-ext EXT`  primary 文件夹扫描的扩展名（默认 `.mkv`）。
- `--secondary-ext EXT`  secondary 文件夹扫描的扩展名（默认 `.ass`）。
- `--rename ["标题"]`  把 primary 文件和拷过去的 secondary 一起重命名为
  `<标题> [EP##]`。不带参数时从第一个 primary 文件自动识别标题。中英文都支持。
- `--history`  按时间倒序列出已记录的所有操作。
- `--undo [INDEX]`  撤销一次已记录的操作。不指定 INDEX 时撤销最近一次。
  复制模式下会删除目标文件（并把 primary 文件名改回去）；移动模式下则把
  secondary 以原始文件名搬回原文件夹（并把 primary 文件名改回去）。

示例：

```bash
# 默认场景：番剧视频 + 字幕
python3 align_subs.py "D:\anime\Show S01\video" "D:\anime\Show S01\subs"

# 加上整洁重命名
python3 align_subs.py "D:\anime\罪恶王冠\video" "D:\anime\罪恶王冠\subs" --rename "罪恶王冠"

# MP4 + SRT
python3 align_subs.py "D:\show\mp4" "D:\show\subs" --primary-ext .mp4 --secondary-ext .srt

# 音乐：FLAC 音轨 + LRC 歌词
python3 align_subs.py "D:\music\专辑" "D:\music\专辑\歌词" --primary-ext .flac --secondary-ext .lrc

python3 align_subs.py --undo          # 撤销刚刚那次
```

命令行模式会先输出预览（匹配项、被跳过的视频、无法解析的字幕、待执行的
MKV 改名），让你确认后再执行。

> 撤销的限制：如果某次操作覆盖了目标文件夹中已有的同名文件，那些被覆盖的
> 原内容无法找回——执行 Apply 时的确认框会就此进行警告。

### 匹配规则

对每个文件名先去掉常见的分辨率/编码标记（`1080p`、`x264`、`10bit`、
`BDRip`、8 位 CRC32 等），然后按优先级依次尝试以下模式：

1. `S01E12` / `s1e12`
2. `第12话` / `第12集` / `第12話`
3. `E12` / `EP12` / `Ep.12`
4. ` - 12 ` / ` - 12 [` / ` - 12v2 [` / ` - 12.ass`
5. `[12]` / `[12v2]`

哪个先匹配上就用哪个，集数相同的视频和字幕配对。任一方无法解析、或某一集数
对应多个字幕文件时，会被**跳过**并给出清晰的原因。

### 本地编译可执行文件

PyInstaller 不支持跨平台编译——每个平台的可执行文件必须在对应平台上构建：

```bash
pip install pyinstaller

# Windows
pyinstaller --onefile --windowed --name AlignSubs align_subs_gui.py
# 生成：dist\AlignSubs.exe

# macOS（在目标架构上跑）
pyinstaller --windowed --name AlignSubs align_subs_gui.py
# 生成：dist/AlignSubs.app
# 用 `ditto -c -k --keepParent dist/AlignSubs.app AlignSubs.zip` 打成 zip

# Linux
pyinstaller --onefile --name AlignSubs align_subs_gui.py
# 生成：dist/AlignSubs
```

最省事的方法：推送一个 `v*` tag，
[`.github/workflows/release.yml`](.github/workflows/release.yml) 中的 matrix
workflow 会并行在四个目标（Windows、macOS arm64、macOS Intel、Linux）上
分别构建并上传到 GitHub Release。

### 参与贡献

欢迎 PR。匹配相关的正则集中在 `align_subs.py` 中；如果你常用的字幕组命名
风格无法被识别，请提供示例文件名和建议的匹配模式。

### 许可证

MIT 协议——详见 [LICENSE](LICENSE)。

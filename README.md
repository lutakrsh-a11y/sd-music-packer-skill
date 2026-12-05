<div align="center">

# 📱 SD Music Packer Skill

**Pack any Android SD card to 99.5% capacity with feature-phone-compliant MP3s — no USB Debugging, no ADB, no duplicates, no AI/rap spam.**

[![Verify Skill & Scripts](https://github.com/lutakrsh-a11y/sd-music-packer-skill/actions/workflows/lint.yml/badge.svg)](https://github.com/lutakrsh-a11y/sd-music-packer-skill/actions/workflows/lint.yml)
[![Agent Skill](https://img.shields.io/badge/Agent_Skill-SKILL.md-6366f1?style=flat-square)](./SKILL.md)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-128kbps_CBR-007808?style=flat-square&logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Windows MTP/WPD](https://img.shields.io/badge/Windows-MTP_%2F_WPD-0078D6?style=flat-square&logo=windows&logoColor=white)](./references/mtp-and-wpd-windows.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](./LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/lutakrsh-a11y/sd-music-packer-skill?style=flat-square)](https://github.com/lutakrsh-a11y/sd-music-packer-skill/stargazers)

[Quick Start](#1-minute-quick-start) • [Architecture](#pipeline-architecture) • [Presets & Config](#custom-playlists---config) • [Agent Skill Setup](#using-as-an-ai-agent-skill) • [Contributing](./CONTRIBUTING.md)

<br/>

<img src="./assets/demo.svg" alt="SD Music Packer Demo" width="880"/>

</div>

---

## Why This Exists

Loading hundreds of songs onto a phone's SD card for a keypad/feature phone usually breaks in four ways:
1. **No USB Debugging / ADB** — Windows only exposes the phone via MTP (`This PC\Phone\SD card`), where standard file APIs (`shutil.copy`, `os.remove`) don't work.
2. **Keypad Phone Playback Crashes** — Embedded album art, VBR MP3s, ID3v2.4 UTF-8 tags, emojis, or >60-char filenames crash older feature-phone players.
3. **Garbage Search Results** — Naive `yt-dlp` keyword searches download AI-generated tracks, 1-hour jukeboxes, reaction vlogs, rap tracks, or 10 copies of the same song from different reupload channels.
4. **Windows MTP Hangs** — `Shell.Application` caches free space, hides `.mp3` extensions, hangs after ~120 `CopyHere` calls, and pops up blocking UI dialogs when deleting files.

**SD Music Packer** solves all four locally in one reusable [Agent Skill](./SKILL.md) and Python/PowerShell toolkit.

---

## Pipeline Architecture

```mermaid
flowchart LR
    A[Curated Lists + Discovery Queries] --> B[Pre-Filter Flat Results<br/>duration, blocklist, dedup]
    B --> C[Full Metadata Gate<br/>1M+ views, likes, ratio]
    C --> D[Parallel Download + FFmpeg<br/>128k CBR, 44.1kHz, no art, ID3v2.3]
    D --> E{Target Mode}
    E -->|Phone Connected| F[Persistent MTP Bridge<br/>45s timeout + COM recycle]
    E -->|Phone Unplugged| G[Local SSD Staging<br/>target MB budget]
    G -->|Reconnect| F
    F --> H[Verify + os.remove<br/>Stop at 10-20 MB Free]
```

---

## Key Capabilities

| Feature | How It Works |
|---|---|
| **Zero-ADB Phone Transfers** | Uses a persistent PowerShell `Shell.Application` COM worker (recycled every 25 calls, 45s timeout, 3 retries) + uncached post-transfer `System.FreeSpace` polling. |
| **Silent MTP File Deletion** | [`wpd_delete.ps1`](./scripts/wpd_delete.ps1) calls `PortableDeviceApi.dll` (`GetObjectIDsFromPersistentUniqueIDs` + `IPortableDeviceContent.Delete`) with zero Explorer dialogs. |
| **Feature-Phone Strict MP3** | `libmp3lame`, `128 kbps` CBR, `44100 Hz`, Stereo, `-vn -map 0:a:0` (zero cover art), `-id3v2_version 3` ASCII tags, `<= 60` char `Artist - Title.mp3` filenames. |
| **Anti-AI / Anti-Spam Gates** | Enforces `1M+` YouTube views, `120–330s` duration, `REJECT_TITLE_WORDS` (AI, Suno, Udio, vlogs, covers, remixes, rap, TV clips), music-label exemption, and dry-category cooldowns. |
| **Cross-Channel Dedup** | Combines `downloaded_ids.txt`, live SD card snapshots, and core-token subset matching (`STOP_WORDS` stripped) so reuploads never repeat. |
| **3 Execution Modes** | **Direct MTP**, **Offline `--stage-local` + `--flush-staged`**, and **Zero-Delay 2-Phase Blast** ([`fast_insta_stage.py`](./scripts/fast_insta_stage.py)). |

---

## 1-Minute Quick Start

### Prerequisites
- **Python 3.10+**
- **`ffmpeg` & `ffprobe`** in `PATH`
- **Windows PowerShell 5.1+** (for MTP/WPD phone transfers)
- Phone connected via USB in **File Transfer (MTP)** mode

### Install & Run
```bash
git clone https://github.com/lutakrsh-a11y/sd-music-packer-skill.git
cd sd-music-packer-skill
pip install -r requirements.txt
```

```bash
# 1. Global English / Pop / Indie / Workout preset
python -u scripts/sd_music_packer.py --config presets/global_pop.json --phone "<PhoneName>"

# 2. Indian Gen-Z Viral + Regional preset
python -u scripts/sd_music_packer.py --config presets/india_genz.json --phone "<PhoneName>"

# 3. Offline staging while phone is unplugged (e.g., 380 MB budget)
python -u scripts/sd_music_packer.py --config presets/global_pop.json --stage-local --budget-mb 380

# 4. Cut-paste staged tracks to SD card when phone reconnects
python -u scripts/sd_music_packer.py --phone "<PhoneName>" --flush-staged

# 5. Zero-delay 2-phase research-then-blast stager
python -u scripts/fast_insta_stage.py --budget-mb 380
```

### Custom Playlists (`--config`)
Pass any JSON file to pack custom folders, ratios, view-count gates, and free-space buffers:
```json
{
  "min_view_count": 1000000,
  "target_max_free_mb": 20,
  "categories": {
    "Pop_Hits": { "ratio": 0.50, "curated_songs": ["..."], "queries": ["..."] },
    "Chill_Indie": { "ratio": 0.50, "curated_songs": ["..."], "queries": ["..."] }
  }
}
```
Included presets: [`presets/global_pop.json`](./presets/global_pop.json) and [`presets/india_genz.json`](./presets/india_genz.json).

### Example Output
```text
[07:33:44] FLUSHING 103 STAGED FILES: SD Free=395.78 MB / 3806.00 MB
[07:34:17] [FLUSH] #1/103 | Instagram_Viral | 90's Dard - Bollywood - Be Intehaan.mp3 | PUSHED_OK | Free: 391.41 MB
...
[07:42:54] [FLUSH] #100/103 | Instagram_Viral | Zee - Ghar More Pardesiya - Kalank.mp3 | PUSHED_OK | Free: 22.38 MB
[07:43:01] FLUSH COMPLETE: SD Free=19.34 MB (target 10-20 MB reached!).
```

> **Note on YouTube Authentication:** If YouTube prompts `Sign in to confirm you're not a bot`, pass your own browser profile via `--firefox-profile <profile_folder>` or `--cookies <path/to/cookies.txt>`. Cookies are isolated per worker thread and excluded by `.gitignore`.

---

## Using as an AI Agent Skill

This repository follows the [Anthropic Skill Creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) and Antigravity `SKILL.md` standard:

```text
sd-music-packer-skill/
├── SKILL.md                          # Agent instructions & decision tree
├── scripts/
│   ├── sd_music_packer.py            # Main MTP + local staging + flush pipeline
│   ├── fast_insta_stage.py           # Zero-delay 2-phase parallel stager
│   └── wpd_delete.ps1                # Silent WPD COM file deleter
├── references/
│   ├── encoding-and-filters.md       # FFmpeg specs, anti-AI/rap rules, dedup algorithm
│   └── mtp-and-wpd-windows.md        # Windows MTP/WPD pitfalls & COM safeguards
└── .github/
    ├── workflows/lint.yml            # CI syntax & SKILL.md frontmatter checks
    └── ISSUE_TEMPLATE/               # Bug & feature templates
```

Copy this folder into `~/.gemini/config/skills/sd-music-packer/` (or `.agents/skills/sd-music-packer/` in any workspace) so your AI agent automatically discovers and executes the workflow.

---

## Verified Benchmark Run
Tested packing a 4 GB SD card (`3,806.00 MB`) on an Android phone over USB MTP without USB Debugging:
- **Tracks Loaded:** `1,066` unique tracks (`Instagram_Viral`: 487, `Haryanvi`: 191, `Punjabi`: 152, `Rajasthani`: 141, `Bollywood_Retro`: 95)
- **Final Free Space:** `19.34 MB` remaining (`99.49%` packed, `0` leftover host MP3s)

---

## License
[MIT](./LICENSE) © 2026 [lutakrsh-a11y](https://github.com/lutakrsh-a11y)

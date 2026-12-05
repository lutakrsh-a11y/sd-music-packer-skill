---
name: sd-music-packer
description: >-
  End-to-end automation workflow to curate, download, convert, deduplicate, and pack
  YouTube music onto an Android phone's SD card (over ADB or Windows MTP/WPD without
  USB debugging) down to an exact remaining free-space buffer (e.g., 10–20 MB).
  Use this skill whenever the user wants to fill or pack an SD card or USB mobile
  storage with music, batch-convert tracks to strict feature-phone/keypad MP3 specs
  (128 kbps CBR, 44100 Hz, stereo, no cover art, ID3v2.3 ASCII, <= 60 char filenames),
  curate viral/regional playlists with anti-AI/anti-rap/view-count filters, or stage
  and transfer audio over Windows MTP/WPD when ADB/USB debugging is unavailable.
compatibility: >-
  Requires Python 3.10+, yt-dlp, ffmpeg/ffprobe. Optional: aria2c (faster downloads),
  Windows PowerShell 5.1+ (for MTP/WPD phone access without USB debugging), or ADB.
---

# SD Music Packer

Automated pipeline for curating, encoding, deduplicating, and packing a phone's SD card to an exact remaining free-space target without crashing low-RAM hosts or choking USB MTP drivers.

## When to Use ADB vs. Windows MTP

1. **Try ADB first** (`adb devices -l`, `adb shell df -h`, `adb shell ls -la /storage/`) if USB Debugging is enabled and `adb` is installed.
2. **Fall back to Windows MTP (`Shell.Application` + WPD COM)** whenever USB Debugging is off or `adb` is unavailable, as long as the phone is connected in **File Transfer (MTP)** mode under `This PC`.
   - MTP works out of the box on Windows with zero phone setup, so do not block waiting for USB Debugging when the SD card is already visible in File Explorer.
   - See [references/mtp-and-wpd-windows.md](./references/mtp-and-wpd-windows.md) for the exact COM patterns and failure safeguards.

## Workflow Overview

### Phase 1: Inspect Storage & Prepare Category Folders
1. Verify the target storage volume and free capacity:
   - Over Windows MTP, filter `Shell.Application` `NameSpace(17)` (`This PC`) for the phone name and the `SD card` item whose `System.Capacity > 0` (some Android MTP implementations expose a second phantom `SD card` entry with null capacity).
   - Confirm whether the SD card is already clean or needs old/unwanted tracks removed.
2. Create category subfolders under `SD card\Music\` (for example: `Instagram_Viral`, `Haryanvi`, `Punjabi`, `Rajasthani`, `Bollywood_Retro`).
3. If unwanted tracks already exist on the SD card, delete them silently via Windows Portable Devices COM ([scripts/wpd_delete.ps1](./scripts/wpd_delete.ps1)) using `GetObjectIDsFromPersistentUniqueIDs` + `IPortableDeviceContent.Delete` rather than `Shell.Application` verbs or Recycle Bin `MoveHere` (which hangs or pops up confirmation dialogs on MTP).

### Phase 2: Curation, Anti-Spam Filtering & Authentication
Random keyword searches quickly fill an SD card with a single artist, low-view AI uploads, reaction vlogs, or rap tracks. Prevent this by layering curation and filters:

1. **Hand-curated seed lists first, then sorted discovery queries:** Resolve known viral hits first so the top tracks are guaranteed, then expand into diverse artist/mood/era queries.
2. **Enforce popularity & quality gates** (documented in [references/encoding-and-filters.md](./references/encoding-and-filters.md)):
   - Minimum view count (e.g., `>= 1,000,000` views) to block AI-generated songs, amateur uploads, and vlogger clips.
   - Duration bounds (`120–330` seconds) to exclude Shorts, reels, and hour-long mixes.
   - Title/channel blocklist (`REJECT_TITLE_WORDS`) for rap/hip-hop, AI generators (`suno`, `udio`, `ai cover`), covers, remixes, karaoke, TV talent show clips, and `@` handles.
   - Pre-filter flat `ytsearch` entries by title and duration *before* calling full video extraction—this skips ~75% of useless `/player` requests and dramatically reduces rate-limit risk.
3. **Exempt music labels from per-artist caps:** `yt-dlp` often reports the uploader label (`T-Series`, `Zee`, `Sony`, `Tips`, `Speed`, `Veena`, `Sonotek`) as the artist. Exempt label names while capping individual artists so official hits are not starved.
4. **Add dry-category cooldowns:** When a niche category (e.g., regional folk) exhausts new `1M+`-view results, temporarily cool it down in `pick_next_category()` so the producer rotates to categories with abundant tracks instead of spinning forever.
5. **YouTube anti-bot handling:** If YouTube returns `Sign in to confirm you're not a bot`, never attempt to bypass it—stop and ask the user which authenticated browser profile or `cookies.txt` they authorize. When using browser cookies across parallel threads, extract only `.youtube.com` / `.google.com` cookies once at startup and copy a dedicated `cookies_<tid>.txt` per thread so `yt-dlp` cookie-jar write-backs do not race or corrupt the file.

### Phase 3: Strict Feature-Phone Audio Encoding
Every track must pass FFmpeg conversion with `-threads 2` (to protect 4GB RAM hosts) and strict keypad-phone compatibility:
- Codec & container: `.mp3` via `libmp3lame`
- Bitrate & sample rate: **128 kbps CBR** (`-b:a 128k`), **44100 Hz** (`-ar 44100`), **Stereo** (`-ac 2`)
- Strip all video/cover art streams (`-vn -map 0:a:0`) and non-ASCII metadata (`-map_metadata -1 -id3v2_version 3`)
- Sanitize filenames to ASCII `Artist - Title.mp3` (`<= 60` characters total)
- Verify the first encoded file with `ffprobe` before launching a full batch.

### Phase 4: Deduplication
Channel reuploads cause the same song to appear under different video IDs and titles. Prevent repeats across restarts and reuploads:
1. Maintain `downloaded_ids.txt` for video IDs.
2. Snapshot existing filenames on the SD card at startup (`ensure_music_folders_and_snapshot`) and maintain `sd_snapshot.txt` if switching offline.
3. Strip filler, label, artist, and movie words (`STOP_WORDS`), then check **subset and token-set overlap** (`extract_song_tokens` / `is_duplicate_title`) so both `"Haseen - Talwiinder"` and `"Talwiinder - Haseen (feat. Simar)"` collide cleanly.

### Phase 5: Execution Modes (Direct MTP, Local Staging, Zero-Delay Blast)
Use [scripts/sd_music_packer.py](./scripts/sd_music_packer.py) and [scripts/fast_insta_stage.py](./scripts/fast_insta_stage.py):

- **Direct MTP Packing (`sd_music_packer.py`):**
  Pass `--config presets/global_pop.json` or any custom JSON category/ratio config (or `--config presets/india_genz.json`). Runs 6 parallel download/FFmpeg workers (`MAX_WORKERS = 6`), serializes MTP writes under `mtp_lock` with a persistent PowerShell COM bridge (recycled every 25 calls, 45s timeout, 3 retries), deletes each temp file immediately (`os.remove()`), runs `gc.collect()` periodically, and halts when free space reaches `--stop-free-mb` (default `20` MB, `TARGET_MAX_FREE_KB = 20480`).
- **Offline Local Staging (`--stage-local --budget-mb <MB>`):**
  When the user unplugs the phone, download and encode up to `last_sd_free_mb - 15` into `staging\Music\<Category>\` without touching MTP.
- **Zero-Delay Two-Phase Staging (`fast_insta_stage.py`):**
  When maximum throughput is requested without inter-song sleeps, separate **Phase 1** (parallel metadata research across 12 threads, zero sleep) from **Phase 2** (full-blast 10-worker parallel download + encode of all verified tracks into `staging\`).
- **Cut-Paste Flush (`--flush-staged`):**
  When the phone reconnects, transfer staged files to the SD card via MTP, delete each local file immediately after verification, stop at `<= 20 MB` free, and purge any leftover staging/temp directories so zero audio remains on the host PC.

## Verification Checklist
Before reporting completion:
1. Confirm zero leftover `.mp3` or temp files remain in `staging/` or `tmp*/` on the host.
2. Run a fresh MTP snapshot (`MTPStorage().get_free_kb()` and `ensure_music_folders_and_snapshot()`) to report exact song counts per folder and exact remaining MB/KB on the SD card.
3. Verify at least one output track with `ffprobe` (`nb_streams == 1`, `codec_name == "mp3"`, `bit_rate == "128000"`, `sample_rate == "44100"`, `channels == 2`).

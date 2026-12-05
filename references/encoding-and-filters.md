# Audio Encoding, Filtering & Deduplication Reference

## 1. Strict Feature-Phone FFmpeg Profile

Keypad and feature phones commonly fail to play or crash on MP3s with VBR bitrates, embedded JPEG/PNG album art, ID3v2.4 UTF-8 tags, non-ASCII filenames, or long paths. Every output track is transcoded using:

```bash
ffmpeg -y -threads 2 -i input_raw \
  -vn -map 0:a:0 -map_metadata -1 \
  -c:a libmp3lame -b:a 128k -ar 44100 -ac 2 \
  -id3v2_version 3 \
  -metadata title="<ASCII_TITLE>" \
  -metadata artist="<ASCII_ARTIST>" \
  output.mp3
```

### Verification with `ffprobe`
Expected stream/format properties:
- `nb_streams`: `1` (audio only; zero `attached_pic` or video streams)
- `codec_name`: `mp3`
- `bit_rate`: `128000` (128 kbps CBR)
- `sample_rate`: `44100`
- `channels`: `2` (`stereo`)
- Filename: ASCII-only `Artist - Title.mp3`, `<= 60` characters total (`stem <= 56` chars), stripped of `[Official Music Video]`, `4K`, `HD`, `Lyrical`, emojis, and FAT32-invalid characters (`<>:"/\|?*#`).

---

## 2. Curation & Anti-Spam Rules

1. **Duration Filter (`120 <= duration <= 330`):** Blocks Shorts, Instagram reel loops, podcasts, and 1-hour jukeboxes/DJ mixes.
2. **Minimum View Gate (`view_count >= 1_000_000` & `like_count > 500`):** Eliminates AI-generated uploads, bedroom covers, and random vloggers.
3. **Engagement Filter (Discovery Phase):** Requires `like_count / (view_count + 1) >= 0.015` (with allowance for `>= 10M` view official mega-hits whose massive passive view counts lower ratios to ~0.7%–1.3%).
4. **Reject Keyword List (`REJECT_TITLE_WORDS`):**
   - Formats: `reel`, `#shorts`, `shorts`, `podcast`, `jukebox`, `nonstop`, `mashup`, `full album`, `1 hour`, `lofi`, `slowed`, `reverb`, `karaoke`, `instrumental`, `remix`, `ringtone`, `teaser`, `trailer`
   - AI / UGC / TV: `ai generated`, `ai song`, `ai cover`, `suno`, `udio`, `vlog`, `vlogger`, `youtuber`, `cover`, `interview`, `reaction`, `judges`, `indian idol`, `audition`, `saregama`, `superstar singer`, `episode`, plus any `@` handle in the title
   - Rap / Hip-Hop (when user requests pure melodic/dance): `rap`, `hip hop`, `cypher`, `diss`, `freestyle`, `gangster`, `drill`, plus specific rap-heavy artists
5. **Pre-filtering Before Full Extraction:** Filter flat `ytsearch` results by `duration`, `REJECT_TITLE_WORDS`, `seen_ids`, and `is_duplicate_title()` *before* invoking `fetch_full_info()` to cut YouTube `/player` calls by ~75%.
6. **Music Label Exemption:** `yt-dlp` frequently puts the label (`T-Series`, `Zee`, `Sony`, `Veena`, `Sonotek`, `Speed`, `Tips`, `YRF`) in `uploader`/`channel`. Exempt labels from `MAX_PER_ARTIST` while still capping individual artists.

---

## 3. Cross-Channel Deduplication

A viral song appears on YouTube under official labels, lyric channels, and acoustic/film versions. Video-ID tracking (`downloaded_ids.txt`) alone is insufficient.

Token-set deduplication:
1. Normalize `stem` (and `title_short`) to lowercase alphanumeric words of length `>= 2` (keeps numbers like `52` in *52 Gaj Ka Daman*).
2. Remove `STOP_WORDS` (generic words like `official`, `video`, `lyrics`, channel/label names, artist names, and movie/album names like `jawaani`, `deewani`, `kabir`, `animal`, `stree`).
3. Reject a candidate if:
   - Exact normalized stem matches `existing_stems`, OR
   - Single-token title is a subset of an existing track's tokens (`tokens <= rtoks` or `rtoks <= tokens`, catching e.g. `Ilahi` vs `Ilahi Pritam`), OR
   - Two or more core tokens match with `len(inter) / min(len(tokens), len(rtoks)) >= 0.65`.

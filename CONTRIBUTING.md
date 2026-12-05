# Contributing to SD Music Packer Skill

Contributions, bug reports, and new regional/curated query packs are welcome!

## Development Setup

```bash
git clone https://github.com/lutakrsh-a11y/sd-music-packer-skill.git
cd sd-music-packer-skill
pip install -r requirements.txt
python -m py_compile scripts/sd_music_packer.py scripts/fast_insta_stage.py
```

## Guidelines

1. Keep `SKILL.md` concise and update `references/` for deep technical details.
2. Never commit `cookies.txt`, browser profile IDs, personal emails, logs, or audio binaries.
3. Preserve strict feature-phone FFmpeg compliance (`libmp3lame`, `128k` CBR, `44100 Hz`, Stereo, no embedded cover art, ID3v2.3 ASCII).
4. Test any PowerShell MTP/WPD changes against hidden-extension Explorer settings and phantom `SD card` entries.

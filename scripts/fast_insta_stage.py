import argparse
import concurrent.futures
import gc
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import yt_dlp

# ==============================================================================
# FAST ZERO-DELAY INSTAGRAM VIRAL STAGER
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
TMP_DIR = BASE_DIR / "tmp_insta"
STAGING_DIR = BASE_DIR / "staging" / "Music" / "Instagram_Viral"
SD_SNAPSHOT_FILE = BASE_DIR / "sd_snapshot.txt"
DOWNLOADED_IDS_FILE = BASE_DIR / "downloaded_ids.txt"
PACKER_LOG_FILE = BASE_DIR / "packer.log"
COOKIE_FILE = BASE_DIR / "cookies.txt"

TARGET_BUDGET_MB = 380  # Fits inside 395.84 MB free space leaving ~15 MB buffer
TARGET_BUDGET_BYTES = TARGET_BUDGET_MB * 1024 * 1024
META_WORKERS = 12
DL_WORKERS = 10
FFMPEG_THREADS = 2
MIN_VIEW_COUNT = 1_000_000

SONGS_TO_FIND = [
    "Ishq Hai Mismatched Anurag Saikia",
    "Tenu Sang Rakhna Jigra Arijit Singh",
    "Duniya Alag Zaeden",
    "Kaise Ab Kahein Gutar Gu",
    "Dekhha Tenu Mr and Mrs Mahi",
    "Taras Munjya Jasmine Sandlas",
    "Aayi Nai Stree 2 Pawan Singh",
    "Nain Matakka Baby John Diljit Dosanjh",
    "O Sajna Neha Kakkar Falguni Pathak",
    "Tum Se Teri Baaton Mein Aisa Uljha Jiya",
    "Laal Peeli Akhiyaan Teri Baaton Mein",
    "Oonchi Oonchi Deewarein Yaariyan 2",
    "Dil Jhoom Gadar 2 Arijit Singh",
    "Kudmayi Rocky Aur Rani Shahid Mallya",
    "What Jhumka Rocky Aur Rani",
    "Tere Pyaar Mein Tu Jhoothi Main Makkaar",
    "O Bedardeya Tu Jhoothi Main Makkaar",
    "Show Me The Thumka Tu Jhoothi Main Makkaar",
    "Kahani Suno 2.0 Kaifi Khalil",
    "Mahiye Jinna Sohna Darshan Raval",
    "Zihaal e Miskin Vishal Mishra Shreya Ghoshal",
    "Kya Loge Tum B Praak Jaani",
    "Deva Deva Brahmastra Arijit Singh",
    "Fitoor Shamshera Arijit Singh",
    "Laal Ishq Ram Leela Arijit Singh",
    "Aayat Bajirao Mastani Arijit Singh",
    "Khairiyat Chhichhore Arijit Singh",
    "Woh Din Chhichhore Arijit Singh",
    "Mehrama Love Aaj Kal Darshan Raval",
    "Ghar More Pardesiya Kalank Shreya Ghoshal",
    "Kalank Title Track Arijit Singh",
    "First Class Kalank Arijit Singh",
    "Pal Pal Dil Ke Paas Title Track Arijit Singh",
    "Param Sundari Mimi Shreya Ghoshal",
    "Rait Zara Si Atrangi Re Arijit Singh",
    "Chaka Chak Atrangi Re Shreya Ghoshal",
    "Kabhii Tumhhe Shershaah Darshan Raval",
    "Lut Gaye Jubin Nautiyal Emraan Hashmi",
    "Dil Bechara Title Track AR Rahman",
    "Taare Ginn Dil Bechara Mohit Chauhan",
    "Khulke Jeene Ka Dil Bechara Arijit Singh",
    "Main Tumhara Dil Bechara Jonita Gandhi",
    "Malang Title Track Ved Sharma",
    "Chal Ghar Chalen Malang Arijit Singh",
    "Galti Se Mistake Jagga Jasoos Arijit Singh",
    "Roke Na Ruke Naina Badrinath Ki Dulhania",
    "Badrinath Ki Dulhania Title Track",
    "Tamma Tamma Again Badrinath",
    "Baarish Half Girlfriend Ash King",
    "Phir Bhi Tumko Chaahunga Half Girlfriend",
    "Ban Ja Rani Tumhari Sulu Guru Randhawa",
    "Dhadak Title Track Ajay Atul",
    "Zingaat Dhadak Ajay Atul",
    "Kamariya Stree Aastha Gill",
    "Milegi Milegi Stree Mika Singh",
    "Dilbar Satyameva Jayate Neha Kakkar",
    "Pachtaoge Arijit Singh Vicky Kaushal",
    "Teri Mitti Kesari B Praak",
    "Dil Diyan Gallan Tiger Zinda Hai Atif Aslam",
    "Jag Ghoomeya Sultan Rahat Fateh Ali Khan",
    "Bulleya Ae Dil Hai Mushkil Amit Mishra",
    "Ae Dil Hai Mushkil Title Track Arijit Singh",
    "Breakup Song Ae Dil Hai Mushkil",
    "Sweetheart Kedarnath Dev Negi",
    "Jaan Nisaar Kedarnath Arijit Singh",
    "Samjhawan Humpty Sharma Arijit Singh Shreya Ghoshal",
    "Muskurane Citylights Arijit Singh",
    "Hamdard Ek Villain Arijit Singh",
    "Banjaara Ek Villain Mohd Irfan",
    "Zaroorat Ek Villain Mustafa Zahid",
    "Manwa Laage Happy New Year Arijit Singh",
    "Pataka Guddi Highway Nooran Sisters",
    "Chittiyan Kalaiyaan Roy Meet Bros",
    "Jeena Jeena Badlapur Atif Aslam",
    "Judaai Badlapur Rekha Bhardwaj",
    "Sunn Raha Hai Aashiqui 2 Ankit Tiwari",
    "Chahun Main Ya Naa Aashiqui 2 Arijit Singh",
    "Bhula Dena Aashiqui 2 Mustafa Zahid",
    "Tum Hi Ho Aashiqui 2 Arijit Singh",
    "Sanam Re Title Track Arijit Singh",
    "Soch Na Sake Airlift Arijit Singh",
    "Dekhte Dekhte Batti Gul Meter Chalu Atif Aslam",
    "Tu Jaane Na Ajab Prem Atif Aslam",
    "Jeene Laga Hoon Ramaiya Vastavaiya Atif Aslam",
    "Be Intehaan Race 2 Atif Aslam",
    "Piya O Re Piya Tere Naal Love Ho Gaya",
    "Titli Chennai Express Chinmayi",
    "Tera Rastaa Chhodoon Na Chennai Express",
    "Kashmir Main Tu Kanyakumari Chennai Express",
    "Iktara Wake Up Sid Kavita Seth",
    "Masakali Delhi 6 Mohit Chauhan",
    "Rehna Tu Delhi 6 AR Rahman",
    "Jashn E Bahaaraa Jodhaa Akbar Javed Ali",
    "Khwaja Mere Khwaja Jodhaa Akbar",
    "Guzaarish Ghajini Javed Ali",
    "Kaise Mujhe Ghajini Benny Dayal",
    "Ajab Si Om Shanti Om KK",
    "Aankhon Mein Teri Om Shanti Om KK",
    "Dildaara Ra One Shafqat Amanat Ali",
    "Chammak Challo Ra One Akon",
    "Sooraj Ki Baahon Mein Zindagi Na Milegi Dobara",
    "Khwabon Ke Parindey Zindagi Na Milegi Dobara",
    "Ambarsariya Fukrey Sona Mohapatra",
    "Raanjhanaa Title Track Jaswinder Singh",
    "Lat Lag Gayee Race 2 Benny Dayal",
    "Balam Pichkari Yeh Jawaani Hai Deewani",
    "Dilliwaali Girlfriend Yeh Jawaani Hai Deewani",
    "Ghagra Yeh Jawaani Hai Deewani",
    "Ishq Wala Love Student Of The Year",
    "Radha Student Of The Year",
    "Saans Jab Tak Hai Jaan Shreya Ghoshal",
    "Challa Jab Tak Hai Jaan Rabbi Shergill",
    "Jiya Re Jab Tak Hai Jaan Neeti Mohan",
    "Teri Meri Bodyguard Rahat Fateh Ali Khan",
    "Ishq Sufiyana The Dirty Picture Kamal Khan",
    "Te Amo Dum Maaro Dum Ash King",
    "Sadka Anjaana Anjaani",
    "Aas Pass Khuda Anjaana Anjaani",
    "Dooriyan Love Aaj Kal Mohit Chauhan",
    "Twist Love Aaj Kal Neeraj Shridhar",
    "Chor Bazaari Love Aaj Kal",
    "Dheeme Dheeme Pati Patni Aur Woh",
    "Muqabla Street Dancer 3D",
    "Besharam Rang Pathaan",
    "Jhoome Jo Pathaan Arijit Singh",
    "Lutt Putt Gaya Dunki Arijit Singh",
    "Sooraj Hua Maddham? no, Kabhi Alvida Naa Kehna Mitwa",
    "Mitwa Kabhi Alvida Naa Kehna Shafqat Amanat Ali",
    "Tumhi Dekho Naa Kabhi Alvida Naa Kehna",
    "Tere Bina Guru AR Rahman",
    "Barso Re Guru Shreya Ghoshal",
    "Bol Na Halke Halke Jhoom Barabar Jhoom",
    "Tere Naina My Name Is Khan",
    "Sajda My Name Is Khan",
    "Noor E Khuda My Name Is Khan",
    "Uff Yeh Noor? no, Noor E Khuda",
    "Zoobi Doobi 3 Idiots Sonu Nigam Shreya Ghoshal",
    "Give Me Some Sunshine 3 Idiots",
    "Behti Hawa Sa Tha Woh 3 Idiots",
    "Teri Ore Singh Is Kinng Rahat Fateh Ali Khan",
    "Peecha Chhute? no, Khuda Jaane Bachna",
    "Bakhuda Tumhi Ho Kismat Konnection Atif Aslam",
    "Pehli Nazar Mein Race Atif Aslam",
    "Kuch Kam Dostana",
    "Jaane Kyun Dostana Vishal Dadlani",
    "Desi Girl Dostana",
    "Maa Taare Zameen Par Shankar Mahadevan",
    "Kholo Kholo Taare Zameen Par",
    "Pehla Nasha? no, Chand Sifarish Fanaa Shaan",
    "Mere Haath Mein Fanaa Sonu Nigam",
    "Dekho Na Fanaa Sonu Nigam",
    "Shukran Allah Kurbaan Sonu Nigam",
    "Tujh Mein Rab Dikhta Hai Rab Ne Bana Di Jodi",
    "Haule Haule Rab Ne Bana Di Jodi",
    "Dance Pe Chance Rab Ne Bana Di Jodi",
    "Phir Milenge Chalte Chalte",
    "Aaj Kal Tere Mere? no, Humko Deewana Kar Gaye",
    "Dil Mein Baji Guitar Apna Sapna Money Money",
    "Subha Hone Na De Desi Boyz",
    "Tu Mera Hero Desi Boyz",
    "Hookah Bar Khiladi 786",
    "Lonely Khiladi 786",
    "Saree Ke Fall Sa R Rajkumar",
    "Gandi Baat R Rajkumar",
    "Tu Hi Tu Kick",
    "Hangover Kick Salman Khan",
    "Jumme Ki Raat Kick",
    "Yaar Naa Miley Kick",
    "Sun Saathiya ABCD 2 Priya Saraiya",
    "Bezubaan Phir Se ABCD 2",
    "Tera Fitoor Genius Arijit Singh",
    "Duniya Luka Chuppi Akhil Dhvani Bhanushali",
    "Photo Luka Chuppi Karan Sehmbi",
    "Coca Cola Luka Chuppi",
    "Coka? no, Leja Re Dhvani Bhanushali",
    "Vaaste Dhvani Bhanushali",
    "Dilbaro Raazi Harshdeep Kaur",
    "Ae Watan Raazi Arijit Singh",
    "Naina Dangal Arijit Singh",
    "Dhaakad? no, Dangal Title Track",
    "Haanikaarak Bapu Dangal",
    "Jagga Jiteya Uri",
    "Chogada Loveyatri",
    "Akh Lad Jaave Loveyatri",
    "Tera Hua Loveyatri Atif Aslam",
    "Dil Meri Na Sune Genius Atif Aslam",
    "O Saathi Baaghi 2 Atif Aslam",
    "Lo Safar Baaghi 2 Jubin Nautiyal",
    "Mundiyan Baaghi 2",
    "Bom Diggy Diggy Zack Knight",
    "Dil Chori Sonu Ke Titu Ki Sweety",
    "Chhote Chhote Peg",
    "Subah Subah Sonu Ke Titu Ki Sweety",
    "Kaun Tujhe MS Dhoni Palak Muchhal",
    "Jab Tak MS Dhoni Armaan Malik",
    "Besabriyaan MS Dhoni Armaan Malik",
    "Phir Kabhi MS Dhoni Arijit Singh",
    "Bol Do Na Zara? no, Wajah Tum Ho Title Track",
    "Pal Jalebi Arijit Singh Shreya Ghoshal",
    "Qaafirana? no, Thodi Jagah Marjaavaan Arijit Singh",
    "Kinna Sona Marjaavaan Jubin Nautiyal",
    "Shayad? no, Ek Ladki Ko Dekha Toh Aisa Laga Darshan Raval",
    "Sanam Teri Kasam Title Track Ankit Tiwari",
    "Tera Chehra Sanam Teri Kasam Arijit Singh",
    "Kheech Meri Photo Sanam Teri Kasam",
    "Bewajah Sanam Teri Kasam",
]

REJECT_WORDS = (
    "reel", "#shorts", "shorts", "podcast", "jukebox", "nonstop", "non-stop",
    "mashup", "full album", "1 hour", "2 hour", "hour", "lofi", "slowed",
    "reverb", "interview", "reaction", "whatsapp status", "ringtone", "teaser",
    "trailer", "judges", "indian idol", "audition", "saregama", "superstar singer",
    "episode", "ai generated", "ai song", "ai cover", "ai version", "suno",
    "udio", "vlog", "vlogger", "youtuber", "cover", "karaoke", "instrumental",
    "remix", "rap", "hip hop", "hip-hop", "cypher", "diss", "freestyle",
    "gangster", "drill", "badshah", "honey singh", "raftaar", "emiway", "krsna",
    "mc stan", "divine", "bohemia", "sidhu moose", "shubh", "karan aujla", "rapperiya",
)

STRIP_TAG_PATTERNS = [
    r"\[.*?official.*?\]", r"\(.*?official.*?\)",
    r"\[.*?music video.*?\]", r"\(.*?music video.*?\)",
    r"\[.*?full video.*?\]", r"\(.*?full video.*?\)",
    r"\[.*?full song.*?\]", r"\(.*?full song.*?\)",
    r"\[.*?lyrical.*?\]", r"\(.*?lyrical.*?\)",
    r"\[.*?lyrics.*?\]", r"\(.*?lyrics.*?\)",
    r"\[.*?4k.*?\]", r"\(.*?4k.*?\)",
    r"\[.*?hd.*?\]", r"\(.*?hd.*?\)",
    r"\b4k\b", r"\buhd\b", r"\b8k\b",
    r"\bofficial\s+video\b", r"\bofficial\s+music\s+video\b", r"\bofficial\s+audio\b",
    r"\bfull\s+video\b", r"\bfull\s+song\b", r"\bvideo\s+song\b", r"\blyrical\s+video\b",
]

STOP_WORDS = {
    "the", "official", "video", "audio", "song", "songs", "hd", "full", "new",
    "latest", "haryanvi", "punjabi", "rajasthani", "marwadi", "hindi", "title",
    "track", "lyrics", "lyrical", "acoustic", "ft", "feat", "prod", "by", "with",
    "and", "of", "me", "ke", "ki", "ka", "se", "toh", "re", "ji", "live", "music",
    "talwiinder", "anuv", "jain", "aditya", "rikhari", "arijit", "singh", "pritam",
    "diljit", "dosanjh", "praak", "ammy", "virk", "sonu", "nigam", "udit", "narayan",
    "kumar", "sanu", "alka", "yagnik", "shreya", "ghoshal", "mohit", "chauhan",
    "darshan", "raval", "harrdy", "sandhu", "guru", "randhawa", "atif", "aslam",
    "ranbir", "kapoor", "shah", "rukh", "salman", "akshay", "hrithik", "series",
    "sony", "zee", "yrf", "tips", "speed", "yeh", "jawaani", "deewani", "rockstar",
    "tamasha", "kabir", "stree", "animal", "mohabbatein", "dhadkan", "barfi",
    "dunki", "jawan", "rocky", "rani", "bhediya", "brahmastra", "kedarnath",
    "jannat", "laapataa", "ladies", "munjya", "coke", "studio", "pakistan",
    "indie", "popular", "superhit", "hit", "original", "version", "hai", "hum",
    "aaye", "jab", "we", "met", "aashiqui", "villain", "raazi", "dangal", "ms", "dhoni",
}

lock = threading.Lock()
print_lock = threading.Lock()
stop_event = threading.Event()
research_done = threading.Event()
_tl = threading.local()

seen_ids: set[str] = set()
existing_stems: set[str] = set()
existing_raw_names: list[str] = []
existing_title_keys: set[str] = set()
staged_bytes = 0
staged_count = 0


def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    with print_lock:
        print(f"[{ts}] {msg}", flush=True)


def to_ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")


def clean_title_and_artist(info: dict) -> tuple[str, str, str]:
    raw_title = info.get("track") or info.get("title") or "Unknown Track"
    raw_artist = info.get("artist") or info.get("creator") or info.get("uploader") or info.get("channel") or "Various"
    artist = to_ascii(str(raw_artist))
    artist = re.sub(r"\b(official|music|records|entertainment|films|channel|vevo|topic|india|company)\b", "", artist, flags=re.IGNORECASE)
    artist = re.sub(r'[<>:"/\\|?*#]', " ", artist)
    artist = re.sub(r"\s+", " ", artist).strip(" -_.,") or "Various"

    title = to_ascii(str(raw_title))
    for pat in STRIP_TAG_PATTERNS:
        title = re.sub(pat, " ", title, flags=re.IGNORECASE)
    title = re.sub(r'[<>:"/\\|?*#]', " ", title)
    title = re.sub(r"\s+", " ", title).strip(" -_.,")
    if " - " in title and len(artist) > 20:
        parts = [p.strip() for p in title.split(" - ", 1)]
        if parts[0] and parts[1]:
            artist, title = parts[0], parts[1]
    if not title:
        title = f"Track_{info.get('id', '000')}"
    artist_short = artist[:22].strip(" -_.,")
    title_max = 56 - len(artist_short) - 3
    title_short = title[:max(10, title_max)].strip(" -_.,")
    stem = re.sub(r"\s+", " ", f"{artist_short} - {title_short}").strip(" -_.,")[:56].strip(" -_.,")
    return f"{stem}.mp3", artist_short, title_short


def extract_tokens(text: str) -> set[str]:
    s = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return {w for w in s.split() if len(w) >= 2 and w not in STOP_WORDS}


def is_dup(title_text: str) -> bool:
    tokens = extract_tokens(title_text)
    if not tokens:
        return False
    key = " ".join(sorted(tokens)[:3])
    if key in existing_title_keys:
        return True
    for raw in existing_raw_names:
        rtoks = extract_tokens(raw.split(" - ", 1)[-1])
        if not rtoks:
            continue
        inter = tokens & rtoks
        if (len(tokens) == 1 and tokens <= rtoks) or (len(rtoks) == 1 and rtoks <= tokens):
            return True
        if len(inter) >= 2 and (len(inter) / min(len(tokens), len(rtoks))) >= 0.65:
            return True
    return False


def register_name(stem: str) -> None:
    existing_stems.add(stem.lower())
    existing_raw_names.append(stem.lower())
    toks = extract_tokens(stem.split(" - ", 1)[-1])
    if toks:
        existing_title_keys.add(" ".join(sorted(toks)[:3]))


def get_cookie_file() -> str | None:
    if not COOKIE_FILE.exists():
        return None
    cf = getattr(_tl, "cf", None)
    if cf and Path(cf).exists():
        return cf
    dst = TMP_DIR / f"cookies_{threading.get_ident()}.txt"
    shutil.copyfile(COOKIE_FILE, dst)
    _tl.cf = str(dst)
    return str(dst)


def seed_existing() -> None:
    if DOWNLOADED_IDS_FILE.exists():
        for line in DOWNLOADED_IDS_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                seen_ids.add(line.strip())
    if SD_SNAPSHOT_FILE.exists():
        for line in SD_SNAPSHOT_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                register_name(line.strip())
    if PACKER_LOG_FILE.exists():
        for line in PACKER_LOG_FILE.read_text(encoding="utf-8").splitlines():
            if "PUSHED_OK" in line and " | " in line:
                parts = line.split(" | ")
                if len(parts) >= 3:
                    name = parts[2].strip()
                    if name.endswith(".mp3"):
                        name = name[:-4]
                    register_name(name)
    if STAGING_DIR.exists():
        for p in STAGING_DIR.glob("*.mp3"):
            register_name(p.stem)


def research_one(query: str) -> tuple[str, dict] | None:
    if research_done.is_set():
        return None
    if "?" in query:
        query = query.split(",")[-1].strip()
    with lock:
        if is_dup(query):
            return None
    cf = get_cookie_file()
    opts_flat = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "ignoreerrors": True,
        "socket_timeout": 12,
        **({"cookiefile": cf} if cf else {}),
    }
    opts_full = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "noplaylist": True,
        "socket_timeout": 12,
        **({"cookiefile": cf} if cf else {}),
    }
    try:
        with yt_dlp.YoutubeDL(opts_flat) as ydl:
            res = ydl.extract_info(f"ytsearch3:{query}", download=False)
        for entry in (res or {}).get("entries") or []:
            if not entry or not entry.get("id"):
                continue
            vid = entry["id"]
            dur = entry.get("duration")
            if dur is not None and not (120 <= dur <= 330):
                continue
            etitle = entry.get("title") or ""
            elower = etitle.lower()
            if "@" in etitle or any(b in elower for b in REJECT_WORDS):
                continue
            with lock:
                if vid in seen_ids or is_dup(etitle):
                    continue
                seen_ids.add(vid)
            with yt_dlp.YoutubeDL(opts_full) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
            if not info:
                continue
            d = info.get("duration") or 0
            if not (120 <= d <= 330):
                continue
            views = info.get("view_count") or 0
            likes = info.get("like_count") or 0
            if views < MIN_VIEW_COUNT or likes <= 500:
                continue
            raw_t = info.get("title") or ""
            comb = f"{raw_t} {info.get('artist') or ''} {info.get('uploader') or ''}".lower()
            if "@" in raw_t or any(b in comb for b in REJECT_WORDS):
                continue
            fn, _, ts = clean_title_and_artist(info)
            if ts.startswith("Track_"):
                continue
            with lock:
                if fn[:-4].lower() in existing_stems or is_dup(ts):
                    continue
                register_name(fn[:-4])
            return (vid, info)
    except Exception:
        return None
    return None


def download_and_save(item: tuple[str, dict]) -> None:
    global staged_bytes, staged_count
    if stop_event.is_set():
        return
    vid, info = item
    fn, artist, title = clean_title_and_artist(info)
    raw_tpl = str(TMP_DIR / f"{vid}_raw.%(ext)s")
    tmp_mp3 = TMP_DIR / f"{vid}_{fn}"
    dest_mp3 = STAGING_DIR / fn

    if dest_mp3.exists():
        return

    cf = get_cookie_file()
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        **({"cookiefile": cf} if cf else {}),
        "format": "bestaudio[acodec!=iamf]/bestaudio/best",
        "outtmpl": raw_tpl,
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 4,
        "socket_timeout": 15,
    }
    raw_files = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={vid}"])
        if stop_event.is_set():
            return
        raw_files = list(TMP_DIR.glob(f"{vid}_raw.*"))
        if not raw_files:
            return
        cmd = [
            "ffmpeg", "-y", "-threads", str(FFMPEG_THREADS),
            "-i", str(raw_files[0]),
            "-vn", "-map", "0:a:0", "-map_metadata", "-1",
            "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-id3v2_version", "3",
            "-metadata", f"title={title}", "-metadata", f"artist={artist}",
            str(tmp_mp3),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if res.returncode != 0 or not tmp_mp3.exists() or tmp_mp3.stat().st_size < 10240:
            return
        size_b = tmp_mp3.stat().st_size
        with lock:
            if stop_event.is_set() or staged_bytes >= TARGET_BUDGET_BYTES:
                stop_event.set()
                return
            tmp_mp3.replace(dest_mp3)
            staged_bytes += size_b
            staged_count += 1
            with open(DOWNLOADED_IDS_FILE, "a", encoding="utf-8") as f:
                f.write(vid + "\n")
            mb = staged_bytes / (1024 * 1024)
            log(f"[DL #{staged_count}] {fn:<58} | {size_b/(1024*1024):.2f} MB | Total: {mb:.2f} / {TARGET_BUDGET_MB} MB")
            if staged_bytes >= TARGET_BUDGET_BYTES:
                stop_event.set()
            if staged_count % 15 == 0:
                gc.collect()
    except Exception as exc:
        log(f"[DL ERR {vid}] {exc}")
    finally:
        for rf in raw_files:
            try:
                if rf.exists():
                    os.remove(rf)
            except OSError:
                pass
        if tmp_mp3.exists():
            try:
                os.remove(tmp_mp3)
            except OSError:
                pass


def main() -> int:
    global staged_bytes, staged_count, TARGET_BUDGET_MB, TARGET_BUDGET_BYTES, COOKIE_FILE
    parser = argparse.ArgumentParser()
    parser.add_argument("--budget-mb", type=int, default=TARGET_BUDGET_MB)
    parser.add_argument("--cookies", type=str, default="")
    args = parser.parse_args()
    TARGET_BUDGET_MB = args.budget_mb
    TARGET_BUDGET_BYTES = TARGET_BUDGET_MB * 1024 * 1024
    if args.cookies:
        COOKIE_FILE = Path(args.cookies)

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    seed_existing()
    staged_bytes = sum(p.stat().st_size for p in STAGING_DIR.glob("*.mp3"))
    staged_count = len(list(STAGING_DIR.glob("*.mp3")))
    log(f"Seeded {len(existing_raw_names)} existing tracks | Already staged: {staged_count} ({staged_bytes/(1024*1024):.2f} MB)")

    t0 = time.time()
    log(f"PHASE 1 (RESEARCH ONLY, {META_WORKERS} threads, ZERO delay): Scanning {len(SONGS_TO_FIND)} viral queries...")
    verified = []
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=META_WORKERS)
    futs = [pool.submit(research_one, q) for q in SONGS_TO_FIND]
    for fut in concurrent.futures.as_completed(futs):
        res = fut.result()
        if res:
            verified.append(res)
            if len(verified) >= 135:
                research_done.set()
                break
    pool.shutdown(wait=False, cancel_futures=True)
    log(f"PHASE 1 DONE in {time.time() - t0:.1f}s: Verified {len(verified)} brand-new 1M+ view Instagram_Viral tracks!")

    t1 = time.time()
    log(f"PHASE 2 (FULL-BLAST PARALLEL DOWNLOAD, {DL_WORKERS} workers, ZERO gaps) -> Target {TARGET_BUDGET_MB} MB...")
    dl_pool = concurrent.futures.ThreadPoolExecutor(max_workers=DL_WORKERS)
    futs = [dl_pool.submit(download_and_save, item) for item in verified]
    for fut in concurrent.futures.as_completed(futs):
        try:
            fut.result()
        except Exception:
            pass
        if stop_event.is_set():
            break
    dl_pool.shutdown(wait=True, cancel_futures=True)

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    gc.collect()
    final_mb = sum(p.stat().st_size for p in STAGING_DIR.glob("*.mp3")) / (1024 * 1024)
    final_cnt = len(list(STAGING_DIR.glob("*.mp3")))
    log(f"COMPLETE in {time.time() - t1:.1f}s download phase! Staged {final_cnt} Instagram_Viral tracks ({final_mb:.2f} MB) in {STAGING_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

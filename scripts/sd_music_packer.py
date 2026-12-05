import argparse
import concurrent.futures
import gc
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path
from queue import Empty, Queue

import yt_dlp

# ==============================================================================
# CONFIGURATION
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
TMP_DIR = BASE_DIR / "tmp"
STAGING_DIR = BASE_DIR / "staging" / "Music"
SD_SNAPSHOT_FILE = BASE_DIR / "sd_snapshot.txt"
DOWNLOADED_IDS_FILE = BASE_DIR / "downloaded_ids.txt"
LOG_FILE = BASE_DIR / "packer.log"

PHONE_NAME_MATCH = ""  # Empty = match any phone in This PC with an SD card, or pass --phone
SD_CARD_NAME = "SD card"

COOKIE_FILE = BASE_DIR / "cookies.txt"

MAX_WORKERS = 6                  # 6 parallel download + encode workers
META_WORKERS = 6                 # Parallel metadata checks using exported cookies.txt
FFMPEG_THREADS = 2
TARGET_MIN_FREE_KB = 10 * 1024   # 10 MB
TARGET_MAX_FREE_KB = 20 * 1024   # 20 MB
MAX_PER_ARTIST = 20              # Cap individual artists (labels exempted below)
MIN_VIEW_COUNT = 1_000_000       # Only real popular tracks (1M+ views; blocks AI/vlogger/spam)

LABEL_KEYS = {
    "t-series", "t-series apna punjab", "t-series bollywood cla", "t-series rajasthani",
    "zee", "zee rajasthani", "zee haryanvi", "sony", "sonymusicindiavevo", "tips", "yrf",
    "speed", "speed haryanvi", "veena", "sonotek", "sonotek punjabi", "sonotek ragni",
    "sonotek masti", "mor haryanvi", "mor", "white hill", "white hill dhaakad",
    "geet mp3", "venus", "venus movies", "ishtar", "ishtar punjabi", "rdc rajasthani hd",
    "coke studio", "coke studio pakistan", "dm - desi melodies", "desi geet", "mahra tora",
    "nav haryanvi", "vats", "humble", "bajate raho punjabi", "various", "indie", "7clouds",
    "trouper", "ks", "saga haryanvi", "crown",
}

CATEGORIES = {
    "Instagram_Viral": {
        "ratio": 0.40,
        "curated_songs": [
            "Wishes Hasan Raheem Talwiinder",
            "Kalyani ARJN Ronn Shreya Ghoshal",
            "Bairan Banjaare song",
            "Haseen Talwiinder",
            "Khayaal Talwiinder",
            "Dhundhala Yashraj Talwiinder",
            "Nasha Talwiinder",
            "Tu Talwiinder",
            "Gallan 4 Talwiinder",
            "Jhol Maanu Annural Khalid Coke Studio",
            "Ishq Faheem Abdullah Rauhan Malik",
            "Sahiba Aditya Rikhari",
            "Samjho Na Aditya Rikhari",
            "Paro Aditya Rikhari",
            "Husn Anuv Jain",
            "Jo Tum Mere Ho Anuv Jain",
            "Baarishein Anuv Jain",
            "Alag Aasmaan Anuv Jain",
            "Gul Anuv Jain",
            "Finding Her Kushagra",
            "Iraaday Abdul Hannan Rovalio",
            "Tu Hai Kahan AUR",
            "Maand Bayaan Hasan Raheem",
            "Pal Pal Afusic",
            "Raanjhan Do Patti Sachet Parampara",
            "Akhiyaan Gulaab Shahid Kapoor Mitraz",
            "Sajni Laapataa Ladies Arijit Singh",
            "O Maahi Dunki Arijit Singh",
            "Teri Baaton Mein Aisa Uljha Jiya Title Song",
            "Aaj Ki Raat Stree 2 Madhubanti Bagchi",
            "Tainu Khabar Nahi Munjya Arijit Singh",
            "Satranga Animal Arijit Singh",
            "Pehle Bhi Main Animal Vishal Mishra",
            "Chaleya Jawan Arijit Singh Shilpa Rao",
            "Apna Bana Le Bhediya Arijit Singh",
            "Kesariya Brahmastra Arijit Singh",
            "Tere Hawaale Laal Singh Chaddha Arijit Singh",
            "Choo Lo The Local Train",
            "Aaoge Tum Kabhi The Local Train",
            "Kabira Yeh Jawaani Hai Deewani",
            "Ilahi Yeh Jawaani Hai Deewani",
            "Subhanallah Yeh Jawaani Hai Deewani",
            "Shayad Love Aaj Kal Arijit Singh",
            "Hawayein Jab Harry Met Sejal Arijit Singh",
            "Channa Mereya Ae Dil Hai Mushkil",
            "Agar Tum Saath Ho Tamasha",
            "Kaise Hua Kabir Singh Vishal Mishra",
            "Tujhe Kitna Chahne Lage Kabir Singh",
            "Maan Meri Jaan King",
            "Tu Aake Dekhle King",
            "Qaafirana Kedarnath Arijit Singh",
            "Namo Namo Kedarnath Amit Trivedi",
            "Phir Le Aaya Dil Barfi",
            "Raabta Agent Vinod Arijit Singh",
            "Tera Hone Laga Hoon Ajab Prem Ki Ghazab Kahani",
            "Pee Loon Once Upon A Time In Mumbai",
            "Zara Sa Jannat KK",
            "Dil Ibaadat Tum Mile KK",
            "Tu Hi Haqeeqat Tum Mile Javed Ali",
            "Kabhie Kabhie Aditi Jaane Tu Ya Jaane Na",
            "Kun Faya Kun Rockstar",
            "Tum Ho Rockstar Mohit Chauhan",
            "Phir Se Ud Chala Rockstar",
            "Tera Yaar Hoon Main Sonu Ke Titu Ki Sweety",
            "Tere Vaaste Zara Hatke Zara Bachke",
            "Heeriye Jasleen Royal Arijit Singh",
            "Ve Kamleya Rocky Aur Rani Arijit Singh",
            "Tum Kya Mile Rocky Aur Rani",
            "Nadaaniyan Akshath",
            "Khoobsurat Stree 2 Vishal Mishra",
            "Soni Soni Ishq Vishk Rebound Darshan Raval",
            "Tera Zikr Darshan Raval",
            "Asal Mein Darshan Raval",
            "Chogada Loveyatri Darshan Raval",
            "Kamariya Mitron Darshan Raval",
            "Paani Da Rang Vicky Donor Ayushmann Khurrana",
            "Nazm Nazm Bareilly Ki Barfi Arko",
            "Mitti Di Khushboo Ayushmann Khurrana",
            "Mere Bina Crook Nikhil D Souza",
            "Sooraj Dooba Hain Roy Arijit Singh",
            "Matargashti Tamasha Mohit Chauhan",
            "Badtameez Dil Yeh Jawaani Hai Deewani",
            "Ghungroo War Arijit Singh Shilpa Rao",
            "Kala Chashma Baar Baar Dekho",
            "Nashe Si Chadh Gayi Befikre",
            "Uff Teri Adaa Karthik Calling Karthik",
            "Senorita Zindagi Na Milegi Dobara",
            "Dil Dhadakne Do Zindagi Na Milegi Dobara",
            "Gallan Goodiyaan Dil Dhadakne Do",
            "London Thumakda Queen",
            "Kar Gayi Chull Kapoor and Sons",
            "Morni Banke Badhaai Ho",
            "Sauda Khara Khara Good Newwz",
            "Bijlee Bijlee Harrdy Sandhu",
            "Kya Baat Ay Harrdy Sandhu",
            "Humsafar Badrinath Ki Dulhania",
            "Zaalima Raees Arijit Singh",
            "Enna Sona OK Jaanu Arijit Singh",
            "Bolna Kapoor and Sons Arijit Singh",
            "Tera Ban Jaunga Kabir Singh",
        ],
        "queries": [
            "most viewed hindi romantic songs youtube",
            "top trending instagram reel songs hindi 2024 2025",
            "Talwiinder romantic melodic hit songs",
            "Anuv Jain Aditya Rikhari indie hit songs",
            "Arijit Singh top most viewed romantic songs",
            "Darshan Raval hit romantic songs youtube",
            "Atif Aslam bollywood romantic hit songs",
            "KK Mohit Chauhan evergreen romantic hits",
            "Pritam Amit Trivedi Bollywood feel good hits",
            "indie pop hindi viral songs youtube millions",
            "Coke Studio India Pakistan most viewed songs",
            "Shreya Ghoshal Sunidhi Chauhan hit bollywood songs",
            "bollywood wedding dance sangeet hit songs",
            "Vishal Mishra Sachet Parampara hit songs",
            "Jubin Nautiyal romantic bollywood hit songs",
            "Armaan Malik romantic hindi hit songs",
            "2010s bollywood romantic hit songs most viewed",
            "trending hindi indie songs 2025 2026",
            "indian indie pop aesthetic love songs",
            "bollywood feel good travel songs most viewed",
            "hindi sad romantic songs arijit singh most viewed",
            "bollywood 2015 2024 top hit romantic songs",
            "mitraz king anuv jain aditya rikhari songs",
            "zaeden prateek kuhad when chai met toast songs",
            "sanam puri acoustic bollywood hits",
            "sachin jigar romantic bollywood hits",
            "vishal shekhar hit romantic dance songs",
            "shankar ehsaan loy hit songs",
            "ajay atul romantic bollywood hits",
            "best of stebin ben romantic hindi songs",
            "best of mithoon romantic bollywood songs",
            "best of jeet gannguli romantic hindi songs",
            "best of ankit tiwari romantic songs",
            "best of rahat fateh ali khan bollywood songs",
            "best of shafqat amanat ali bollywood songs",
            "best of mohit chauhan romantic bollywood songs",
            "best of javed ali romantic hindi songs",
            "best of tulsi kumar palak muchhal romantic songs",
            "best of neha kakkar romantic dance hit songs",
            "best of asees kaur romantic hindi songs",
            "best of shilpa rao bollywood hit songs",
            "best of jonita gandhi hindi songs",
            "best of jasleen royal indie bollywood songs",
            "best of gajendra verma romantic songs",
            "best of akhil sachdeva romantic songs",
            "best of b praak hindi bollywood romantic songs",
            "best of tanishk bagchi hit bollywood songs",
            "best of rochak kohli romantic songs",
            "best of amaal mallik romantic songs",
            "best of yasser desai romantic hindi songs",
            "best of kailash kher sufi bollywood songs",
            "best of a r rahman hindi romantic songs",
            "bollywood road trip songs hindi hit",
            "monsoon romantic hindi songs bollywood",
            "college love story hindi bollywood songs",
            "aashiqui 2 ek villain hamari adhuri kahani songs",
            "veer zaara kal ho naa ho main hoon na songs",
            "bajrangi bhaijaan sultan tiger zinda hai songs",
            "yeh jawaani hai deewani tamasha rockstar songs",
            "dil dhadakne do zindagi na milegi dobara songs",
            "3 idiots ghajini jab we met hit songs",
            "shershaah kabir singh brahmastra hit songs",
            "jawan pathaan dunki stree 2 hit songs",
            "animal tu jhoothi main makkaar rocky aur rani songs",
            "darshan raval jubin nautiyal armaan malik new songs",
            "shreya ghoshal arijit singh duet romantic songs",
            "atif aslam rahat fateh ali khan romantic songs",
            "indian indie hits 2023 2024 2025 anuv jain talwiinder",
        ],
    },
    "Haryanvi": {
        "ratio": 0.20,
        "curated_songs": [
            "52 Gaj Ka Daman Renuka Panwar Desi Records",
            "Teri Aakhya Ka Yo Kajal Sapna Choudhary",
            "Chatak Matak Renuka Panwar Sapna Choudhary",
            "Balam Thanedar Pranjal Dahiya",
            "Gypsy GD Kaur Pranjal Dahiya",
            "Moto Diler Kharkiya Anjali Raghav",
            "Solid Body Raju Punjabi Sapna Choudhary",
            "Chundadi Jaipur Ki Vishvajeet Choudhary",
            "Bahu Kale Ki Ajay Hooda",
            "Teri Lat Lag Jagi Sonika Singh",
            "Laad Piya Ke Raju Punjabi Sapna Choudhary",
            "Kallo Ajay Hooda",
            "Matak Chalungi Sapna Choudhary",
            "Ghunghat Sapna Choudhary",
            "Paani Chhalkave Renuka Panwar",
            "Kala Daman Renuka Panwar",
            "Kabootar Renuka Panwar",
            "Desi Desi Na Bolya Kar Raju Punjabi",
            "Tu Cheez Lajawab Sapna Choudhary",
            "Chetak Sapna Choudhary",
            "Jale Sapna Choudhary",
            "Gori Nache Re Haryanvi Song",
            "Bairan Haryanvi Song",
            "Daman Renuka Panwar Pranjal Dahiya",
            "Loot Liya Haryanvi Song",
            "Nakhro Haryanvi Song",
            "Palazzo Haryanvi Song Shivjot",
            "Suit Gulabi Haryanvi Song",
            "Chaska Red Ferrari Haryanvi",
            "Raja Rani Haryanvi Dance Song",
        ],
        "queries": [
            "Renuka Panwar most viewed haryanvi hit songs",
            "Sapna Choudhary most viewed haryanvi dance songs",
            "Pranjal Dahiya haryanvi hit dance songs",
            "Vishvajeet Choudhary haryanvi hit songs",
            "Raju Punjabi haryanvi superhit dance songs",
            "Diler Kharkiya haryanvi dance songs",
            "most viewed haryanvi wedding dance songs youtube",
            "haryanvi trending dance song 2024 2025",
            "Sonika Singh Anjali Raghav haryanvi hit songs",
            "Gulzaar Chhaniwala melodic haryanvi songs",
            "Gajender Phogat haryanvi hit songs",
            "Ruchika Jangid haryanvi hit songs",
            "Kay D MD KD haryanvi dance hit songs",
            "Amit Saini Rohtakiya romantic haryanvi songs",
            "Khasa Aala Chahar melodic haryanvi songs",
            "Bintu Pabra haryanvi hit songs",
            "Surender Romio haryanvi dance songs",
            "Pardeep Boora Sapna Choudhary hit songs",
            "Aman Jaji haryanvi hit dance songs",
            "haryanvi romantic dj dance hit songs 2023",
        ],
    },
    "Punjabi": {
        "ratio": 0.15,
        "curated_songs": [
            "Raataan Lambiyan Jubin Nautiyal Asees Kaur",
            "Lehanga Jass Manak",
            "Prada Jass Manak",
            "Suit Suit Guru Randhawa",
            "Lahore Guru Randhawa",
            "High Rated Gabru Guru Randhawa",
            "Ishare Tere Guru Randhawa",
            "Soch Harrdy Sandhu",
            "Naah Harrdy Sandhu",
            "Backbone Harrdy Sandhu",
            "Bapu Zimidar Jassi Gill",
            "Nikle Currant Jassi Gill Neha Kakkar",
            "Guitar Sikhda Jassi Gill",
            "Tareyaan De Des Prabh Gill",
            "Designer Nimrat Khaira",
            "Jaani Tera Naa Sunanda Sharma",
            "Sandal Sunanda Sharma",
            "Mummy Nu Pasand Sunanda Sharma",
            "Yeah Baby Garry Sandhu",
            "Udaarian Satinder Sartaaj",
            "Sai Satinder Sartaaj",
            "Coka Sukh-E",
            "3 Peg Sharry Mann",
            "Hostel Sharry Mann",
            "Patiala Peg Diljit Dosanjh",
            "5 Taara Diljit Dosanjh",
            "Born To Shine Diljit Dosanjh",
            "G.O.A.T. Diljit Dosanjh",
            "Naina Diljit Dosanjh Crew",
            "Qismat 2 Title Track Ammy Virk",
        ],
        "queries": [
            "Diljit Dosanjh romantic melodic hit songs",
            "Ammy Virk B Praak romantic punjabi songs",
            "Harrdy Sandhu Guru Randhawa hit songs",
            "Jass Manak Maninder Buttar romantic punjabi",
            "Akhil Prabh Gill Punjabi love songs",
            "Nimrat Khaira Sunanda Sharma hit songs",
            "Jassi Gill melodic punjabi hit songs",
            "Satinder Sartaaj soulful punjabi songs",
            "most viewed punjabi romantic songs youtube",
            "punjabi wedding dance hit songs",
            "Gurnam Bhullar punjabi romantic hit songs",
            "Jordan Sandhu punjabi hit songs",
            "Kulwinder Billa punjabi romantic songs",
            "Tarsem Jassar melodic punjabi songs",
            "Babbal Rai punjabi love songs",
            "Sharry Mann punjabi hit songs",
            "Garry Sandhu punjabi hit songs",
            "Parmish Verma melodic punjabi songs",
            "Kaka punjabi hit romantic songs",
            "Ranjit Bawa punjabi hit songs",
        ],
    },
    "Rajasthani": {
        "ratio": 0.15,
        "curated_songs": [
            "Chaudhary Mame Khan Coke Studio",
            "Chirmi Seema Mishra Veena Music",
            "Gorband Nakhralo Seema Mishra",
            "Kesariya Balam Aavo Ni Padharo Mhare Des",
            "Pallu Latke Rajasthani Song",
            "Madaliyo Maina Mewadi Rajasthani Song",
            "Lahariyo Seema Mishra",
            "Piyu Piyu Bole Piya Moriyo Seema Mishra",
            "Neno Ra Moti Rajasthani Song",
            "Banna Re Bagan Mein Jhula",
            "Hivde Se Door Mat Jay Seema Mishra",
            "Balam Chhoto So Rajasthani Song",
            "Dholida Rajasthani Folk Song",
            "Morni Baga Ma Bole Aadhi Raat Ma",
            "Holya Mein Ude Re Gulal Rajasthani",
            "Kaga Sab Tan Khaiyo Rajasthani",
            "Kurja Rajasthani Folk Song",
            "Ghoomar The Legacy Kavita Arya Jassu Khan",
            "Twinkal Vaishnav Marwadi Hit Song",
            "Geeta Goswami Rajasthani Hit Song",
        ],
        "queries": [
            "Veena Music Rajasthani most viewed hit song",
            "RDC Rajasthani most popular dance song",
            "Seema Mishra Rajasthani superhit songs",
            "Mame Khan Rajasthani folk fusion songs",
            "Kapil Jangir Rajasthani hit songs",
            "Rajasthani wedding dance hit song",
            "Swaroop Khan Rajasthani hit songs",
            "Twinkal Vaishnav Rajasthani superhit song",
            "Marwadi folk dance superhit song veena",
            "Rajasthani ghoomar dandiya hit song",
            "Prakash Mali Rajasthani hit song",
            "Geeta Goswami Marwadi hit song",
            "Raju Rawal marwadi romantic hit song",
            "Neelam Raj Nayak marwadi song",
            "Bablu Ankiya rajasthani romantic song",
            "Asha Prajapat rajasthani folk hit song",
            "Chhotu Singh Rawna rajasthani song",
            "Rajasthani banna banni geet hit song",
        ],
    },
    "Bollywood_Retro": {
        "ratio": 0.10,
        "curated_songs": [
            "Pehla Nasha Jo Jeeta Wohi Sikandar",
            "Tujhe Dekha Toh Yeh Jaana Sanam DDLJ",
            "Kuch Kuch Hota Hai Title Track",
            "Suraj Hua Maddham Kabhi Khushi Kabhie Gham",
            "Tum Se Hi Jab We Met",
            "Kaho Naa Pyaar Hai Title Track",
            "Na Tum Jaano Na Hum Kaho Naa Pyaar Hai",
            "Agar Main Kahoon Lakshya",
            "Main Agar Kahoon Om Shanti Om",
            "Ae Mere Humsafar Qayamat Se Qayamat Tak",
            "Zara Zara Rehnaa Hai Terre Dil Mein",
            "Do Dil Mil Rahe Hain Pardes Official",
            "Humko Humise Chura Lo Mohabbatein",
            "Dil Ne Yeh Kaha Hai Dil Se Dhadkan",
            "Tum Dil Ki Dhadkan Mein Dhadkan",
            "Chura Ke Dil Mera Main Khiladi Tu Anari",
            "Baazigar O Baazigar",
            "Jaadu Teri Nazar Darr",
            "Aankhon Ki Gustakhiyan Hum Dil De Chuke Sanam",
            "Raja Ko Rani Se Pyar Ho Gaya",
            "Kitna Pyaara Tujhe Rab Ne Banaya",
            "Pardesi Pardesi Raja Hindustani",
            "Ek Ladki Ko Dekha Toh 1942 A Love Story",
            "Bahon Ke Darmiyan Khamoshi",
            "Tu Hi Re Bombay",
            "Mere Khwabon Mein Jo Aaye DDLJ",
            "Woh Pehli Baar Jab Hum Mile",
            "Dil Laga Liya Maine Dil Hai Tumhaara",
            "Maine Dil Se Kaha Rog KK",
            "Aankhen Khuli Mohabbatein",
            "Chand Chhupa Badal Mein Hum Dil De Chuke Sanam",
            "Bole Chudiyan Kabhi Khushi Kabhie Gham",
            "You Are My Soniya Kabhi Khushi Kabhie Gham",
            "Kal Ho Naa Ho Title Track Sonu Nigam",
            "Kuch To Hua Hai Kal Ho Naa Ho",
            "Main Hoon Na Title Track Sonu Nigam",
            "Tumse Milke Dil Ka Hai Jo Haal Main Hoon Na",
            "Tere Naam Title Track Udit Narayan",
            "Saathiya Title Track Sonu Nigam",
            "Chalte Chalte Title Track",
        ],
        "queries": [
            "90s bollywood romantic hit songs Kumar Sanu Alka Yagnik",
            "Udit Narayan Alka Yagnik 90s superhit songs",
            "Sonu Nigam Shreya Ghoshal 2000s romantic hits",
            "KK Shaan 2000s bollywood hit songs",
            "evergreen 90s bollywood love songs most viewed",
            "early 2000s bollywood romantic hits",
            "Tips Official 90s bollywood hit songs",
            "Kavita Krishnamurthy Sadhana Sargam 90s hits",
            "Abhijeet Bhattacharya 90s bollywood romantic hits",
            "Adnan Sami Lucky Ali 2000s hindi hits",
            "Kishore Kumar Lata Mangeshkar 80s romantic hits",
            "Anuradha Paudwal 90s bollywood love songs",
            "Jatin Lalit Nadeem Shravan 90s hit songs",
            "Anu Malik 90s bollywood romantic hit songs",
        ],
    },
}

REJECT_TITLE_WORDS = (
    "reel",
    "#shorts",
    "shorts",
    "podcast",
    "jukebox",
    "nonstop",
    "non-stop",
    "mashup",
    "full album",
    "1 hour",
    "2 hour",
    "hour",
    "lofi",
    "slowed",
    "reverb",
    "interview",
    "reaction",
    "whatsapp status",
    "ringtone",
    "teaser",
    "trailer",
    "judges",
    "indian idol",
    "audition",
    "saregama",
    "superstar singer",
    "episode",
    "ai generated",
    "ai song",
    "ai cover",
    "ai version",
    "suno",
    "udio",
    "vlog",
    "vlogger",
    "youtuber",
    "cover",
    "karaoke",
    "instrumental",
    "remix",
    "rap",
    "hip hop",
    "hip-hop",
    "cypher",
    "diss",
    "freestyle",
    "gangster",
    "drill",
    "badshah",
    "honey singh",
    "raftaar",
    "emiway",
    "krsna",
    "mc stan",
    "divine",
    "bohemia",
    "sidhu moose",
    "shubh",
    "karan aujla",
    "rapperiya",
)

STRIP_TAG_PATTERNS = [
    r"\[.*?official.*?\]",
    r"\(.*?official.*?\)",
    r"\[.*?music video.*?\]",
    r"\(.*?music video.*?\)",
    r"\[.*?full video.*?\]",
    r"\(.*?full video.*?\)",
    r"\[.*?full song.*?\]",
    r"\(.*?full song.*?\)",
    r"\[.*?lyrical.*?\]",
    r"\(.*?lyrical.*?\)",
    r"\[.*?lyrics.*?\]",
    r"\(.*?lyrics.*?\)",
    r"\[.*?4k.*?\]",
    r"\(.*?4k.*?\)",
    r"\[.*?hd.*?\]",
    r"\(.*?hd.*?\)",
    r"\b4k\b",
    r"\buhd\b",
    r"\b8k\b",
    r"\bofficial\s+video\b",
    r"\bofficial\s+music\s+video\b",
    r"\bofficial\s+audio\b",
    r"\bfull\s+video\b",
    r"\bfull\s+song\b",
    r"\bvideo\s+song\b",
    r"\blyrical\s+video\b",
    r"\bnew\s+(rajasthani|punjabi|haryanvi|marwadi|hindi)\s+song\s*\d*\b",
]


# ==============================================================================
# GLOBAL STATE
# ==============================================================================
stop_event = threading.Event()
mtp_lock = threading.Lock()
state_lock = threading.Lock()
print_lock = threading.Lock()

seen_ids: set[str] = set()
existing_stems: set[str] = set()
existing_title_keys: set[str] = set()
existing_raw_names: list[str] = []
artist_counts: dict[str, int] = {}
category_counts: dict[str, int] = {cat: 0 for cat in CATEGORIES}
total_loaded = 0
aria2c_path = shutil.which("aria2c")
_thread_local = threading.local()


STOP_WORDS = {
    "the", "official", "video", "audio", "song", "songs", "hd", "full", "new",
    "latest", "haryanvi", "punjabi", "rajasthani", "marwadi", "hindi", "title",
    "track", "lyrics", "lyrical", "acoustic", "ft", "feat", "prod", "by", "with",
    "and", "of", "me", "ke", "ki", "ka", "se", "toh", "re", "ji", "live", "music",
    "talwiinder", "anuv", "jain", "aditya", "rikhari", "arijit", "singh", "pritam",
    "diljit", "dosanjh", "praak", "ammy", "virk", "sapna", "choudhary", "pranjal",
    "dahiya", "renuka", "panwar", "ajay", "hooda", "raju", "vishvajeet", "seema",
    "mishra", "mame", "khan", "sonu", "nigam", "udit", "narayan", "kumar", "sanu",
    "alka", "yagnik", "shreya", "ghoshal", "mohit", "chauhan", "darshan", "raval",
    "harrdy", "sandhu", "guru", "randhawa", "jass", "manak", "jassi", "gill",
    "ranbir", "kapoor", "shah", "rukh", "salman", "akshay", "hrithik", "series",
    "veena", "sony", "zee", "yrf", "tips", "speed", "mor", "sonotek", "yeh",
    "jawaani", "deewani", "rockstar", "tamasha", "kabir", "stree", "animal",
    "mohabbatein", "dhadkan", "hindustani", "pardes", "ddlj", "chuke", "sanam",
    "barfi", "dunki", "jawan", "rocky", "rani", "bhediya", "brahmastra", "kedarnath",
    "jannat", "laapataa", "ladies", "munjya", "coke", "studio", "pakistan",
    "indie", "popular", "superhit", "hit", "original", "version", "remix",
    "video", "full", "song", "hai", "hum", "aaye", "jab", "we", "met",
}


def extract_song_tokens(text: str) -> set[str]:
    s = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return {w for w in s.split() if len(w) >= 2 and w not in STOP_WORDS}


def is_duplicate_title(title_text: str, artist_text: str = "") -> bool:
    tokens = extract_song_tokens(title_text)
    if not tokens:
        return False
    key = " ".join(sorted(tokens)[:3])
    if key in existing_title_keys:
        return True
    for raw in existing_raw_names:
        rtoks = extract_song_tokens(raw.split(" - ", 1)[-1])
        if not rtoks:
            continue
        inter = tokens & rtoks
        # If single-word distinctive song title matches or is subset (e.g., ilahi in {ilahi, pri})
        if (len(tokens) == 1 and tokens <= rtoks) or (len(rtoks) == 1 and rtoks <= tokens):
            return True
        if len(inter) >= 2 and (len(inter) / min(len(tokens), len(rtoks))) >= 0.65:
            return True
    return False


def register_existing_name(stem: str) -> None:
    existing_stems.add(stem.lower())
    existing_raw_names.append(stem.lower())
    toks = extract_song_tokens(stem.split(" - ", 1)[-1])
    if toks:
        existing_title_keys.add(" ".join(sorted(toks)[:3]))


def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    with print_lock:
        print(line, flush=True)
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


# ==============================================================================
# SANITIZATION HELPERS
# ==============================================================================
def to_ascii(text: str) -> str:
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("ascii", "ignore").decode("ascii")


def clean_title_and_artist(info: dict) -> tuple[str, str, str]:
    raw_title = info.get("track") or info.get("title") or "Unknown Track"
    raw_artist = (
        info.get("artist")
        or info.get("creator")
        or info.get("uploader")
        or info.get("channel")
        or "Unknown Artist"
    )

    artist = to_ascii(str(raw_artist))
    artist = re.sub(
        r"\b(official|music|records|entertainment|films|channel|vevo|topic|india|company)\b",
        "",
        artist,
        flags=re.IGNORECASE,
    )
    artist = re.sub(r'[<>:"/\\|?*#]', " ", artist)
    artist = re.sub(r"\s+", " ", artist).strip(" -_.,")
    if not artist:
        artist = "Various"

    title = to_ascii(str(raw_title))
    for pat in STRIP_TAG_PATTERNS:
        title = re.sub(pat, " ", title, flags=re.IGNORECASE)
    title = re.sub(r'[<>:"/\\|?*#]', " ", title)
    title = re.sub(r"\s+", " ", title).strip(" -_.,")

    if " - " in title and len(artist) > 20:
        parts = [p.strip() for p in title.split(" - ", 1)]
        if parts[0] and parts[1]:
            artist = parts[0]
            title = parts[1]

    if not title:
        title = f"Track_{info.get('id', '000')}"

    artist_short = artist[:22].strip(" -_.,")
    title_max = 56 - len(artist_short) - 3
    title_short = title[:max(10, title_max)].strip(" -_.,")
    stem = f"{artist_short} - {title_short}"
    stem = re.sub(r"\s+", " ", stem).strip(" -_.,")[:56].strip(" -_.,")
    return f"{stem}.mp3", artist_short, title_short


# ==============================================================================
# PERSISTENT POWERSHELL MTP BRIDGE
# ==============================================================================
class MTPStorage:
    def __init__(self, phone_match: str = PHONE_NAME_MATCH, sd_name: str = SD_CARD_NAME):
        self.phone_match = phone_match
        self.sd_name = sd_name
        self._proc: subprocess.Popen | None = None
        self._line_q: Queue = Queue()
        self._reader_thread: threading.Thread | None = None
        self._op_count = 0
        self._start_ps()

    def _reader_loop(self, proc: subprocess.Popen, q: Queue) -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            q.put(line)
        q.put(None)

    def _start_ps(self) -> None:
        if self._proc and self._proc.poll() is None:
            return
        self._line_q = Queue()
        self._proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self._reader_thread = threading.Thread(
            target=self._reader_loop, args=(self._proc, self._line_q), daemon=True
        )
        self._reader_thread.start()
        self._op_count = 0

    def _exec(self, script_block: str, timeout: float = 45.0) -> list[str]:
        # Recycle PowerShell COM process every 25 calls to prevent Shell.Application COM leaks/hangs
        if self._op_count >= 25:
            self.close()
        self._start_ps()
        self._op_count += 1
        assert self._proc and self._proc.stdin
        marker = f"__END_{time.monotonic_ns()}__"
        wrapped = f"""
try {{
{script_block}
}} catch {{
    Write-Output "ERR|$($_.Exception.Message)"
}}
Write-Output "{marker}"
"""
        self._proc.stdin.write(wrapped + "\n")
        self._proc.stdin.flush()
        lines = []
        deadline = time.monotonic() + timeout
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                self.close()
                raise TimeoutError(f"MTP PowerShell command timed out after {timeout}s")
            try:
                line = self._line_q.get(timeout=rem)
            except Empty:
                self.close()
                raise TimeoutError(f"MTP PowerShell command timed out after {timeout}s")
            if line is None:
                self.close()
                raise RuntimeError("PowerShell MTP worker exited unexpectedly")
            s = line.rstrip("\r\n")
            if s == marker:
                break
            lines.append(s)
        for l in lines:
            if l.startswith("ERR|"):
                raise RuntimeError(l[4:])
        return lines

    def close(self) -> None:
        if self._proc:
            try:
                if self._proc.poll() is None:
                    self._proc.kill()
                    self._proc.wait(timeout=3)
            except Exception:
                pass
            self._proc = None

    def get_free_kb(self) -> tuple[int, int]:
        lines = self._exec(f"""
$shell = New-Object -ComObject Shell.Application
$phone = $shell.NameSpace(17).Items() | Where-Object {{ $_.Name -like "*{self.phone_match}*" }} | Select-Object -First 1
if (-not $phone) {{ throw "PHONE_NOT_FOUND" }}
$sd = $phone.GetFolder.Items() | Where-Object {{ $_.Name -eq "{self.sd_name}" -and $_.ExtendedProperty("System.Capacity") -gt 0 }} | Select-Object -First 1
if (-not $sd) {{ throw "SD_NOT_FOUND" }}
$free = [int64]$sd.ExtendedProperty("System.FreeSpace")
$cap = [int64]$sd.ExtendedProperty("System.Capacity")
Write-Output "FREE|$free|$cap"
""")
        for l in lines:
            if l.startswith("FREE|"):
                _, free_b, cap_b = l.split("|")
                return int(free_b) // 1024, int(cap_b) // 1024
        raise RuntimeError(f"Unexpected get_free_kb output: {lines}")

    def ensure_music_folders_and_snapshot(self, categories: list[str]) -> tuple[dict[str, int], set[str]]:
        cats_ps = ", ".join(f'"{c}"' for c in categories)
        lines = self._exec(f"""
$shell = New-Object -ComObject Shell.Application
$phone = $shell.NameSpace(17).Items() | Where-Object {{ $_.Name -like "*{self.phone_match}*" }} | Select-Object -First 1
if (-not $phone) {{ throw "PHONE_NOT_FOUND" }}
$sd = $phone.GetFolder.Items() | Where-Object {{ $_.Name -eq "{self.sd_name}" -and $_.ExtendedProperty("System.Capacity") -gt 0 }} | Select-Object -First 1
if (-not $sd) {{ throw "SD_NOT_FOUND" }}
$sdFolder = $sd.GetFolder
$musicItem = $sdFolder.Items() | Where-Object {{ $_.Name -eq "Music" }} | Select-Object -First 1
if (-not $musicItem) {{
    $sdFolder.NewFolder("Music")
    Start-Sleep -Milliseconds 500
    $musicItem = $sdFolder.Items() | Where-Object {{ $_.Name -eq "Music" }} | Select-Object -First 1
}}
$musicFolder = $musicItem.GetFolder
$existing = @($musicFolder.Items() | ForEach-Object {{ $_.Name }})
foreach ($cat in @({cats_ps})) {{
    if ($existing -notcontains $cat) {{
        $musicFolder.NewFolder($cat)
        Start-Sleep -Milliseconds 300
    }}
}}
foreach ($cat in @({cats_ps})) {{
    $c = $musicFolder.Items() | Where-Object {{ $_.Name -eq $cat }} | Select-Object -First 1
    $items = $c.GetFolder.Items()
    Write-Output "COUNT|$cat|$($items.Count)"
    foreach ($it in $items) {{
        Write-Output "ITEM|$($it.Name)"
    }}
}}
""")
        counts = {c: 0 for c in categories}
        stems = set()
        for line in lines:
            if line.startswith("COUNT|"):
                _, cat, cnt = line.split("|", 2)
                counts[cat] = int(cnt)
            elif line.startswith("ITEM|"):
                name = line[5:].strip().lower()
                if name.endswith(".mp3"):
                    name = name[:-4]
                stems.add(name)
        return counts, stems

    def push_and_check_free(self, local_path: Path, category: str, max_free_kb: int) -> tuple[str, int]:
        """Single persistent-PS call: checks free space, pushes file, verifies, returns (status, free_kb_after)."""
        src_str = str(local_path.resolve()).replace("'", "''")
        filename = local_path.name.replace("'", "''")
        stem = local_path.stem.replace("'", "''")
        lines = self._exec(f"""
$shell = New-Object -ComObject Shell.Application
$phone = $shell.NameSpace(17).Items() | Where-Object {{ $_.Name -like "*{self.phone_match}*" }} | Select-Object -First 1
if (-not $phone) {{ throw "PHONE_NOT_FOUND" }}
$sd = $phone.GetFolder.Items() | Where-Object {{ $_.Name -eq "{self.sd_name}" -and $_.ExtendedProperty("System.Capacity") -gt 0 }} | Select-Object -First 1
if (-not $sd) {{ throw "SD_NOT_FOUND" }}
$freeBeforeKb = [int64]([int64]$sd.ExtendedProperty("System.FreeSpace") / 1024)
if ($freeBeforeKb -le {max_free_kb}) {{
    Write-Output "RES|STOP|$freeBeforeKb"
    return
}}
$musicItem = $sd.GetFolder.Items() | Where-Object {{ $_.Name -eq "Music" }} | Select-Object -First 1
$catItem = $musicItem.GetFolder.Items() | Where-Object {{ $_.Name -eq "{category}" }} | Select-Object -First 1
if (-not $catItem) {{ throw "CAT_NOT_FOUND" }}
$destFolder = $catItem.GetFolder
$exists = $destFolder.Items() | Where-Object {{ $_.Name -eq '{filename}' -or $_.Name -eq '{stem}' }} | Select-Object -First 1
if ($exists) {{
    Write-Output "RES|ALREADY_EXISTS|$freeBeforeKb"
    return
}}
$destFolder.CopyHere('{src_str}', 0x0614)
$pushed = $false
for ($i = 0; $i -lt 60; $i++) {{
    Start-Sleep -Milliseconds 200
    $found = $catItem.GetFolder.Items() | Where-Object {{ $_.Name -eq '{filename}' -or $_.Name -eq '{stem}' }} | Select-Object -First 1
    if ($found) {{ $pushed = $true; break }}
}}
if (-not $pushed) {{ throw "PUSH_VERIFY_TIMEOUT" }}
$shell2 = New-Object -ComObject Shell.Application
$phone2 = $shell2.NameSpace(17).Items() | Where-Object {{ $_.Name -like "*{self.phone_match}*" }} | Select-Object -First 1
$sd2 = $phone2.GetFolder.Items() | Where-Object {{ $_.Name -eq "{self.sd_name}" -and $_.ExtendedProperty("System.Capacity") -gt 0 }} | Select-Object -First 1
$freeAfterKb = [int64]([int64]$sd2.ExtendedProperty("System.FreeSpace") / 1024)
Write-Output "RES|PUSHED_OK|$freeAfterKb"
""")
        for l in lines:
            if l.startswith("RES|"):
                _, status, free_kb_str = l.split("|", 2)
                return status, int(free_kb_str)
        raise RuntimeError(f"Unexpected push output: {lines}")


# ==============================================================================
# YT-DLP + FFMPEG PIPELINE
# ==============================================================================
def get_thread_cookie_file() -> str | None:
    if not COOKIE_FILE.exists():
        return None
    cf = getattr(_thread_local, "cookie_file", None)
    if cf and Path(cf).exists():
        return cf
    tid = threading.get_ident()
    dst = TMP_DIR / f"cookies_{tid}.txt"
    shutil.copyfile(COOKIE_FILE, dst)
    _thread_local.cookie_file = str(dst)
    return str(dst)


def base_ydl_opts() -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "sleep_interval_requests": 0.1,
        "socket_timeout": 15,
    }
    cf = get_thread_cookie_file()
    if cf:
        opts["cookiefile"] = cf
    return opts


def load_downloaded_ids() -> None:
    if DOWNLOADED_IDS_FILE.exists():
        with open(DOWNLOADED_IDS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                vid = line.strip()
                if vid:
                    seen_ids.add(vid)


def save_downloaded_id(vid: str) -> None:
    with open(DOWNLOADED_IDS_FILE, "a", encoding="utf-8") as f:
        f.write(vid + "\n")


def is_valid_track(info: dict, is_curated: bool = False) -> tuple[bool, str]:
    vid = info.get("id")
    if not vid:
        return False, "no_id"

    duration = info.get("duration") or 0
    if not (120 <= duration <= 330):
        return False, f"duration={duration}"

    raw_title = info.get("title") or ""
    if "@" in raw_title:
        return False, "at_handle"

    title_lower = raw_title.lower()
    artist_lower = (info.get("artist") or info.get("uploader") or info.get("channel") or "").lower()
    combined = f"{title_lower} {artist_lower}"
    for bad in REJECT_TITLE_WORDS:
        if bad in combined:
            return False, f"rejected={bad}"

    like_count = info.get("like_count")
    view_count = info.get("view_count")
    if like_count is None or view_count is None:
        return False, "missing_stats"
    if view_count < MIN_VIEW_COUNT:
        return False, f"views={view_count}"
    if like_count <= 500:
        return False, f"likes={like_count}"

    if not is_curated:
        ratio = like_count / (view_count + 1)
        if ratio < 0.015 and view_count < 10_000_000:
            return False, f"ratio={ratio:.4f}"

    filename, artist_short, title_short = clean_title_and_artist(info)
    if title_short.startswith("Track_"):
        return False, "non_ascii_title"
    stem = filename[:-4].lower()
    with state_lock:
        if stem in existing_stems or is_duplicate_title(title_short, artist_short):
            return False, "already_on_sd"

    return True, "ok"


def download_and_convert(vid: str, category: str, info: dict) -> Path | None:
    filename, artist, title = clean_title_and_artist(info)
    raw_template = str(TMP_DIR / f"{vid}_raw.%(ext)s")
    mp3_path = TMP_DIR / f"{vid}_{filename}"

    ydl_opts = {
        **base_ydl_opts(),
        "format": "bestaudio[acodec!=iamf]/bestaudio/best",
        "outtmpl": raw_template,
        "noplaylist": True,
        "retries": 4,
        "fragment_retries": 4,
        "concurrent_fragment_downloads": 4,
    }
    if aria2c_path:
        ydl_opts["external_downloader"] = "aria2c"
        ydl_opts["external_downloader_args"] = {"aria2c": ["-s", "8", "-x", "8", "-k", "1M"]}

    url = f"https://www.youtube.com/watch?v={vid}"
    raw_files: list[Path] = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        raw_files = list(TMP_DIR.glob(f"{vid}_raw.*"))
        if not raw_files:
            return None
        raw_file = raw_files[0]

        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-threads", str(FFMPEG_THREADS),
            "-i", str(raw_file),
            "-vn",
            "-map", "0:a:0",
            "-map_metadata", "-1",
            "-c:a", "libmp3lame",
            "-b:a", "128k",
            "-ar", "44100",
            "-ac", "2",
            "-id3v2_version", "3",
            "-metadata", f"title={title}",
            "-metadata", f"artist={artist}",
            str(mp3_path),
        ]
        res = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not mp3_path.exists() or mp3_path.stat().st_size < 10240:
            return None

        worker_out_dir = TMP_DIR / f"out_{vid}"
        worker_out_dir.mkdir(exist_ok=True)
        final_mp3 = worker_out_dir / filename
        mp3_path.replace(final_mp3)
        return final_mp3
    except Exception as exc:
        log(f"[{category}] Error processing {vid}: {exc}")
        return None
    finally:
        for rf in raw_files:
            try:
                if rf.exists():
                    os.remove(rf)
            except OSError:
                pass
        if mp3_path.exists():
            try:
                os.remove(mp3_path)
            except OSError:
                pass


def pick_next_category(cooldowns: dict[str, int] | None = None) -> str:
    with state_lock:
        tot = max(1, total_loaded)
        best_cat = "Instagram_Viral"
        best_deficit = -999.0
        for cat, cfg in CATEGORIES.items():
            if cooldowns and cooldowns.get(cat, 0) > 0:
                continue
            actual = category_counts[cat] / tot if total_loaded > 0 else 0.0
            deficit = cfg["ratio"] - actual
            if deficit > best_deficit:
                best_deficit = deficit
                best_cat = cat
        return best_cat


def fetch_full_info(vid: str) -> dict | None:
    try:
        opts = {**base_ydl_opts(), "ignoreerrors": True, "noplaylist": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
    except Exception:
        return None


def producer_loop(task_queue: Queue) -> None:
    # If > 400 tracks already loaded, curated list was already processed; jump straight to Phase 2
    curated_indices = {
        cat: (len(CATEGORIES[cat]["curated_songs"]) if total_loaded >= 400 else 0)
        for cat in CATEGORIES
    }
    query_indices = {cat: 0 for cat in CATEGORIES}
    cooldowns = {cat: 0 for cat in CATEGORIES}
    ydl_search_opts = {
        **base_ydl_opts(),
        "extract_flat": True,
        "ignoreerrors": True,
    }

    with concurrent.futures.ThreadPoolExecutor(max_workers=META_WORKERS) as meta_pool:
        while not stop_event.is_set():
            try:
                if task_queue.qsize() >= 36:
                    time.sleep(0.5)
                    continue

                # Decrement cooldowns; reset if all categories are cooled down
                for c_k in cooldowns:
                    if cooldowns[c_k] > 0:
                        cooldowns[c_k] -= 1
                if all(v > 0 for v in cooldowns.values()):
                    cooldowns = {cat: 0 for cat in CATEGORIES}

                cat = pick_next_category(cooldowns)
                curated_list = CATEGORIES[cat]["curated_songs"]
                c_idx = curated_indices[cat]

                # Phase 1: Hand-curated top songs first
                if c_idx < len(curated_list):
                    batch_queries = []
                    while curated_indices[cat] < len(curated_list) and len(batch_queries) < 6:
                        q = curated_list[curated_indices[cat]]
                        curated_indices[cat] += 1
                        with state_lock:
                            if is_duplicate_title(q):
                                continue
                        batch_queries.append(q)
                    if not batch_queries:
                        continue

                    def _resolve_curated(q: str):
                        try:
                            with yt_dlp.YoutubeDL(ydl_search_opts) as ydl:
                                res = ydl.extract_info(f"ytsearch3:{q}", download=False)
                            for entry in (res or {}).get("entries") or []:
                                if not entry or not entry.get("id"):
                                    continue
                                vid = entry["id"]
                                with state_lock:
                                    if vid in seen_ids:
                                        continue
                                    seen_ids.add(vid)
                                dur = entry.get("duration")
                                if dur is not None and not (120 <= dur <= 330):
                                    continue
                                info = fetch_full_info(vid)
                                if info:
                                    ok, _ = is_valid_track(info, is_curated=True)
                                    if ok:
                                        return (cat, vid, info)
                        except Exception:
                            pass
                        return None

                    futs = [meta_pool.submit(_resolve_curated, q) for q in batch_queries]
                    for fut in concurrent.futures.as_completed(futs):
                        if stop_event.is_set():
                            break
                        item = fut.result()
                        if item:
                            task_queue.put(item)
                    continue

                # Phase 2: Most-viewed diverse queries (capped batch_size <= 45 so queries stay fast)
                queries = CATEGORIES[cat]["queries"]
                q_idx = query_indices[cat]
                query = queries[q_idx % len(queries)]
                round_num = q_idx // len(queries)
                if round_num > 0:
                    suffixes = ["official video", "romantic hit", "top songs", "lyrical", "best hits"]
                    query = f"{query} {suffixes[round_num % len(suffixes)]}"
                batch_size = min(45, 30 + round_num * 10)
                query_indices[cat] += 1

                try:
                    with yt_dlp.YoutubeDL(ydl_search_opts) as ydl:
                        search_res = ydl.extract_info(f"ytsearch{batch_size}:{query}", download=False)
                    entries = (search_res or {}).get("entries") or []
                except Exception as exc:
                    log(f"[Producer] Search error for '{query}': {exc}")
                    time.sleep(2)
                    continue

                candidate_vids = []
                for entry in entries:
                    if not entry or not entry.get("id"):
                        continue
                    vid = entry["id"]
                    dur = entry.get("duration")
                    if dur is not None and not (120 <= dur <= 330):
                        continue
                    etitle = entry.get("title") or ""
                    elower = etitle.lower()
                    if "@" in etitle or any(bad in elower for bad in REJECT_TITLE_WORDS):
                        continue
                    with state_lock:
                        if vid in seen_ids or is_duplicate_title(etitle):
                            continue
                        seen_ids.add(vid)
                    candidate_vids.append(vid)

                added_in_batch = 0
                futs = [meta_pool.submit(fetch_full_info, vid) for vid in candidate_vids]
                try:
                    for fut in concurrent.futures.as_completed(futs, timeout=60):
                        if stop_event.is_set():
                            break
                        try:
                            info = fut.result(timeout=5)
                        except Exception:
                            continue
                        if not info:
                            continue
                        ok, _ = is_valid_track(info, is_curated=False)
                        if not ok:
                            continue
                        _, artist_short, _ = clean_title_and_artist(info)
                        akey = artist_short.lower()
                        is_label = (
                            akey in LABEL_KEYS
                            or any(k in akey for k in ("series", "music", "records", "movies", "vibes", "lyrics", "tunes", "hits", "tv", "official"))
                        )
                        if not is_label:
                            with state_lock:
                                if artist_counts.get(akey, 0) >= MAX_PER_ARTIST:
                                    continue
                                artist_counts[akey] = artist_counts.get(akey, 0) + 1
                        task_queue.put((cat, info["id"], info))
                        added_in_batch += 1
                except concurrent.futures.TimeoutError:
                    log(f"[Producer] Batch metadata timeout for '{query}', moving to next query.")
                if added_in_batch == 0:
                    cooldowns[cat] = 6
                    log(f"[Producer] {cat} yielded 0 new tracks for '{query}', cooling down {cat} to rotate categories.")
            except Exception as outer_exc:
                log(f"[Producer] Outer loop error (continuing): {outer_exc}")
                time.sleep(2)


def worker_loop(worker_id: int, task_queue: Queue, mtp: MTPStorage | None, stage_budget_kb: int = 0) -> None:
    global total_loaded
    processed_local = 0

    while not stop_event.is_set():
        try:
            cat, vid, info = task_queue.get(timeout=1.5)
        except Empty:
            continue

        mp3_file: Path | None = None
        try:
            if stop_event.is_set():
                continue

            mp3_file = download_and_convert(vid, cat, info)
            if not mp3_file or not mp3_file.exists():
                continue

            if stop_event.is_set():
                continue

            # Local staging mode (when phone is unplugged)
            if mtp is None:
                dest_dir = STAGING_DIR / cat
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest_file = dest_dir / mp3_file.name
                with mtp_lock:
                    if stop_event.is_set():
                        continue
                    cur_staged_kb = sum(
                        p.stat().st_size for p in STAGING_DIR.rglob("*.mp3") if p.is_file()
                    ) // 1024
                    if cur_staged_kb >= stage_budget_kb:
                        log(
                            f"STAGING BUDGET REACHED: {cur_staged_kb / 1024:.2f} MB >= "
                            f"{stage_budget_kb / 1024:.2f} MB. Stopping workers!"
                        )
                        stop_event.set()
                        continue
                    if not dest_file.exists():
                        mp3_file.replace(dest_file)
                        save_downloaded_id(vid)
                        file_kb = dest_file.stat().st_size // 1024
                        new_staged_mb = (cur_staged_kb + file_kb) / 1024.0
                        with state_lock:
                            register_existing_name(dest_file.stem)
                            category_counts[cat] += 1
                            total_loaded += 1
                            cur_total = total_loaded
                        log(
                            f"[W{worker_id}] #{cur_total} | {cat:<15} | {dest_file.name:<58} | "
                            f"128k CBR | STAGED_OK | Staged: {new_staged_mb:.2f} / {stage_budget_kb / 1024:.2f} MB"
                        )
                        if cur_staged_kb + file_kb >= stage_budget_kb:
                            log("STAGING TARGET COMPLETE. Stopping workers!")
                            stop_event.set()
                processed_local += 1
                if processed_local % 10 == 0:
                    gc.collect()
                continue

            with mtp_lock:
                if stop_event.is_set():
                    continue
                status = None
                free_kb_after = 0
                for attempt in range(3):
                    try:
                        status, free_kb_after = mtp.push_and_check_free(mp3_file, cat, TARGET_MAX_FREE_KB)
                        break
                    except Exception as mtp_exc:
                        log(f"[W{worker_id}] MTP retry {attempt + 1}/3: {mtp_exc}")
                        mtp.close()
                        time.sleep(2)
                if status is None:
                    raise RuntimeError("MTP failed after 3 retries")
                free_mb_after = free_kb_after / 1024.0
                if status == "STOP":
                    log(
                        f"TERMINATION TRIGGERED: SD card free space is {free_mb_after:.2f} MB "
                        f"({free_kb_after} KB <= {TARGET_MAX_FREE_KB} KB). Stopping workers!"
                    )
                    stop_event.set()
                    continue

                save_downloaded_id(vid)
                with state_lock:
                    register_existing_name(mp3_file.stem)
                    if status == "PUSHED_OK":
                        category_counts[cat] += 1
                        total_loaded += 1
                    cur_total = total_loaded

                log(
                    f"[W{worker_id}] #{cur_total} | {cat:<15} | {mp3_file.name:<58} | "
                    f"128k CBR | {status} | Free: {free_mb_after:.2f} MB"
                )

                if free_kb_after <= TARGET_MAX_FREE_KB:
                    log(
                        f"TERMINATION TRIGGERED: SD card free space reached {free_mb_after:.2f} MB "
                        f"(target 10-20 MB). Stopping workers!"
                    )
                    stop_event.set()

            processed_local += 1
            if processed_local % 10 == 0:
                gc.collect()
        except Exception as exc:
            log(f"[W{worker_id}] Worker error: {exc}")
        finally:
            if mp3_file and mp3_file.exists():
                try:
                    os.remove(mp3_file)
                except OSError:
                    pass
                try:
                    mp3_file.parent.rmdir()
                except OSError:
                    pass
            task_queue.task_done()


def cleanup_tmp() -> None:
    if TMP_DIR.exists():
        for p in TMP_DIR.rglob("*"):
            if p.is_file():
                try:
                    os.remove(p)
                except OSError:
                    pass
        for p in sorted(TMP_DIR.rglob("*"), reverse=True):
            if p.is_dir():
                try:
                    p.rmdir()
                except OSError:
                    pass


def refresh_cookies(firefox_profile: str = "") -> None:
    if not firefox_profile:
        return
    try:
        import http.cookiejar as cj
        from yt_dlp.cookies import extract_cookies_from_browser
        raw_jar = extract_cookies_from_browser("firefox", firefox_profile)
        yt_jar = cj.MozillaCookieJar(str(COOKIE_FILE))
        for c in raw_jar:
            dom = (c.domain or "").lower()
            if ("youtube.com" in dom or "google.com" in dom) and "\x00" not in (c.name + c.value):
                yt_jar.set_cookie(c)
        yt_jar.save(ignore_discard=True, ignore_expires=True)
    except Exception as exc:
        log(f"Cookie refresh warning (using existing cookies.txt): {exc}")


def run_stage_local(budget_mb: int) -> int:
    global total_loaded
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    for cat in CATEGORIES:
        (STAGING_DIR / cat).mkdir(parents=True, exist_ok=True)

    # Seed from SD card snapshot so nothing already on SD is re-downloaded
    if SD_SNAPSHOT_FILE.exists():
        for line in SD_SNAPSHOT_FILE.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s:
                register_existing_name(s)

    # Seed category counts from existing SD state (134 songs) + anything already in staging
    sd_seed = {"Instagram_Viral": 51, "Haryanvi": 25, "Punjabi": 18, "Rajasthani": 18, "Bollywood_Retro": 22}
    for cat, cnt in sd_seed.items():
        category_counts[cat] = cnt
    staged_bytes = 0
    for cat in CATEGORIES:
        for p in (STAGING_DIR / cat).glob("*.mp3"):
            register_existing_name(p.stem)
            category_counts[cat] += 1
            staged_bytes += p.stat().st_size
    total_loaded = sum(category_counts.values())

    budget_kb = budget_mb * 1024
    log(
        f"LOCAL STAGING MODE: Target={budget_mb} MB | Already Staged={staged_bytes / (1024*1024):.2f} MB | "
        f"Seeded Titles={len(existing_raw_names)} | Workers={MAX_WORKERS}"
    )
    if staged_bytes // 1024 >= budget_kb:
        log("Staging budget already reached.")
        return 0

    task_queue: Queue = Queue(maxsize=72)
    producer = threading.Thread(target=producer_loop, args=(task_queue,), daemon=True)
    producer.start()

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [
                executor.submit(worker_loop, i + 1, task_queue, None, budget_kb)
                for i in range(MAX_WORKERS)
            ]
            while not stop_event.is_set():
                time.sleep(1.0)
            for f in futures:
                f.result(timeout=60)
    except KeyboardInterrupt:
        log("Interrupted by user. Stopping local staging...")
        stop_event.set()
    finally:
        cleanup_tmp()
        gc.collect()

    final_staged = sum(p.stat().st_size for p in STAGING_DIR.rglob("*.mp3") if p.is_file())
    log(f"LOCAL STAGING SUMMARY: Total Staged={final_staged / (1024*1024):.2f} MB across {sum(1 for _ in STAGING_DIR.rglob('*.mp3'))} files")
    return 0


def run_flush_staged(mtp: MTPStorage | None = None) -> bool:
    """Cut-paste all staged files onto SD card via MTP. Returns True if SD card target (<=20MB) was reached."""
    own_mtp = mtp is None
    if own_mtp:
        mtp = MTPStorage()
    try:
        assert mtp is not None
        free_kb, cap_kb = mtp.get_free_kb()
        staged_files = list(STAGING_DIR.rglob("*.mp3")) if STAGING_DIR.exists() else []
        if not staged_files:
            return free_kb <= TARGET_MAX_FREE_KB
        log(f"FLUSHING {len(staged_files)} STAGED FILES: SD Free={free_kb / 1024:.2f} MB / {cap_kb / 1024:.2f} MB")
        mtp.ensure_music_folders_and_snapshot(list(CATEGORIES.keys()))
        moved = 0
        for cat in CATEGORIES:
            cat_dir = STAGING_DIR / cat
            if not cat_dir.exists():
                continue
            for mp3_file in sorted(cat_dir.glob("*.mp3")):
                status = None
                free_after_kb = 0
                for attempt in range(3):
                    try:
                        status, free_after_kb = mtp.push_and_check_free(mp3_file, cat, TARGET_MAX_FREE_KB)
                        break
                    except Exception as exc:
                        log(f"[FLUSH] MTP retry {attempt + 1}/3: {exc}")
                        mtp.close()
                        time.sleep(2)
                if status is None:
                    continue
                free_after_mb = free_after_kb / 1024.0
                if status == "STOP":
                    log(f"FLUSH TERMINATED: SD Free={free_after_mb:.2f} MB (<= 20 MB target).")
                    return True
                os.remove(mp3_file)
                moved += 1
                if moved % 10 == 0 or moved == 1:
                    log(f"[FLUSH] #{moved}/{len(staged_files)} | {cat:<15} | {mp3_file.name:<48} | {status} | Free: {free_after_mb:.2f} MB")
                if free_after_kb <= TARGET_MAX_FREE_KB:
                    log(f"FLUSH COMPLETE: SD Free={free_after_mb:.2f} MB (target 10-20 MB reached!).")
                    return True
        log(f"FLUSH FINISHED: Cut-pasted {moved} staged files onto SD card.")
        return False
    finally:
        if own_mtp and mtp is not None:
            mtp.close()


def load_preset_config(config_path: str) -> None:
    global CATEGORIES, category_counts, MIN_VIEW_COUNT, TARGET_MAX_FREE_KB, MAX_PER_ARTIST
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if "categories" in cfg and isinstance(cfg["categories"], dict):
        CATEGORIES = cfg["categories"]
        category_counts = {cat: 0 for cat in CATEGORIES}
    if "min_view_count" in cfg:
        MIN_VIEW_COUNT = int(cfg["min_view_count"])
    if "target_max_free_mb" in cfg:
        TARGET_MAX_FREE_KB = int(cfg["target_max_free_mb"]) * 1024
    if "max_per_artist" in cfg:
        MAX_PER_ARTIST = int(cfg["max_per_artist"])


def main() -> int:
    global total_loaded, COOKIE_FILE, TARGET_MAX_FREE_KB
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=str, default="", help="Optional JSON preset config (e.g. presets/global_pop.json)")
    parser.add_argument("--stop-free-mb", type=int, default=0, help="Override stop threshold in MB (default: 20)")
    parser.add_argument("--stage-local", action="store_true", help="Download & convert to local staging folder without MTP")
    parser.add_argument("--budget-mb", type=int, default=3311, help="Max MB to stage locally")
    parser.add_argument("--flush-staged", action="store_true", help="Cut-paste staged MP3s onto SD card via MTP")
    parser.add_argument("--phone", type=str, default=PHONE_NAME_MATCH, help="Phone MTP name substring in This PC")
    parser.add_argument("--firefox-profile", type=str, default="", help="Optional Firefox profile folder for YouTube cookies")
    parser.add_argument("--cookies", type=str, default="", help="Optional path to Netscape cookies.txt")
    args = parser.parse_args()

    if args.config:
        load_preset_config(args.config)
    if args.stop_free_mb > 0:
        TARGET_MAX_FREE_KB = args.stop_free_mb * 1024

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    if args.cookies:
        COOKIE_FILE = Path(args.cookies)
    refresh_cookies(args.firefox_profile)
    load_downloaded_ids()
    log(f"Loaded {len(seen_ids)} existing IDs from {DOWNLOADED_IDS_FILE.name}")
    log(f"Categories: {list(CATEGORIES.keys())} | Cookies active: {COOKIE_FILE.exists()} | Workers: {MAX_WORKERS}")

    if args.stage_local:
        return run_stage_local(args.budget_mb)
    if args.flush_staged:
        run_flush_staged(MTPStorage(args.phone))
        return 0

    mtp = MTPStorage(args.phone)
    try:
        # Flush any locally staged files first before continuing direct 6-worker packing
        if run_flush_staged(mtp):
            return 0

        free_kb, cap_kb = mtp.get_free_kb()
        log(
            f"SD Card detected via MTP: Capacity={cap_kb / 1024:.2f} MB, "
            f"Free={free_kb / 1024:.2f} MB ({free_kb} KB)"
        )

        if free_kb <= TARGET_MAX_FREE_KB:
            log("SD card is already at or below 20 MB free space. Nothing to do.")
            return 0

        existing_counts, stems = mtp.ensure_music_folders_and_snapshot(list(CATEGORIES.keys()))
        with state_lock:
            for cat, cnt in existing_counts.items():
                category_counts[cat] = cnt
            total_loaded = sum(existing_counts.values())
            for s in stems:
                register_existing_name(s)
        log(f"Existing SD card snapshot ({total_loaded} total): {existing_counts}")

        task_queue: Queue = Queue(maxsize=72)
        producer = threading.Thread(target=producer_loop, args=(task_queue,), daemon=True)
        producer.start()

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = [
                    executor.submit(worker_loop, i + 1, task_queue, mtp)
                    for i in range(MAX_WORKERS)
                ]
                while not stop_event.is_set():
                    time.sleep(1.0)
                for f in futures:
                    f.result(timeout=60)
        except KeyboardInterrupt:
            log("Interrupted by user. Stopping cleanly...")
            stop_event.set()
        finally:
            cleanup_tmp()
            gc.collect()

        final_free_kb, final_cap_kb = mtp.get_free_kb()
        log("=" * 72)
        log("FINAL SUMMARY")
        log(f"Total songs on SD card: {total_loaded}")
        for cat, cnt in category_counts.items():
            pct = (cnt / total_loaded * 100) if total_loaded else 0.0
            log(f"  - {cat:<16}: {cnt:>4} songs ({pct:.1f}%)")
        log(
            f"SD Card Remaining Space: {final_free_kb / 1024:.2f} MB "
            f"({final_free_kb} KB / {final_cap_kb} KB)"
        )
        log("=" * 72)
    finally:
        mtp.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

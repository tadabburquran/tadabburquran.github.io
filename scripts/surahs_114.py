"""Canonical 114-Surah lookup and Malay/Indonesian/Arabic spelling normalizer."""

import re
import unicodedata

# (number, canonical_name, aliases, strict_context_only)
# strict_context_only=True means the alias is short/ambiguous (e.g., "Sad", "Qaf", "Hud", "Nuh", "Taha")
# and MUST appear near "surah/surat/tafsir/tadabbur/tadabur".
SURAHS = [
    (1, "Al-Fatihah", ["al-fatihah", "alfatihah", "al fatihah", "fatihah", "al-fatehah", "fatehah"], False),
    (2, "Al-Baqarah", ["al-baqarah", "albaqarah", "al baqarah", "baqarah", "al-baqoroh", "baqoroh"], False),
    (3, "Ali 'Imran", ["ali imran", "ali 'imran", "al-imran", "alimran", "aali imran", "ali-imran"], False),
    (4, "An-Nisa'", ["an-nisa", "annisa", "an nisa", "al-nisa"], False),
    (5, "Al-Ma'idah", ["al-maidah", "almaidah", "al maidah", "al-ma'idah", "maidah"], False),
    (6, "Al-An'am", ["al-an'am", "al-anam", "alanam", "al anam", "al an'am"], False),
    (7, "Al-A'raf", ["al-a'raf", "al-araf", "alaraf", "al araf", "al a'raf"], False),
    (8, "Al-Anfal", ["al-anfal", "alanfal", "al anfal", "anfal"], False),
    (9, "At-Taubah", ["at-taubah", "attaubah", "at taubah", "at-tawbah", "tawbah", "baraah"], False),
    (10, "Yunus", ["yunus"], True),
    (11, "Hud", ["hud", "huud"], True),
    (12, "Yusuf", ["yusuf", "yusof"], True),
    (13, "Ar-Ra'd", ["ar-ra'd", "ar-rad", "arrad", "ar rad", "ar-ra'du", "ar ra'du"], False),
    (14, "Ibrahim", ["ibrahim", "ibrohim"], True),
    (15, "Al-Hijr", ["al-hijr", "alhijr", "al hijr"], False),
    (16, "An-Nahl", ["an-nahl", "annahl", "an nahl", "an-nahlu"], False),
    (17, "Al-Isra'", ["al-isra", "alisra", "al isra", "bani israil"], False),
    (18, "Al-Kahfi", ["al-kahfi", "alkahfi", "al kahfi", "al-kahf", "alkahf", "al kahf", "kahfi"], False),
    (19, "Maryam", ["maryam", "mariam"], True),
    (20, "Taha", ["taha", "toha", "thaha", "ta-ha", "tha-ha"], True),
    (21, "Al-Anbiya'", ["al-anbiya", "alanbiya", "al anbiya", "anbiya"], False),
    (22, "Al-Hajj", ["al-hajj", "alhajj", "al hajj", "al-haj"], True),
    (23, "Al-Mu'minun", ["al-mu'minun", "al-muminun", "almuminun", "al mukminun", "al-mukminun", "mukminun"], False),
    (24, "An-Nur", ["an-nur", "annur", "an nur", "an-nuur"], True),
    (25, "Al-Furqan", ["al-furqan", "alfurqan", "al furqan", "al-furqon", "furqan"], False),
    (26, "Asy-Syu'ara'", ["asy-syu'ara", "asy-syuara", "as-syuara", "ash-shu'ara", "syuara", "syu'ara"], False),
    (27, "An-Naml", ["an-naml", "annaml", "an naml", "an-namlu"], False),
    (28, "Al-Qasas", ["al-qasas", "alqasas", "al qasas", "al-qashash", "qashash", "qasas"], False),
    (29, "Al-'Ankabut", ["al-ankabut", "alankabut", "al ankabut", "al-'ankabut", "ankabut"], False),
    (30, "Ar-Rum", ["ar-rum", "arrum", "ar rum", "ar-ruum"], True),
    (31, "Luqman", ["luqman", "lukman"], True),
    (32, "As-Sajdah", ["as-sajdah", "assajdah", "as sajdah", "sajdah"], False),
    (33, "Al-Ahzab", ["al-ahzab", "alahzab", "al ahzab", "ahzab"], False),
    (34, "Saba'", ["saba'", "saba"], True),
    (35, "Fatir", ["fatir", "fathir", "faatir"], True),
    (36, "Yasin", ["yasin", "yaasin", "yaasiin", "ya-sin", "ya sin", "yaseen"], False),
    (37, "As-Saffat", ["as-saffat", "assaffat", "as-shaffat", "ash-shaffat", "saffat", "shaffat"], False),
    (38, "Sad", ["sad", "shad", "shaad"], True),
    (39, "Az-Zumar", ["az-zumar", "azzumar", "az zumar", "zumar"], False),
    (40, "Ghafir", ["ghafir", "ghofir", "al-mu'min", "al-mukmin"], False),
    (41, "Fussilat", ["fussilat", "fushshilat", "fusilat", "ha mim as-sajdah"], False),
    (42, "Asy-Syura", ["asy-syura", "as-syura", "ash-shura", "syura"], True),
    (43, "Az-Zukhruf", ["az-zukhruf", "azzukhruf", "az zukhruf", "zukhruf"], False),
    (44, "Ad-Dukhan", ["ad-dukhan", "addukhan", "ad dukhan", "ad-dukhon", "dukhan"], False),
    (45, "Al-Jasiyah", ["al-jasiyah", "al-jatsiyah", "al-jathiyah", "jatsiyah", "jasiyah"], False),
    (46, "Al-Ahqaf", ["al-ahqaf", "alahqaf", "al ahqaf", "al-ahqof", "ahqaf"], False),
    (47, "Muhammad", ["muhammad"], True),
    (48, "Al-Fath", ["al-fath", "alfath", "al fath", "al-fathu"], True),
    (49, "Al-Hujurat", ["al-hujurat", "alhujurat", "al hujurat", "al-hujurot", "hujurat"], False),
    (50, "Qaf", ["qaf", "qaaf", "qof"], True),
    (51, "Az-Zariyat", ["az-zariyat", "adz-dzariyat", "az-dzariyat", "dzariyat", "zariyat"], False),
    (52, "At-Tur", ["at-tur", "ath-thur", "at-thur", "at tur", "ath thur"], True),
    (53, "An-Najm", ["an-najm", "annajm", "an najm", "an-najmu"], False),
    (54, "Al-Qamar", ["al-qamar", "alqamar", "al qamar", "al-qomar", "qamar"], False),
    (55, "Ar-Rahman", ["ar-rahman", "arrahman", "ar rahman", "ar-rohman"], False),
    (56, "Al-Waqi'ah", ["al-waqi'ah", "al-waqiah", "alwaqiah", "al waqiah", "waqiah", "waqi'ah"], False),
    (57, "Al-Hadid", ["al-hadid", "alhadid", "al hadid", "hadid"], False),
    (58, "Al-Mujadilah", ["al-mujadilah", "al-mujadalah", "mujadilah", "mujadalah"], False),
    (59, "Al-Hasyr", ["al-hasyr", "alhasyr", "al hasyr", "al-hashr", "hasyr"], False),
    (60, "Al-Mumtahanah", ["al-mumtahanah", "mumtahanah"], False),
    (61, "As-Saff", ["as-saff", "ash-shaff", "as-shaf", "ash-shaf", "as saff", "ash shaff"], True),
    (62, "Al-Jumu'ah", ["al-jumu'ah", "al-jumuah", "al-jumaah", "al-jumaat", "jumuah"], True),
    (63, "Al-Munafiqun", ["al-munafiqun", "almunafiqun", "al munafiqun", "munafiqun"], False),
    (64, "At-Taghabun", ["at-taghabun", "attaghabun", "at taghabun", "taghabun", "at-taghobun"], False),
    (65, "At-Talaq", ["at-talaq", "ath-thalaq", "at-thalaq", "at talaq", "ath thalaq"], True),
    (66, "At-Tahrim", ["at-tahrim", "attahrim", "at tahrim", "tahrim"], False),
    (67, "Al-Mulk", ["al-mulk", "almulk", "al mulk", "tabarak"], False),
    (68, "Al-Qalam", ["al-qalam", "alqalam", "al qalam", "al-qolam", "qalam"], False),
    (69, "Al-Haqqah", ["al-haqqah", "alhaqqah", "al haqqah", "al-haqqoh", "haqqah"], False),
    (70, "Al-Ma'arij", ["al-ma'arij", "al-maarij", "almaarij", "al maarij", "ma'arij", "maarij"], False),
    (71, "Nuh", ["nuh", "nuuh"], True),
    (72, "Al-Jinn", ["al-jinn", "al-jin", "aljin", "al jin", "al jinn"], True),
    (73, "Al-Muzzammil", ["al-muzzammil", "al-muzammil", "muzzammil", "muzammil"], False),
    (74, "Al-Muddassir", ["al-muddassir", "al-muddatstsir", "al-mudassir", "muddassir", "muddatstsir", "mudassir"], False),
    (75, "Al-Qiyamah", ["al-qiyamah", "alqiyamah", "al qiyamah", "al-qiamah", "qiyamah"], False),
    (76, "Al-Insan", ["al-insan", "alinsan", "al insan", "ad-dahr"], False),
    (77, "Al-Mursalat", ["al-mursalat", "almursalat", "al mursalat", "mursalat"], False),
    (78, "An-Naba'", ["an-naba", "annaba", "an naba", "an-naba'"], False),
    (79, "An-Nazi'at", ["an-nazi'at", "an-naziat", "annaziat", "an naziat", "naziat", "nazi'at"], False),
    (80, "'Abasa", ["'abasa", "abasa"], False),
    (81, "At-Takwir", ["at-takwir", "attakwir", "at takwir", "takwir"], False),
    (82, "Al-Infitar", ["al-infitar", "al-infithar", "infitar", "infithar"], False),
    (83, "Al-Mutaffifin", ["al-mutaffifin", "al-muthaffifin", "mutaffifin", "muthaffifin"], False),
    (84, "Al-Insyiqaq", ["al-insyiqaq", "al-insyiqoq", "al-inshiqaq", "insyiqaq"], False),
    (85, "Al-Buruj", ["al-buruj", "alburuj", "al buruj", "buruj"], False),
    (86, "At-Tariq", ["at-tariq", "ath-thariq", "at-thariq", "at-thoriq", "thariq", "tariq"], True),
    (87, "Al-A'la", ["al-a'la", "al-ala", "al a'la", "al ala"], True),
    (88, "Al-Ghasyiyah", ["al-ghasyiyah", "al-ghashiyah", "ghasyiyah", "al-ghosyiyah"], False),
    (89, "Al-Fajr", ["al-fajr", "alfajr", "al fajr", "al-fajri"], False),
    (90, "Al-Balad", ["al-balad", "albalad", "al balad"], False),
    (91, "Asy-Syams", ["asy-syams", "as-syams", "ash-shams", "syams"], False),
    (92, "Al-Lail", ["al-lail", "allail", "al lail", "al-layl"], False),
    (93, "Ad-Duha", ["ad-duha", "adh-dhuha", "ad-dhuha", "ad duha", "adh dhuha"], True),
    (94, "Asy-Syarh", ["asy-syarh", "as-syarh", "al-insyirah", "al-inshirah", "insyirah", "alam nasyrah"], False),
    (95, "At-Tin", ["at-tin", "attin", "at tin", "at-tiin"], True),
    (96, "Al-'Alaq", ["al-'alaq", "al-alaq", "alalaq", "al alaq", "alaq"], False),
    (97, "Al-Qadr", ["al-qadr", "alqadr", "al qadr", "al-qadar"], True),
    (98, "Al-Bayyinah", ["al-bayyinah", "albayyinah", "al bayyinah", "bayyinah"], False),
    (99, "Az-Zalzalah", ["az-zalzalah", "azzalzalah", "az zalzalah", "zalzalah", "al-zilzal"], False),
    (100, "Al-'Adiyat", ["al-'adiyat", "al-adiyat", "aladiyat", "al adiyat", "adiyat"], False),
    (101, "Al-Qari'ah", ["al-qari'ah", "al-qariah", "alqariah", "al qariah", "al-qori'ah", "qariah"], False),
    (102, "At-Takasur", ["at-takasur", "at-takatsur", "attakatsur", "takasur", "takatsur"], False),
    (103, "Al-'Asr", ["al-'asr", "al-asr", "alasr", "al asr", "al-'ashr", "al-ashr", "al ashr"], True),
    (104, "Al-Humazah", ["al-humazah", "alhumazah", "al humazah", "humazah"], False),
    (105, "Al-Fil", ["al-fil", "alfil", "al fil", "al-fiil"], True),
    (106, "Quraisy", ["quraisy", "quraish", "quraysh"], True),
    (107, "Al-Ma'un", ["al-ma'un", "al-maun", "almaun", "al maun", "ma'un", "maun"], False),
    (108, "Al-Kausar", ["al-kausar", "al-kautsar", "alkautsar", "al kautsar", "kautsar", "al-kawthar"], False),
    (109, "Al-Kafirun", ["al-kafirun", "alkafirun", "al kafirun", "kafirun"], False),
    (110, "An-Nasr", ["an-nasr", "annasr", "an nasr", "an-nashr", "an nashr"], False),
    (111, "Al-Masad", ["al-masad", "almasad", "al masad", "al-lahab", "allahab", "al lahab"], False),
    (112, "Al-Ikhlas", ["al-ikhlas", "alikhlas", "al ikhlas", "al-ikhlash", "al ikhlash"], False),
    (113, "Al-Falaq", ["al-falaq", "alfalaq", "al falaq", "falaq"], False),
    (114, "An-Nas", ["an-nas", "annas", "an nas", "an-naas"], True),
]

SURAH_BY_NUM = {num: name for num, name, _, _ in SURAHS}

TADABBUR_KEYWORDS_RE = re.compile(
    r"\b(tadabbur|tadabur|tafsir|tafseer|surah|surat|kupasan\s+surah|bedah\s+surah|kajian\s+surat|juz\s*\d+|juzuk\s*\d+|juz\s+amma)\b",
    re.IGNORECASE,
)

SURAH_PREFIX_RE = re.compile(
    r"\b(surah|surat|tafsir|tafseer|tadabbur|tadabur)\s+",
    re.IGNORECASE,
)

# Negative keywords for non-tadabbur videos when no strong tadabbur/tafsir word is present
NON_TADABBUR_RE = re.compile(
    r"\b(soal\s+jawab|tanya\s+jawab|fiqh|fiqih|fekah|sirah|siroh|hadis|hadits|shahih\s+bukhari|sahih\s+bukhari|riyadhus\s+shalihin|bulughul\s+maram|kitab\s+tauhid|arbain|syarah\s+kitab|khutbah\s+jumaat|khutbah\s+jumat)\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", text)
    t = t.replace("’", "'").replace("‘", "'").replace("`", "'")
    return t.lower()


def is_tadabbur_context(text: str) -> bool:
    norm = normalize_text(text)
    if TADABBUR_KEYWORDS_RE.search(norm):
        return True
    return False


def detect_surahs(text: str) -> list[int]:
    """Return sorted list of canonical Surah numbers (1..114) mentioned in text."""
    norm = normalize_text(text)
    has_prefix = bool(SURAH_PREFIX_RE.search(norm))
    has_non_tadabbur = bool(NON_TADABBUR_RE.search(norm))
    found = []

    for num, _name, aliases, strict_only in SURAHS:
        matched = False
        for alias in aliases:
            escaped = re.escape(alias)
            if strict_only:
                # Must appear right after surah/surat/tafsir/tadabbur (or AAM YYYY series prefix)
                pat = rf"\b(surah|surat|tafsir|tafseer|tadabbur|tadabur|aam\s+\d{{4}})\s+(?:surah\s+|surat\s+)?{escaped}\b"
                if re.search(pat, norm):
                    matched = True
                    break
            else:
                pat = rf"(?<![a-z]){escaped}(?![a-z])"
                if re.search(pat, norm):
                    # If the title is clearly a fiqh/hadith lecture without surah/tafsir/tadabbur prefix, skip
                    if has_non_tadabbur and not has_prefix:
                        continue
                    matched = True
                    break
        if matched:
            found.append(num)

    return sorted(set(found))

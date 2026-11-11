"""Hindi and Hinglish to English translation and normalization engine.
Detects Hindi (Devanagari), Hinglish (Latin transliteration), and English commands,
translating them into clear, structured English instructions for AI reasoning
while preserving named entities, application names, quoted text, and user intent.
Also ensures model responses are strictly formatted in English.
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class TranslationResult:
    original_text: str
    translated_text: str
    detected_language: str  # "hi" (Devanagari), "hinglish" (Latin Hindi), "en" (English)
    is_translated: bool


# Common Devanagari Hindi phrases and words mapped to English equivalents (ordered by specificity)
DEVANAGARI_PHRASE_MAP = [
    # Full compound entities & apps first
    (r"वीएलसी\s+मीडिया\s+प्लेयर", "VLC media player"),
    (r"गूगल\s+क्रोम", "Google Chrome"),
    (r"व्हाट्सएप\s+वेब|व्हाट्सऐप\s+वेब", "WhatsApp Web"),
    (r"व्हाट्सएप|व्हाट्सऐप|वाट्सएप|वाट्सऐप", "WhatsApp"),
    (r"यूट्यूब", "YouTube"),
    (r"स्पॉटिफ़ाई|स्पॉटिफाई", "Spotify"),
    (r"टेलीग्राम", "Telegram"),
    (r"फाइल\s+मैनेजर|फ़ाइल\s+मैनेजर", "File Explorer"),
    (r"टास्क\s+मैनेजर", "Task Manager"),
    (r"मीडिया\s+प्लेयर", "media player"),
    (r"प्लेयर", "player"),
    (r"स्क्रीनशॉट", "screenshot"),

    # Common spoken spelling / phonetic transliterations
    (r"घर\s+(?:ग\s+ह\s+ए\s+आर|जी\s+एच\s+ए\s+आर)", '"ghar"'),
    (r"ग\s+ह\s+ए\s+आर|जी\s+एच\s+ए\s+आर", '"ghar"'),
    (r"(?<![\u0900-\u097F])घर(?![\u0900-\u097F])", '"ghar"'),

    # Polite prefixes & requests
    (r"मैं\s+चाहता\s+हूँ\s+कि\s+तुम\s+मेरे\s+लिए", "Please"),
    (r"मैं\s+चाहता\s+हूं\s+कि\s+तुम\s+मेरे\s+लिए", "Please"),
    (r"मैं\s+चाहती\s+हूँ\s+कि\s+तुम\s+मेरे\s+लिए", "Please"),
    (r"मैं\s+चाहती\s+हूं\s+कि\s+तुम\s+मेरे\s+लिए", "Please"),
    (r"मैं\s+चाहता\s+हूँ|मैं\s+चाहता\s+हूं", "I want to"),
    (r"मैं\s+चाहती\s+हूँ|मैं\s+चाहती\s+हूं", "I want to"),
    (r"आई\s+वांट\s+यू\s+टू", "I want you to"),
    (r"कृपया\s+मेरे\s+लिए", "Please"),
    (r"कृपया", "Please"),
    (r"मेरे\s+लिए", "for me"),
    (r"कर\s+सकते\s+हो", "can you"),
    (r"कर\s+दीजिए|कर\s+दीजिये", ""),
    (r"कर\s+दो|करो|कीजिए|कीजिये", ""),

    # Transliterated English words in Devanagari
    (r"ओपन", "open"),
    (r"क्लोज", "close"),
    (r"सर्च", "search"),
    (r"फॉर", "for"),
    (r"टाइप", "type"),
    (r"क्लिक", "click"),
    (r"डाउनलोड", "download"),
    (r"प्ले", "play"),
    (r"रन", "run"),
    (r"स्टार्ट", "start"),
    (r"स्टॉप", "stop"),
    (r"सेंड|भेजो|भेजें|भेजिए", "send"),
    (r"मैसेज|मेसेज|संदेश", "message"),
    (r"हेलो|हैलो|नमस्ते", "Hello"),
    (r"एंड", "and"),
    (r"देन|फिर", "then"),
    (r"इंग्लिश|अंग्रेजी|अंग्रेज़ी", "English"),
    (r"हिंदी|हिन्दी", "Hindi"),
    (r"वीएलसी", "VLC"),
    (r"नोटपैड", "Notepad"),
    (r"कैलकुलेटर", "Calculator"),
    (r"क्रोम", "Chrome"),
    (r"एज", "Edge"),
    (r"ब्राउज़र|ब्राउजर", "browser"),
    (r"सेटिंग्स|सेटिंग", "Settings"),
    (r"विंडोज|विंडो", "Windows"),
    (r"डेस्कटॉप", "desktop"),
    (r"एप|ऐप|एप्लीकेशन", "app"),

    # Native Hindi Action Verbs & Phrases
    (r"खोल\s+दो|खोलो|खोलें|खोलिए|खोलिये", "open"),
    (r"बंद\s+कर\s+दो|बंद\s+करो|बंद\s+करें|बंद\s+कीजिए", "close"),
    (r"चालू\s+कर\s+दो|चालू\s+करो|चालू\s+करें|चालू", "launch"),
    (r"शुरू\s+कर\s+दो|शुरू\s+करो|शुरू\s+करें|शुरू", "start"),
    (r"चला\s+दो|चलाओ|चलाएं", "run"),
    (r"ढूंढो|ढूंढ\s+दो|खोजो|खोजें", "search"),
    (r"लिख\s+दो|लिखो|लिखें", "type"),
    (r"दिखा\s+दो|दिखाओ|दिखाइए", "show"),
    (r"हटा\s+दो|हटाओ|हटाएं", "remove"),
    (r"दबाओ|दबाएं|दबाइए", "press"),
    (r"सुनाओ|सुनाएं", "tell"),
    (r"बना\s+दो|बनाओ|बनाएं", "create"),
    (r"ले\s+लो|लो|लीजिए", "take"),

    # Particles and prepositions with strict Devanagari character lookaround
    (r"(?<![\u0900-\u097F])में(?![\u0900-\u097F])", "in"),
    (r"(?<![\u0900-\u097F])इन(?![\u0900-\u097F])", "in"),
    (r"(?<![\u0900-\u097F])पर(?![\u0900-\u097F])", "on"),
    (r"(?<![\u0900-\u097F])को(?![\u0900-\u097F])", ""),
    (r"(?<![\u0900-\u097F])से(?![\u0900-\u097F])", "from"),
    (r"(?<![\u0900-\u097F])और(?![\u0900-\u097F])", "and"),
    (r"(?<![\u0900-\u097F])या(?![\u0900-\u097F])", "or"),
    (r"(?<![\u0900-\u097F])(का|की|के)(?![\u0900-\u097F])", "of"),
    (r"(?<![\u0900-\u097F])लो(?![\u0900-\u097F])", "take"),
]

# Common Hinglish (Latin script) patterns (ordered by specificity)
HINGLISH_PATTERNS = [
    # Specific compound actions
    (r"\bscreenshot le lo\b|\bscreenshot lo\b|\bscreenshot khicho\b", "take a screenshot"),
    (r"\bmai(n)? chahta hu(n)? ki tum mere liye\b", "Please"),
    (r"\bmai(n)? chahti hu(n)? ki tum mere liye\b", "Please"),
    (r"\bmai(n)? chahta hu(n)?\b", "I want to"),
    (r"\bmera ek kaam karo\b", "Please:"),
    (r"\bmere liye\b", "for me"),
    (r"\bkripya\b", "Please"),
    
    # Compound verbs
    (r"\bband kar do\b|\bband karo\b|\bband kijiye\b", "close"),
    (r"\bchalu kar do\b|\bchalu karo\b|\bchalu\b", "launch"),
    (r"\bshuru kar do\b|\bshuru karo\b|\bshuru\b", "start"),
    (r"\bkhol do\b|\bkholo\b|\bkholna\b", "open"),
    (r"\bopen kar do\b|\bopen karo\b|\bopen kijiye\b", "open"),
    (r"\bclose kar do\b|\bclose karo\b", "close"),
    (r"\bsearch kar do\b|\bsearch karo\b|\bdhoondho\b|\bkhojo\b", "search"),
    (r"\btype kar do\b|\btype karo\b|\blikh do\b|\blikho\b", "type"),
    (r"\bclick kar do\b|\bclick karo\b", "click"),
    (r"\bcopy kar lo\b|\bcopy karo\b", "copy"),
    (r"\bpaste kar do\b|\bpaste karo\b", "paste"),
    (r"\bchalao\b|\bchala do\b", "run"),
    (r"\bdikhao\b|\bdikha do\b", "show"),
    (r"\bhatao\b|\bhata do\b", "remove"),
    (r"\bdabao\b|\bpress karo\b", "press"),
    (r"\ble lo\b|\blo\b", "take"),
    (r"\bkar do\b|\bkar dena\b|\bkaro\b|\bkijiye\b", ""),
    
    # Prepositions and conjunctions
    (r"\bke andar\b|\bmein\b|\bme\b", "in"),
    (r"\bpar\b|\bpe\b", "on"),
    (r"\bko\b", ""),
    (r"\bse\b", "from"),
    (r"\baur\b", "and"),
    (r"\bya\b", "or"),
    (r"\bka\b|\bki\b|\bke\b", "of"),
]

# Vocabulary tokens indicative of Hinglish
HINGLISH_KEYWORDS = {
    "karo", "khol", "kholo", "band", "chalu", "shuru", "chalao", "likho",
    "dhoondho", "khojo", "dikhao", "batao", "mere", "liye", "chahta",
    "chahti", "hoon", "hain", "hai", "nahi", "karna", "kar", "do",
    "dekh", "sunao", "bhi", "aur", "pe", "mein", "usme", "isme",
    "le", "lo", "kripya", "chahiye",
}


class CommandTranslator:
    """Detects Hindi, Hinglish, and English inputs, translating to English."""

    @staticmethod
    def is_devanagari(text: str) -> bool:
        """Checks if text contains Hindi Devanagari script characters."""
        return bool(re.search(r"[\u0900-\u097F]", text))

    @classmethod
    def is_hinglish(cls, text: str) -> bool:
        """Detects if text is likely Hinglish (Latin script Hindi phrasing)."""
        clean = text.lower().strip()
        # Check against regex patterns
        for pat, _ in HINGLISH_PATTERNS:
            if re.search(pat, clean):
                return True

        words = re.findall(r"\b[a-zA-Z]+\b", clean)
        if not words:
            return False
        hinglish_count = sum(1 for w in words if w in HINGLISH_KEYWORDS)
        return (hinglish_count / len(words)) >= 0.15 or hinglish_count >= 1

    @classmethod
    def detect_language(cls, text: str) -> str:
        """Returns detected language code: 'hi', 'hinglish', or 'en'."""
        if cls.is_devanagari(text):
            return "hi"
        if cls.is_hinglish(text):
            return "hinglish"
        return "en"

    @classmethod
    def translate_to_english(cls, text: str) -> TranslationResult:
        """Translates Hindi or Hinglish command to clean English, preserving entities."""
        if not text or not text.strip():
            return TranslationResult(original_text="", translated_text="", detected_language="en", is_translated=False)

        clean = text.strip()
        lang = cls.detect_language(clean)

        if lang == "en":
            return TranslationResult(original_text=clean, translated_text=clean, detected_language="en", is_translated=False)

        # 1. Translate Devanagari Hindi
        if lang == "hi":
            translated = clean
            for pattern, replacement in DEVANAGARI_PHRASE_MAP:
                translated = re.sub(pattern, replacement, translated, flags=re.IGNORECASE)

            # Clean extra spaces and punctuation
            translated = re.sub(r"\s+", " ", translated).strip()
            
            # Sentence capitalization and formatting
            translated = cls._normalize_english_command(translated)
            return TranslationResult(
                original_text=clean,
                translated_text=translated,
                detected_language="hi",
                is_translated=True
            )

        # 2. Translate Hinglish
        if lang == "hinglish":
            translated = clean
            for pattern, replacement in HINGLISH_PATTERNS:
                translated = re.sub(pattern, replacement, translated, flags=re.IGNORECASE)

            translated = re.sub(r"\s+", " ", translated).strip()
            translated = cls._normalize_english_command(translated)
            return TranslationResult(
                original_text=clean,
                translated_text=translated,
                detected_language="hinglish",
                is_translated=True
            )

        return TranslationResult(original_text=clean, translated_text=clean, detected_language="en", is_translated=False)

    @staticmethod
    def _normalize_english_command(cmd: str) -> str:
        """Cleans and structures an imperative command."""
        # Remove dangling prepositions or empty verbs
        cmd = re.sub(r"\b(ko|ka|ki|ke|bhi|toh)\b", "", cmd, flags=re.IGNORECASE)
        # Fix "Open Please" -> "Please open"
        cmd = re.sub(r"^(Open|Close|Launch|Start|Run|Search|Type|Take)\s+Please\b", r"Please \1", cmd, flags=re.IGNORECASE)
        cmd = re.sub(r"\s+", " ", cmd).strip()
        if not cmd:
            return "Execute requested action"

        # Capitalize first letter
        cmd = cmd[0].upper() + cmd[1:]

        # If it has suffix verbs e.g. "Screenshot take" -> "Take screenshot", "VLC open" -> "Open VLC"
        match_suffix = re.search(r"^(.*?)\s+(open|close|launch|start|search|type|play|run|show|take)$", cmd, re.IGNORECASE)
        if match_suffix:
            target = match_suffix.group(1).strip()
            verb = match_suffix.group(2).capitalize()
            if target.lower().startswith("please"):
                target_clean = re.sub(r"^please\s*", "", target, flags=re.IGNORECASE).strip()
                cmd = f"Please {verb.lower()} {target_clean}"
            else:
                cmd = f"{verb} {target}"

        return cmd

    @classmethod
    def ensure_english_response(cls, response_text: str) -> str:
        """Guards and enforces that model responses are strictly in English."""
        if not response_text or not response_text.strip():
            return response_text

        # If response has Devanagari characters, replace or translate to English confirmation
        if cls.is_devanagari(response_text):
            # Check for common completion messages
            if "खोल" in response_text or "ओपन" in response_text:
                return "I have opened the requested application for you."
            if "बंद" in response_text or "क्लोज" in response_text:
                return "I have closed the window as requested."
            if "पूरा" in response_text or "कर दिया" in response_text:
                return "I have completed the task for you."
            # Fallback for any other Hindi text
            res = cls.translate_to_english(response_text)
            # Remove any residual non-ASCII Hindi characters
            clean_res = re.sub(r"[\u0900-\u097F]+", "", res.translated_text).strip()
            return clean_res if clean_res else "Task completed successfully."

        return response_text

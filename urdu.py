"""
urdu.py - automatic English -> Urdu name conversion for parties, and the
helpers that make Urdu text print correctly in PDFs.

Names are converted word by word: known business words and common given
names come from a dictionary (exact), anything else is transliterated
letter by letter. Machine transliteration can never be perfect for
arbitrary names, so the result is stored on the party (parties.name_ur)
and the user can correct it on the party's edit screen - a stored value is
never overwritten by the automatic conversion.
"""
import os
import re

WORDS = {
    "TEXTILE": "ٹیکسٹائل", "TEXTILES": "ٹیکسٹائل", "TRADERS": "ٹریڈرز", "TRADER": "ٹریڈر", "TRADING": "ٹریڈنگ",
    "ENTERPRISES": "انٹرپرائزز", "ENTERPRISE": "انٹرپرائز", "BROTHERS": "برادرز", "BROS": "برادرز",
    "EXPORT": "ایکسپورٹ", "EXPORTS": "ایکسپورٹس", "IMPORT": "امپورٹ", "IMPORTS": "امپورٹس", "MILLS": "ملز",
    "MILL": "مل", "INDUSTRIES": "انڈسٹریز", "INDUSTRY": "انڈسٹری", "COMPANY": "کمپنی", "CO": "کمپنی",
    "AND": "اینڈ", "FABRICS": "فیبرکس", "FABRIC": "فیبرک", "WEAVING": "ویونگ", "SONS": "سنز", "SON": "سن",
    "KNITWEAR": "نٹ ویئر", "KNITTING": "نٹنگ", "GARMENTS": "گارمنٹس", "SPINNING": "اسپننگ", "YARN": "یارن",
    "COTTON": "کاٹن", "CLOTH": "کلاتھ", "STORE": "اسٹور", "STORES": "اسٹورز", "LTD": "لمیٹڈ",
    "LIMITED": "لمیٹڈ", "PVT": "پرائیویٹ", "PRIVATE": "پرائیویٹ", "HOUSE": "ہاؤس", "CORPORATION": "کارپوریشن",
    "ASSOCIATES": "ایسوسی ایٹس", "SOLUTIONS": "سولیوشنز", "MART": "مارٹ", "BROKERAGE": "بروکریج",
    "OFFICE": "آفس", "CASH": "کیش", "BANK": "بینک", "HOME": "ہوم", "EXPENSE": "ایکسپینس",
    "MUHAMMAD": "محمد", "MOHAMMAD": "محمد", "MUHAMMED": "محمد", "MOHAMMED": "محمد", "MUHAMMED.": "محمد",
    "MD": "محمد", "ABDUL": "عبد", "ABDULLAH": "عبداللہ", "AHMED": "احمد", "AHMAD": "احمد", "ALI": "علی",
    "HASSAN": "حسن", "HUSSAIN": "حسین", "HUSAIN": "حسین", "KHAN": "خان", "MALIK": "ملک", "SHAH": "شاہ",
    "RAZA": "رضا", "ASIF": "آصف", "TAHIR": "طاہر", "AADIL": "عادل", "ADIL": "عادل", "AMIN": "امین",
    "AMEEN": "امین", "AL": "ال", "HAMD": "حمد", "ANJUM": "انجم", "AB": "اے بی", "NAWAZ": "نواز",
    "IQBAL": "اقبال", "UMAR": "عمر", "OMAR": "عمر", "USMAN": "عثمان", "BILAL": "بلال", "HAMZA": "حمزہ",
    "IMRAN": "عمران", "KAMRAN": "کامران", "FAISAL": "فیصل", "FAISALABAD": "فیصل آباد", "LAHORE": "لاہور",
    "KARACHI": "کراچی", "DELHI": "دہلی", "MULTAN": "ملتان", "SIALKOT": "سیالکوٹ", "SHEIKH": "شیخ",
    "SHAIKH": "شیخ", "CH": "چوہدری", "CHAUDHRY": "چوہدری", "CHAUDHARY": "چوہدری", "RAI": "رائے",
    "TEX": "ٹیکس", "FASHION": "فیشن", "FASHIONS": "فیشنز", "DENIM": "ڈینم", "HOSIERY": "ہوزری",
    "SEASONS": "سیزنز", "SUPER": "سپر", "STAR": "اسٹار", "NEW": "نیو", "ROYAL": "رائل", "GOLD": "گولڈ",
    "AND.": "اینڈ", "&": "اینڈ",
}

_DIGRAPHS = [("SH", "ش"), ("CH", "چ"), ("KH", "خ"), ("GH", "غ"), ("TH", "تھ"), ("DH", "دھ"), ("PH", "پھ"),
             ("BH", "بھ"), ("JH", "جھ"), ("ZH", "ژ"), ("AA", "ا"), ("EE", "ی"), ("OO", "و"), ("AI", "ے"),
             ("AU", "او"), ("OU", "او"), ("QU", "کو")]
_LETTERS = {"B": "ب", "C": "ک", "D": "د", "F": "ف", "G": "گ", "H": "ہ", "J": "ج", "K": "ک", "L": "ل",
            "M": "م", "N": "ن", "P": "پ", "Q": "ق", "R": "ر", "S": "س", "T": "ت", "V": "و", "W": "و",
            "X": "کس", "Y": "ی", "Z": "ز"}
_VOWELS = set("AEIOU")


def _translit_word(word):
    w = re.sub(r"[^A-Z]", "", word.upper())
    out, i = [], 0
    while i < len(w):
        two = w[i:i + 2]
        hit = next((u for k, u in _DIGRAPHS if k == two), None)
        if hit:
            out.append(hit); i += 2; continue
        c = w[i]
        if c in _VOWELS:
            first, last = i == 0, i == len(w) - 1
            if c == "A":
                out.append("ا" if first else ("ہ" if last else ""))   # short 'a' is unwritten mid-word
            elif c == "E":
                out.append("ا" if first else ("ے" if last else ""))
            elif c == "I":
                out.append("ا" if first else ("ی" if last else ""))
            elif c == "O":
                out.append("او" if first else "و")
            elif c == "U":
                out.append("ا" if first else "و")
        else:
            out.append(_LETTERS.get(c, ""))
        i += 1
    return "".join(out)


def to_urdu(name):
    """Best-effort Urdu rendering of an English party name."""
    if not name:
        return ""
    words = re.split(r"[\s]+", name.strip())
    out = []
    for raw in words:
        key = raw.upper().strip(".,()")
        if key in WORDS:
            out.append(WORDS[key])
        elif re.fullmatch(r"[\d\W]+", raw):
            out.append(raw)
        else:
            out.append(_translit_word(key) or raw)
    return " ".join(out)


# ---------------------------- PDF support ----------------------------
_FONT_CANDIDATES = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fonts", "urdu.ttf"),
    os.environ.get("URDU_FONT_PATH", ""),
    r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\tahoma.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
]
_registered = None


def urdu_font_name():
    """Registers (once) a TTF that has Urdu glyphs and returns its name,
    or None if none is installed (callers then fall back to English)."""
    global _registered
    if _registered is not None:
        return _registered or None
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        for path in _FONT_CANDIDATES:
            if path and os.path.isfile(path):
                pdfmetrics.registerFont(TTFont("UrduFont", path))
                _registered = "UrduFont"
                return _registered
    except Exception:
        pass
    _registered = ""
    return None


def shape_for_pdf(text):
    """Letters joined + right-to-left order, ready for a PDF canvas."""
    if not text:
        return ""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text

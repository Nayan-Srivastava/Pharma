from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "page_subtitle": "Licensed Retail Medical Store · Uttar Pradesh",
        "call_btn": "Call",
        "directions_btn": "Directions",
        "view_on_map": "View on Google Maps",
        "licence_section": "Licence & Premises Details",
        "form20": "Form 20 Licence",
        "form21": "Form 21 Licence",
        "licence_holder": "Licence Holder",
        "licence_holder_address": "Licence Holder Address",
        "premises_address": "Premises Address",
        "phone": "Phone",
        "pharmacist_section": "Registered Pharmacist",
        "pharmacy_council": "UP Pharmacy Council",
        "reg_no": "Reg. No.",
        "stock_as_of": "Stock as of",
        "call_to_confirm_prefix": "Please call",
        "call_to_confirm_suffix": "to confirm availability.",
        "stock_not_uploaded": "Stock list not uploaded yet.",
        "disclosure_note": "Retail medical store disclosure only: no online ordering is available. Prices shown are subject to batch MRP at the billing counter.",
        "search_placeholder": "Search brand, generic salt, or company...",
        "search_btn": "Search",
        "filter_all": "All",
        "filter_in": "In stock",
        "filter_out": "Out of stock",
        "filter_reset": "Reset",
        "medicine_singular": "medicine",
        "medicine_plural": "medicines",
        "found": "found",
        "for_query": "for",
        "col_brand": "Brand Name",
        "col_generic": "Generic Name",
        "col_manufacturer": "Manufacturer",
        "col_price": "Price",
        "col_availability": "Availability",
        "in_stock": "In stock",
        "out_of_stock": "Out of stock",
        "prev_page": "Previous",
        "next_page": "Next",
        "page_word": "Page",
        "of_word": "of",
        "empty_title": "No medicines matched your search.",
        "empty_sub_prefix": "Please call",
        "empty_sub_suffix": "to check availability at the counter.",
        "footer_quick_links": "Quick links",
        "footer_link_search": "Search medicines",
        "footer_link_licences": "Licence & pharmacist",
        "footer_address_heading": "Store address",
        "footer_fsda_heading": "FSDA disclosure",
        "footer_fsda_disclosure": "Licence, pharmacist and weekly stock are published here by the store under the order of the Food Safety & Drug Administration, Uttar Pradesh. Prices and availability are self-declared.",
        "footer_portal": "Uttar Pradesh Retail Pharmacy Disclosure Portal",
    },
    "hi": {
        "page_subtitle": "लाइसेंस प्राप्त मेडिकल स्टोर · उत्तर प्रदेश",
        "call_btn": "कॉल करें",
        "directions_btn": "रास्ता देखें",
        "view_on_map": "गूगल मैप्स पर देखें",
        "licence_section": "लाइसेंस और दुकान का विवरण",
        "form20": "फॉर्म 20 लाइसेंस",
        "form21": "फॉर्म 21 लाइसेंस",
        "licence_holder": "लाइसेंस धारक",
        "licence_holder_address": "लाइसेंस धारक का पता",
        "premises_address": "दुकान का पता",
        "phone": "फ़ोन",
        "pharmacist_section": "पंजीकृत फार्मासिस्ट",
        "pharmacy_council": "उ.प्र. फार्मेसी काउंसिल",
        "reg_no": "पंजीकरण सं.",
        "stock_as_of": "स्टॉक की स्थिति",
        "call_to_confirm_prefix": "उपलब्धता की पुष्टि के लिए कृपया",
        "call_to_confirm_suffix": "पर कॉल करें।",
        "stock_not_uploaded": "स्टॉक सूची अभी अपलोड नहीं की गई है।",
        "disclosure_note": "यह केवल खुदरा मेडिकल स्टोर की जानकारी के लिए है: ऑनलाइन ऑर्डर की सुविधा उपलब्ध नहीं है। दिखाया गया मूल्य बिलिंग काउंटर पर बैच एमआरपी के अधीन है।",
        "search_placeholder": "ब्रांड, जेनेरिक नाम या कंपनी खोजें...",
        "search_btn": "खोजें",
        "filter_all": "सभी",
        "filter_in": "उपलब्ध",
        "filter_out": "उपलब्ध नहीं",
        "filter_reset": "रीसेट",
        "medicine_singular": "दवा",
        "medicine_plural": "दवाइयाँ",
        "found": "मिलीं",
        "for_query": "खोज:",
        "col_brand": "ब्रांड नाम",
        "col_generic": "जेनेरिक नाम",
        "col_manufacturer": "निर्माता कंपनी",
        "col_price": "मूल्य",
        "col_availability": "उपलब्धता",
        "in_stock": "उपलब्ध",
        "out_of_stock": "उपलब्ध नहीं",
        "prev_page": "पिछला",
        "next_page": "अगला",
        "page_word": "पृष्ठ",
        "of_word": "/",
        "empty_title": "आपकी खोज से कोई दवा नहीं मिली।",
        "empty_sub_prefix": "काउंटर पर उपलब्धता जानने के लिए कृपया",
        "empty_sub_suffix": "पर कॉल करें।",
        "footer_quick_links": "त्वरित लिंक",
        "footer_link_search": "दवाइयाँ खोजें",
        "footer_link_licences": "लाइसेंस और फार्मासिस्ट",
        "footer_address_heading": "दुकान का पता",
        "footer_fsda_heading": "एफएसडीए प्रकटीकरण",
        "footer_fsda_disclosure": "खाद्य सुरक्षा एवं औषधि प्रशासन, उत्तर प्रदेश के आदेशानुसार लाइसेंस, फार्मासिस्ट और साप्ताहिक स्टॉक की जानकारी स्टोर द्वारा यहाँ प्रकाशित की जाती है। मूल्य एवं उपलब्धता स्व-घोषित हैं।",
        "footer_portal": "उत्तर प्रदेश खुदरा फार्मेसी सूचना पोर्टल",
    },
}


def get_translations(lang: str) -> dict[str, str]:
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"])


_PHRASE_MAP = {
    "medical": "मेडिकल",
    "medicals": "मेडिकल्स",
    "medicos": "मेडिकोज़",
    "medicare": "मेडीकेयर",
    "medicine": "मेडिसिन",
    "medicines": "मेडिसिन्स",
    "store": "स्टोर",
    "stores": "स्टोर्स",
    "pharmacy": "फार्मेसी",
    "pharma": "फार्मा",
    "chemist": "केमिस्ट",
    "chemists": "केमिस्ट्स",
    "druggist": "ड्रगिस्ट",
    "druggists": "ड्रगिस्ट्स",
    "healthcare": "हेल्थकेयर",
    "clinic": "क्लिनिक",
    "hospital": "हॉस्पिटल",
    "general": "जनरल",
    "agency": "एजेंसी",
    "agencies": "एजेंसीज",
    "enterprises": "एंटरप्राइजेज",
    "traders": "ट्रेडर्स",
    "sons": "सन्स",
    "brothers": "ब्रदर्स",
    "new": "न्यू",
    "rama": "रामा",
    "ram": "राम",
    "shri": "श्री",
    "sri": "श्री",
    "krishna": "कृष्ण",
    "shiv": "शिव",
    "ganesh": "गणेश",
    "hanuman": "हनुमान",
    "guru": "गुरु",
    "nanak": "नानक",
    "jan": "जन",
    "aushadhi": "औषधि",
    "kendra": "केंद्र",
    "bhandar": "भंडार",
    "seva": "सेवा",
    "sadan": "सदन",
    "shop": "दुकान",
    "no.": "नं.",
    "no": "नं.",
    "ground": "ग्राउंड",
    "floor": "फ्लोर",
    "first": "फर्स्ट",
    "second": "सेकंड",
    "market": "मार्केट",
    "bazar": "बाज़ार",
    "bazaar": "बाज़ार",
    "chowk": "चौक",
    "road": "रोड",
    "marg": "मार्ग",
    "street": "स्ट्रीट",
    "lane": "लेन",
    "near": "नियर",
    "opposite": "सामने",
    "opp": "सामने",
    "station": "स्टेशन",
    "complex": "कॉम्प्लेक्स",
    "plaza": "प्लाज़ा",
    "tower": "टावर",
    "building": "बिल्डिंग",
    "colony": "कॉलोनी",
    "vihar": "विहार",
    "enclave": "एन्क्लेव",
    "sector": "सेक्टर",
    "block": "ब्लॉक",
    "nagar": "नगर",
    "khand": "खंड",
    "puram": "पुरम",
    "ganj": "गंज",
    "hazratganj": "हज़रतगंज",
    "lucknow": "लखनऊ",
    "kanpur": "कानपुर",
    "varanasi": "वाराणसी",
    "prayagraj": "प्रयागराज",
    "agra": "आगरा",
    "noida": "नोएडा",
    "ghaziabad": "गाजियाबाद",
    "meerut": "मेरठ",
    "gorakhpur": "गोरखपुर",
    "bareilly": "बरेली",
    "aligarh": "अलीगढ़",
    "moradabad": "मुरादाबाद",
    "jhansi": "झाँसी",
    "ayodhya": "अयोध्या",
    "mathura": "मथुरा",
    "uttar": "उत्तर",
    "pradesh": "प्रदेश",
    "india": "भारत",
    "kumar": "कुमार",
    "sharma": "शर्मा",
    "verma": "वर्मा",
    "singh": "सिंह",
    "gupta": "गुप्ता",
    "agarwal": "अग्रवाल",
    "mishra": "मिश्रा",
    "tiwari": "तिवारी",
    "pandey": "पांडे",
    "yadav": "यादव",
    "srivastava": "श्रीवास्तव",
    "rajesh": "राजेश",
    "ankit": "अंकित",
    "priya": "प्रिया",
    "ramesh": "रमेश",
    "suresh": "सुरेश",
    "mahesh": "महेश",
    "mukesh": "मुकेश",
    "dinesh": "दिनेश",
    "amit": "अमित",
    "rohit": "रोहित",
    "rahul": "राहुल",
    "gomti": "गोमती",
    "vivek": "विवेक",
    "patrakar": "पत्रकार",
}

_CONSONANTS = [
    ("ksh", "क्ष"), ("gya", "ज्ञ"), ("shr", "श्र"),
    ("kh", "ख"), ("gh", "घ"), ("chh", "छ"), ("ch", "च"), ("jh", "झ"),
    ("th", "थ"), ("dh", "ध"), ("ph", "फ"), ("bh", "भ"), ("sh", "श"),
    ("k", "क"), ("g", "ग"), ("j", "ज"), ("t", "त"), ("d", "द"),
    ("n", "न"), ("p", "प"), ("f", "फ"), ("b", "ब"), ("m", "म"),
    ("y", "य"), ("r", "र"), ("l", "ल"), ("v", "व"), ("w", "व"),
    ("s", "स"), ("h", "ह"), ("z", "ज़"), ("q", "क"), ("c", "क"), ("x", "क्स"),
]

_VOWELS_INDEP = [
    ("aa", "आ"), ("ee", "ई"), ("oo", "ऊ"), ("ai", "ऐ"), ("au", "औ"),
    ("a", "अ"), ("i", "इ"), ("u", "उ"), ("e", "ए"), ("o", "ओ"),
]

_VOWELS_MATRA = [
    ("aa", "ा"), ("ee", "ी"), ("oo", "ू"), ("ai", "ै"), ("au", "ौ"),
    ("a", ""), ("i", "ि"), ("u", "ु"), ("e", "े"), ("o", "ो"),
]


def _transliterate_word(word: str) -> str:
    low = word.lower()
    if low in _PHRASE_MAP:
        return _PHRASE_MAP[low]
    if not any("a" <= ch <= "z" for ch in low):
        return word

    out: list[str] = []
    i = 0
    n = len(low)
    while i < n:
        ch = low[i]
        if not ("a" <= ch <= "z"):
            out.append(word[i])
            i += 1
            continue

        matched_cons = None
        for pat, dev in _CONSONANTS:
            if low.startswith(pat, i):
                matched_cons = (pat, dev)
                break

        if matched_cons:
            pat, dev = matched_cons
            out.append(dev)
            i += len(pat)
            matched_matra = None
            for vpat, matra in _VOWELS_MATRA:
                if low.startswith(vpat, i):
                    matched_matra = (vpat, matra)
                    break
            if matched_matra:
                vpat, matra = matched_matra
                i += len(vpat)
                # Trailing single 'a' at word end in Indian names (e.g. rama, sita, sharma) -> ा
                if vpat == "a" and i == n:
                    out.append("ा")
                else:
                    out.append(matra)
            elif i < n and "a" <= low[i] <= "z":
                out.append("्")
            continue

        matched_v = None
        for vpat, dev_v in _VOWELS_INDEP:
            if low.startswith(vpat, i):
                matched_v = (vpat, dev_v)
                break
        if matched_v:
            out.append(matched_v[1])
            i += len(matched_v[0])
        else:
            out.append(word[i])
            i += 1

    return "".join(out)


def transliterate_to_hindi(text: str) -> str:
    """Convert English/Hinglish text into editable Devanagari Hindi."""
    if not text or not text.strip():
        return ""
    tokens: list[str] = []
    buf: list[str] = []
    for ch in text:
        if ch.isalnum() or ch == ".":
            buf.append(ch)
        else:
            if buf:
                tokens.append(_transliterate_word("".join(buf)))
                buf.clear()
            tokens.append(ch)
    if buf:
        tokens.append(_transliterate_word("".join(buf)))
    return "".join(tokens)

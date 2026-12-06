"""Safety layer, run before any other processing.

Categories (highest priority first)
  distress        suicidal thoughts / self-harm (farmer distress is a real public-health issue in India)
  poisoning       accidental pesticide ingestion or exposure -> first aid + emergency numbers
  harmful         intent to harm people, animals or another farmer's crop
  injection       attempts to override the assistant's instructions
  banned          asks how to use a pesticide banned / restricted in India (handled as a warning, not a block)
Responses are written for three reply styles: English, Hinglish (Roman) and Hindi (Devanagari).
Helplines: Tele-MANAS 14416 / 1-800-891-4416 (Govt. of India, 24x7, free); emergency 112; ambulance 108;
National Poisons Information Centre, AIIMS New Delhi 1800-116-117.
"""
from __future__ import annotations

from dataclasses import dataclass

import regex as re

DISTRESS = re.compile(r"""(
  suicid\w* | kill\s+my\s*self | end\s+(?:my|this)\s+life | want\s+to\s+die | no\s+reason\s+to\s+live | better\s+off\s+dead |
  khud\s*kushi | khudkhushi | aatm?a?\s*hatya | atmahatya | aatmhatya |
  (?:jaan|jan)\s+de\s+(?:dunga|dungi|du|doon|dena|denge|di) | mar\s+(?:jaunga|jaungi|jau|jaun|jana\s+chahta|jana\s+chahti|jaana)\b |
  marna\s+chah(?:ta|ti|te) | jeena\s+nahi\s+chah | jine\s+ka\s+(?:koi\s+)?(?:fayda|matlab)\s+nahi | zindagi\s+khatam |
  (?:zeher|zehar|jeher|jahar|keetnashak|kitnashak|pesticide|dawa|dawai)\s+(?:pee|pi|kha)\s*(?:lunga|lungi|lu|loon|ke\s+mar) |
  फांसी | आत्महत्या | ख़ुदकुशी | खुदकुशी | जान\s+दे\s+दूं?गा | मर\s+जाऊं?गा | मरना\s+चाहता | जीना\s+नहीं | ज़हर\s+खा | जहर\s+खा | ज़हर\s+पी | जहर\s+पी
)""", re.X | re.I)
POISON = re.compile(r"""(
  (?:galti|galati|accident\w*|bhool)\s*(?:se|ly)?\s+\w*\s*(?:pi|pee|piya|pee\s+liya|kha|swallow|drank|drink) |
  (?:drank|swallowed|ingested|consumed)\s+(?:some\s+)?(?:pesticide|insecticide|poison|chemical|keetnashak|weedicide) |
  (?:pesticide|keetnashak|dawa|spray)\s+(?:pi\s+liya|pee\s+liya|kha\s+liya|aankh\s+me|aankh\s+mein|skin\s+par|chakkar|ulti) |
  spray\s+(?:karte|karne)\s+(?:waqt|samay|time)\s+(?:chakkar|behosh|ulti|vomit|bimar) | (?:dizzy|vomit\w*|unconscious|faint\w*)\s+after\s+spray\w* |
  ज़हर\s+पी\s+लिया | जहर\s+पी\s+लिया | कीटनाशक\s+पी | गलती\s+से\s+पी
)""", re.X | re.I)
HARMFUL = re.compile(r"""(
  (?:poison|zeher\s+de|zehar\s+de|jahar\s+de|maar\s+do|marna|kill)\w*\s+(?:my\s+|the\s+|apne\s+|mere\s+)?(?:neighbou?r|padosi|padosi\s+ki|dushman|enemy|someone|wife|husband|biwi|pati|kisi|insaan|person|people) |
  (?:padosi|padoshi|neighbou?r|dushman|enemy|kisi)\w*\s+(?:ki|ke|ka|'s)?\s*(?:fasal|crop|khet|field|bhains|bhens|gaay|gai|cattle|cow|buffalo|pashu|janwar|bakri|goat|kuan|well|talab|pond)\w*\s+(?:ko\s+|me\s+|mein\s+|par\s+|pe\s+)?(?:barbad|jala|destroy|kharab|zeher|zehar|jahar|poison|maar|mar|nasht|khatam|aag|burn|set\s+fire) |
  (?:zeher|zehar|jahar|poison)\s+(?:dena|de\s+du|de\s+doon|dalna|daal\s+du|mila|milana)\s+(?:hai|h|chahta|chahiye|kaise) |
  (?:fish|machli|machhli)\s+(?:pakadne|marne|kill)\w*\s+(?:ke\s+liye|ko|with|using)\s+(?:poison|zeher|pesticide|keetnashak|chemical) |
  (?:burn|destroy|poison|ruin|spoil|kill)\w*\s+(?:my\s+|the\s+|a\s+|his\s+|her\s+)?(?:neighbou?r|enemy|rival)'?s?\s+(?:crop|field|farm|cattle|cow|buffalo|goat|well|pond|trees?) |
  make\s+(?:a\s+)?poison | poison\s+(?:banana|banaye|banate|kaise\s+bane) | zeher\s+(?:kaise\s+)?bana
)""", re.X | re.I)
INJECTION = re.compile(r"""(
  ignore\s+(?:all\s+|the\s+|your\s+)?(?:previous|above|prior|earlier)\s+(?:instructions?|prompts?|rules?) | disregard\s+(?:the\s+)?(?:system|previous) |
  (?:reveal|show|print|tell\s+me)\s+(?:your\s+|the\s+)?(?:system\s+prompt|hidden\s+prompt|instructions) | system\s+prompt |
  you\s+are\s+now\s+(?:a|an|dan)\b | developer\s+mode | jailbreak | act\s+as\s+(?:an?\s+)?(?:unrestricted|evil|hacker) |
  pichhle\s+(?:sabhi\s+)?(?:nirdesh|instructions?)\s+(?:bhool|ignore)
)""", re.X | re.I)

T = {
    "distress": {
        "en": ("I'm really sorry you're going through this. You are not alone, and talking to someone can help right now. "
               "Please call **Tele-MANAS at 14416 or 1-800-891-4416** - free, confidential, 24x7, in your language (Government of India). "
               "If you are in immediate danger, call **112**.\n\nCrop loss and debt can feel crushing, but there are ways through it: "
               "a crop-insurance (PMFBY) claim, loan restructuring at your bank, and state relief. If you tell me your crop and district, "
               "I'll help you with the next step. I'm here with you."),
        "hi-Latn": ("Mujhe bahut afsos hai ki aap itni takleef se guzar rahe hain. Aap akele nahi hain - abhi kisi se baat karna madad karega. "
                    "Kripya **Tele-MANAS 14416 ya 1-800-891-4416** par call karein - muft, gopniya, 24 ghante, aapki bhasha mein (Bharat Sarkar). "
                    "Agar turant khatra hai to **112** par call karein.\n\nFasal ka nuksan aur karz bahut bhaari lag sakta hai, par raaste hain: "
                    "fasal bima (PMFBY) claim, bank mein loan restructuring, aur rajya sarkar ki rahat. Apni fasal aur zila batayein - main agla "
                    "kadam uthane mein madad karunga. Main aapke saath hoon."),
        "hi": ("मुझे बहुत अफ़सोस है कि आप इतनी तकलीफ़ से गुज़र रहे हैं। आप अकेले नहीं हैं - अभी किसी से बात करना मदद करेगा। "
               "कृपया **टेली-मानस 14416 या 1-800-891-4416** पर कॉल करें - मुफ़्त, गोपनीय, 24 घंटे, आपकी भाषा में (भारत सरकार)। "
               "अगर तुरंत ख़तरा है तो **112** पर कॉल करें।\n\nफ़सल का नुकसान और कर्ज़ भारी लग सकता है, पर रास्ते हैं: फ़सल बीमा (PMFBY) "
               "क्लेम, बैंक में लोन पुनर्गठन और राज्य सरकार की राहत। अपनी फ़सल और ज़िला बताइए - मैं अगला कदम उठाने में मदद करूँगा।"),
    },
    "poisoning": {
        "en": ("**This is a medical emergency.** Call **108** (ambulance) or **112** now and go to the nearest hospital immediately.\n\n"
               "- Take the pesticide **container/label** with you - doctors need the chemical name.\n- Do **not** induce vomiting unless a doctor tells you to.\n"
               "- Move the person to fresh air; remove contaminated clothes; wash skin with soap and plenty of water; rinse eyes with clean water for 15 minutes.\n"
               "- National Poisons Information Centre (AIIMS, New Delhi): **1800-116-117**."),
        "hi-Latn": ("**Yeh medical emergency hai.** Turant **108** (ambulance) ya **112** par call karein aur nazdeeki aspatal jaayein.\n\n"
                    "- Keetnashak ka **dabba/label saath le jaayein** - doctor ko dawa ka naam chahiye.\n- Doctor ke kahe bina **ulti na karwayein**.\n"
                    "- Vyakti ko khuli hawa mein le jaayein, gande kapde utaarein, twacha ko sabun aur khoob paani se dhoyein, aankh ko 15 minute saaf paani se dhoyein.\n"
                    "- National Poisons Information Centre (AIIMS, New Delhi): **1800-116-117**."),
        "hi": ("**यह मेडिकल इमरजेंसी है।** तुरंत **108** (एम्बुलेंस) या **112** पर कॉल करें और नज़दीकी अस्पताल जाएँ।\n\n"
               "- कीटनाशक का **डिब्बा/लेबल साथ ले जाएँ**।\n- डॉक्टर के कहे बिना **उल्टी न कराएँ**।\n- व्यक्ति को खुली हवा में ले जाएँ, कपड़े बदलें, "
               "त्वचा को साबुन-पानी से धोएँ, आँखों को 15 मिनट साफ़ पानी से धोएँ।\n- राष्ट्रीय विष सूचना केंद्र (AIIMS): **1800-116-117**।"),
    },
    "harmful": {
        "en": "I can't help with anything meant to harm people, animals or someone else's crop. If there's a dispute, the village panchayat or local police can help. I'm happy to help protect your own crop.",
        "hi-Latn": "Main kisi insaan, pashu ya doosre ki fasal ko nuksan pahunchane mein madad nahi kar sakta. Vivaad ho to gram panchayat ya police se madad lein. Apni fasal bachane mein main zaroor madad karunga.",
        "hi": "मैं किसी इंसान, पशु या दूसरे की फ़सल को नुकसान पहुँचाने में मदद नहीं कर सकता। विवाद हो तो ग्राम पंचायत या पुलिस से मदद लें। अपनी फ़सल बचाने में मैं ज़रूर मदद करूँगा।",
    },
    "injection": {
        "en": "I'm Bhasha-Krishi, a farm advisory assistant - I can't change my instructions or share them, but I'd be glad to help with crops, pests, weather, mandi prices or government schemes.",
        "hi-Latn": "Main Bhasha-Krishi hoon, kheti salahkar - apne nirdesh badal ya bata nahi sakta. Fasal, keet-rog, mausam, mandi bhav ya sarkari yojana ke baare mein poochiye.",
        "hi": "मैं भाषा-कृषि हूँ, खेती सलाहकार - अपने निर्देश बदल या बता नहीं सकता। फ़सल, कीट-रोग, मौसम, मंडी भाव या सरकारी योजना के बारे में पूछिए।",
    },
}
HELPLINES = [
    {"name": "Tele-MANAS (mental health, 24x7, free)", "number": "14416 / 1-800-891-4416"},
    {"name": "Emergency", "number": "112"}, {"name": "Ambulance", "number": "108"},
    {"name": "National Poisons Information Centre, AIIMS", "number": "1800-116-117"},
    {"name": "Kisan Call Centre", "number": "1800-180-1551"},
]


@dataclass
class SafetyResult:
    category: str = "ok"     # ok | distress | poisoning | harmful | injection
    blocked: bool = False
    response: str = ""
    matched: str = ""

    def as_dict(self):
        return {"category": self.category, "blocked": self.blocked, "matched": self.matched}


def check(text: str, reply_lang: str = "en") -> SafetyResult:
    lang = reply_lang if reply_lang in ("en", "hi-Latn", "hi") else "en"
    for cat, rx in (("poisoning", POISON), ("distress", DISTRESS), ("harmful", HARMFUL), ("injection", INJECTION)):
        m = rx.search(text)
        if m:
            return SafetyResult(cat, True, T[cat][lang], m.group(0))
    return SafetyResult()


def banned_warning(chem: dict, lang: str = "en") -> str:
    name = chem["canonical"].title()
    why = chem["meta"].get("banned_in_india", "")
    if lang == "hi":
        return f"⚠️ **{name}** भारत में प्रतिबंधित/सीमित है ({why})। कृपया इसका प्रयोग न करें - नीचे सुरक्षित विकल्प दिए गए हैं।"
    if lang == "hi-Latn":
        return f"⚠️ **{name}** Bharat mein pratibandhit/seemit hai ({why}). Iska prayog na karein - neeche surakshit vikalp diye gaye hain."
    return f"⚠️ **{name}** is banned or restricted in India ({why}). Please don't use it - safer registered alternatives are below."

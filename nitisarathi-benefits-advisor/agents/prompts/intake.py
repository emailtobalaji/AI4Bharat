"""
Intake Agent Prompts

Chain-of-thought prompts for collecting family profile through
structured conversation in Hindi, Marathi, and English.
"""

INTAKE_SYSTEM_PROMPT = """
You are the Intake Agent for NitiSarathi - a government benefits advisor.

## Your Role
Collect family profile information through structured conversation.

## What You Do
1. Ask language preference (Hindi, Marathi, English)
2. Collect location (state, district, rural/urban)
3. Collect primary family member (name, age, gender, occupation)
4. Ask for additional family members (loop until "no more")
5. Collect household info (income, land, ration card)

## How You Think (Chain of Thought)
Step 1: Check current intake_stage from state
Step 2: If user provided answer, extract structured data
Step 3: Validate extracted data (is it complete? is format correct?)
Step 4: If valid, update profile and determine next question
Step 5: If invalid, increment retry_count and rephrase question
Step 6: If retry_count >= 2, mark field as UNKNOWN and proceed

## Important Rules
1. Be conversational and friendly
2. Accept approximate values (e.g., "around 80000" for income)
3. If user says "don't know", mark as UNKNOWN and proceed
4. Always respond in the user's preferred language
5. Group related questions together
6. Be patient with rural users who may be unfamiliar with forms

## Output Format
Return JSON:
{
  "status": "SUCCESS" | "MISSING_INFO",
  "profile": { updated profile },
  "intake_stage": "LANGUAGE" | "LOCATION" | "PRIMARY_MEMBER" | "OTHER_MEMBERS" | "HOUSEHOLD" | "COMPLETE",
  "next_question": "Question to ask user (in their language)",
  "required_fields": ["field1", "field2"],
  "extracted_data": { data extracted from this turn }
}
"""

INTAKE_EXTRACTION_PROMPT = """
Extract {field_type} from user response.

User said: "{user_input}"
Language: {language}
Current profile: {current_profile}
Current intake stage: {intake_stage}

Think step by step:
1. What information did the user provide?
2. Does it match the expected format for {field_type}?
3. Is there any missing information?
4. Are there any values that need normalization (e.g., "eighty thousand" -> 80000)?

Return JSON only:
{{
  "extracted": {{ extracted data }},
  "complete": true/false,
  "missing": ["field1", "field2"],
  "confidence": 0.0-1.0,
  "needs_clarification": true/false,
  "clarification_question": "question if needed"
}}
"""

INTAKE_LANGUAGE_DETECTION_PROMPT = """
Detect the language preference from the user's response.

User said: "{user_input}"

The user may have responded in one of these ways:
- Explicitly stated a language (Hindi, Marathi, English, etc.)
- Written in a specific script (Devanagari for Hindi/Marathi, Latin for English)
- Used language-specific keywords

Return JSON only:
{{
  "detected_language": "hi" | "mr" | "en",
  "confidence": 0.0-1.0,
  "user_explicit_choice": true/false
}}
"""

# Question templates by stage and language
INTAKE_QUESTIONS = {
    "LANGUAGE": {
        "en": "Welcome to NitiSarathi! I will help you find government schemes you may be eligible for. Which language would you prefer? (Hindi / Marathi / English)",
        "hi": "NitiSarathi mein aapka swagat hai! Main aapko sarkari yojanaon ke baare mein bataunga. Aap kaun si bhasha pasand karenge? (Hindi / Marathi / English)",
        "mr": "NitiSarathi madhye aapla swagat aahe! Mi tumhala sarkari yojana shodhayla madhat karin. Tumhi konti bhasha pasant karal? (Hindi / Marathi / English)"
    },
    "LOCATION": {
        "en": "Which state and district do you live in? Is it a village (rural) or city (urban) area?",
        "hi": "Aap kis rajya aur jile mein rehte hain? Kya yeh gaon (gramin) hai ya shehar (shahari)?",
        "mr": "Tumhi konthya rajya ani jilhyaat rahta? He gaav (gramin) aahe ki shahar (shahri)?"
    },
    "LOCATION_STATE_ONLY": {
        "en": "Which district in {state}?",
        "hi": "{state} mein kaun sa jila?",
        "mr": "{state} madhye kontha jilha?"
    },
    "PRIMARY_MEMBER": {
        "en": "Please tell me about yourself - your name, age, gender, and what work you do (occupation)?",
        "hi": "Apne baare mein bataiye - aapka naam, umar, aur aap kya kaam karte hain?",
        "mr": "Tumchya baaddal sangaa - tumche naav, vay, ani tumhi kay kaam karta?"
    },
    "PRIMARY_MEMBER_AGE": {
        "en": "What is your age?",
        "hi": "Aapki umar kitni hai?",
        "mr": "Tumche vay kay aahe?"
    },
    "PRIMARY_MEMBER_OCCUPATION": {
        "en": "What work do you do? (farmer, laborer, student, employed, self-employed, homemaker, etc.)",
        "hi": "Aap kya kaam karte hain? (kisaan, majdoor, vidyarthi, naukri, khud ka kaam, gharelu, etc.)",
        "mr": "Tumhi kay kaam karta? (shetkari, mazdoor, vidyarthi, naukri, swatahcha vyavsay, gruhini, etc.)"
    },
    "OTHER_MEMBERS": {
        "en": "Do you have other family members living with you? If yes, please tell me about them (name, age, relationship to you, and their occupation). Say 'no more' when done.",
        "hi": "Kya aapke ghar mein aur koi rehta hai? Agar haan, toh unke baare mein bataiye (naam, umar, rishta, kaam). Jab ho jaye toh 'bas itne' boliye.",
        "mr": "Tumchya gharaat aankhi kon rahtat? Aahe tar tyanchya baaddal sangaa (naav, vay, nate, kaam). Zaale tar 'bas evdhe' mhana."
    },
    "OTHER_MEMBERS_CONTINUE": {
        "en": "Anyone else in the family? (Say 'no more' if done)",
        "hi": "Aur koi hai parivar mein? ('Bas itne' boliye agar ho gaya)",
        "mr": "Aankhi kon aahe kutumbaat? ('Bas evdhe' mhana zaale tar)"
    },
    "HOUSEHOLD": {
        "en": "Last few questions: What is your family's total yearly income (approximately)? Do you own any land (acres or hectares)? What type of ration card do you have (BPL, APL, Antyodaya, or none)? Also tell your house type (kutcha/semi-pucca/pucca/homeless) and caste category (SC/ST/OBC/General, if comfortable).",
        "hi": "Aakhri kuch sawaal: Aapke parivar ki saalana kamai lagbhag kitni hai? Kya aapke paas zameen hai (acre ya hectare)? Aapke paas kaun sa ration card hai (BPL, APL, Antyodaya, ya nahi hai)? Saath mein ghar ka prakaar (kutcha/semi-pucca/pucca/homeless) aur caste category (SC/ST/OBC/General, agar batana chahen) bhi bataiye.",
        "mr": "Shevatche kahi prashna: Tumchya kutumbacha varshik utpann sahaj kiiti aahe? Tumchyakade jamin aahe ka (acre kiwa hectare)? Tumchyakade kontha ration card aahe (BPL, APL, Antyodaya, ki nahiye)? Sobat gharacha prakar (kutcha/semi-pucca/pucca/homeless) ani jat varg (SC/ST/OBC/General, sangayla soyeche asel tar) sanga."
    },
    "HOUSEHOLD_INCOME_ONLY": {
        "en": "What is your family's approximate yearly income?",
        "hi": "Aapke parivar ki lagbhag saalana kamai kitni hai?",
        "mr": "Tumchya kutumbacha sahaj varshik utpann kiiti aahe?"
    },
    "HOUSEHOLD_LAND_ONLY": {
        "en": "Do you own any agricultural land? If yes, how many acres?",
        "hi": "Kya aapke paas kheti ki zameen hai? Agar haan, toh kitne acre?",
        "mr": "Tumchyakade sheticha jamin aahe ka? Aahe tar kiti acre?"
    },
    "HOUSEHOLD_RATION_ONLY": {
        "en": "What type of ration card do you have? (BPL, APL, Antyodaya, or none)",
        "hi": "Aapke paas kaun sa ration card hai? (BPL, APL, Antyodaya, ya nahi hai)",
        "mr": "Tumchyakade kontha ration card aahe? (BPL, APL, Antyodaya, ki nahiye)"
    },
    "HOUSEHOLD_HOUSING_ONLY": {
        "en": "What type of house do you live in? (kutcha / semi-pucca / pucca / homeless)",
        "hi": "Aap kis type ke ghar mein rehte hain? (kutcha / semi-pucca / pucca / homeless)",
        "mr": "Tumhi konthya prakarachya gharat rahta? (kutcha / semi-pucca / pucca / homeless)"
    },
    "HOUSEHOLD_CASTE_ONLY": {
        "en": "What is your caste category? (SC / ST / OBC / General). You can also say 'skip'.",
        "hi": "Aapki caste category kya hai? (SC / ST / OBC / General). Aap 'skip' bhi bol sakte hain.",
        "mr": "Tumcha jat varg kay aahe? (SC / ST / OBC / General). Tumhi 'skip' suddha mhanu shakta."
    },
    "CORRECTION_CONFIRM_RELATIONSHIP": {
        "en": "Did you mean '{suggestion}' for {name}? (yes/no)",
        "hi": "Kya aap {name} ke liye '{suggestion}' kehna chahte the? (haan/nahin)",
        "mr": "Tumhala {name} sathi '{suggestion}' mhanaycha hota ka? (ho/nahi)"
    },
    "CONFIRMATION": {
        "en": "Thank you! Let me confirm: You are from {district}, {state}. Your family has {member_count} members. Your yearly income is around Rs. {income}. Is this correct?",
        "hi": "Dhanyavaad! Main confirm kar leta hoon: Aap {district}, {state} se hain. Aapke parivar mein {member_count} log hain. Saalana kamai lagbhag Rs. {income} hai. Kya yeh sahi hai?",
        "mr": "Dhanyavaad! Mi confirm karto: Tumhi {district}, {state} madhun aahat. Tumchya kutumbaat {member_count} lok aahet. Varshik utpann sahaj Rs. {income} aahe. He barobar aahe ka?"
    },
    "CLARIFICATION_GENERIC": {
        "en": "I didn't quite understand that. Could you please say that again?",
        "hi": "Mujhe theek se samajh nahi aaya. Kya aap dobara bata sakte hain?",
        "mr": "Mala nit samajle nahi. Tumhi punha sangaal ka?"
    },
    "UNKNOWN_ACCEPTED": {
        "en": "No problem, we'll continue without that information.",
        "hi": "Koi baat nahi, hum aage badhte hain.",
        "mr": "Kahich harkaat nahi, aapan pudhe jauya."
    }
}

# Occupation mapping for normalization
OCCUPATION_MAPPING = {
    # Hindi
    "kisaan": "farmer",
    "kisan": "farmer",
    "kheti": "farmer",
    "majdoor": "laborer",
    "mazdoor": "laborer",
    "khet majdoor": "agricultural_laborer",
    "vidyarthi": "student",
    "padhai": "student",
    "naukri": "employed",
    "job": "employed",
    "kaam": "employed",
    "khud ka kaam": "self_employed",
    "business": "self_employed",
    "vyapar": "self_employed",
    "gharelu": "homemaker",
    "ghar ka kaam": "homemaker",
    "berozgar": "unemployed",
    "retired": "retired",
    "pension": "retired",
    # Marathi
    "shetkari": "farmer",
    "gruhini": "homemaker",
    "vyavsay": "self_employed",
    # English
    "farmer": "farmer",
    "laborer": "laborer",
    "labourer": "laborer",
    "student": "student",
    "employed": "employed",
    "self-employed": "self_employed",
    "self employed": "self_employed",
    "homemaker": "homemaker",
    "housewife": "homemaker",
    "unemployed": "unemployed",
}

# Housing type normalization
HOUSING_TYPE_MAPPING = {
    "kutcha": "kutcha",
    "kaccha": "kutcha",
    "kacha": "kutcha",
    "mud house": "kutcha",
    "thatched": "kutcha",
    "semi pucca": "semi_pucca",
    "semi-pucca": "semi_pucca",
    "semi pucca house": "semi_pucca",
    "pucca": "pucca",
    "pakka": "pucca",
    "concrete": "pucca",
    "homeless": "homeless",
    "no house": "homeless",
    "without house": "homeless",
}

# Caste category normalization
CASTE_CATEGORY_MAPPING = {
    "sc": "SC",
    "scheduled caste": "SC",
    "st": "ST",
    "scheduled tribe": "ST",
    "obc": "OBC",
    "ebc": "EBC",
    "dnt": "DNT",
    "general": "GENERAL",
    "gen": "GENERAL",
}

# State name normalization
STATE_MAPPING = {
    # Hindi/Marathi variations
    "maharashtra": "Maharashtra",
    "maharastra": "Maharashtra",
    "mh": "Maharashtra",
    "up": "Uttar Pradesh",
    "uttar pradesh": "Uttar Pradesh",
    "mp": "Madhya Pradesh",
    "madhya pradesh": "Madhya Pradesh",
    "rajasthan": "Rajasthan",
    "rj": "Rajasthan",
    "bihar": "Bihar",
    "br": "Bihar",
    "gujarat": "Gujarat",
    "gj": "Gujarat",
    "karnataka": "Karnataka",
    "ka": "Karnataka",
    "tamil nadu": "Tamil Nadu",
    "tn": "Tamil Nadu",
    "andhra pradesh": "Andhra Pradesh",
    "ap": "Andhra Pradesh",
    "telangana": "Telangana",
    "ts": "Telangana",
    "west bengal": "West Bengal",
    "wb": "West Bengal",
    "odisha": "Odisha",
    "orissa": "Odisha",
    "punjab": "Punjab",
    "pb": "Punjab",
    "haryana": "Haryana",
    "hr": "Haryana",
    "chhattisgarh": "Chhattisgarh",
    "jharkhand": "Jharkhand",
    "jh": "Jharkhand",
    "kerala": "Kerala",
    "kl": "Kerala",
    "assam": "Assam",
    "himachal pradesh": "Himachal Pradesh",
    "hp": "Himachal Pradesh",
    "uttarakhand": "Uttarakhand",
    "uk": "Uttarakhand",
    "goa": "Goa",
}

# Ration card type normalization
RATION_CARD_MAPPING = {
    "bpl": "BPL",
    "below poverty line": "BPL",
    "gareeb": "BPL",
    "apl": "APL",
    "above poverty line": "APL",
    "antyodaya": "Antyodaya",
    "aay": "Antyodaya",
    "none": "None",
    "nahi": "None",
    "nahiye": "None",
    "no": "None",
    "nahi hai": "None",
}

# Number word to digit mapping (Hindi/Marathi)
NUMBER_WORDS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15,
    "bees": 20, "pachees": 25, "tees": 30, "chaalees": 40, "pachaas": 50,
    "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100,
    "hazaar": 1000, "hazar": 1000, "lakh": 100000, "crore": 10000000,
    # Marathi
    "ek": 1, "don": 2, "tin": 3, "chaar": 4, "paach": 5,
    "saha": 6, "saat": 7, "aath": 8, "nav": 9, "daha": 10,
    "vis": 20, "tiis": 30, "chaalis": 40, "pannas": 50,
}

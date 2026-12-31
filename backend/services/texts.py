"""Every message a worker can receive, in English, Kannada, Hindi, Tamil and Telugu.

A test checks that each message exists in all five languages, uses the same
placeholders, and contains no letters from another Indian script.
"""
LANGUAGES = ("en", "kn", "hi", "ta", "te")
LANGUAGE_NAMES = {"en": "English", "kn": "ಕನ್ನಡ", "hi": "हिंदी", "ta": "தமிழ்", "te": "తెలుగు"}

TEXTS = {
    "welcome": {
        "en": "👋 Welcome to GigKavach! Choose your language:\n1️⃣ English\n2️⃣ ಕನ್ನಡ\n3️⃣ हिंदी\n4️⃣ தமிழ்\n5️⃣ తెలుగు",
    },
    "ask_platform": {
        "en": "Which platform do you deliver for?\n1️⃣ Zomato\n2️⃣ Swiggy",
        "kn": "ನೀವು ಯಾವ ಪ್ಲಾಟ್‌ಫಾರ್ಮ್‌ನಲ್ಲಿ ಡೆಲಿವರಿ ಮಾಡುತ್ತೀರಿ?\n1️⃣ Zomato\n2️⃣ Swiggy",
        "hi": "आप किस प्लेटफॉर्म पर डिलीवरी करते हैं?\n1️⃣ Zomato\n2️⃣ Swiggy",
        "ta": "நீங்கள் எந்த தளத்தில் டெலிவரி செய்கிறீர்கள்?\n1️⃣ Zomato\n2️⃣ Swiggy",
        "te": "మీరు ఏ ప్లాట్‌ఫారమ్‌లో డెలివరీ చేస్తారు?\n1️⃣ Zomato\n2️⃣ Swiggy",
    },
    "ask_shift": {
        "en": "What are your typical working hours?\n1️⃣ Morning (6AM–2PM)\n2️⃣ Day (9AM–9PM)\n3️⃣ Night (6PM–2AM)\n4️⃣ Flexible",
        "kn": "ನಿಮ್ಮ ಸಾಮಾನ್ಯ ಕೆಲಸದ ಸಮಯ ಯಾವುದು?\n1️⃣ ಬೆಳಿಗ್ಗೆ (6AM–2PM)\n2️⃣ ಹಗಲು (9AM–9PM)\n3️⃣ ರಾತ್ರಿ (6PM–2AM)\n4️⃣ ಯಾವುದಾದರೂ ಸಮಯ",
        "hi": "आप आमतौर पर किस समय काम करते हैं?\n1️⃣ सुबह (6AM–2PM)\n2️⃣ दिन (9AM–9PM)\n3️⃣ रात (6PM–2AM)\n4️⃣ कभी भी",
        "ta": "உங்கள் வேலை நேரம் என்ன?\n1️⃣ காலை (6AM–2PM)\n2️⃣ பகல் (9AM–9PM)\n3️⃣ இரவு (6PM–2AM)\n4️⃣ நெகிழ்வான",
        "te": "మీరు సాధారణంగా ఏ సమయానికి పని చేస్తారు?\n1️⃣ ఉదయం (6AM–2PM)\n2️⃣ పగలు (9AM–9PM)\n3️⃣ రాత్రి (6PM–2AM)\n4️⃣ ఎప్పుడైనా",
    },
    "ask_verification": {
        "en": "🛡️ Please send a 12-digit ID number. This is a demo, so use any made-up number. Only the last 4 digits are kept.",
        "kn": "🛡️ 12 ಅಂಕಿಯ ಗುರುತಿನ ಸಂಖ್ಯೆ ಕಳುಹಿಸಿ. ಇದು ಡೆಮೊ, ಯಾವುದಾದರೂ ಕಾಲ್ಪನಿಕ ಸಂಖ್ಯೆ ಬಳಸಿ. ಕೊನೆಯ 4 ಅಂಕಿಗಳನ್ನು ಮಾತ್ರ ಉಳಿಸಲಾಗುತ್ತದೆ.",
        "hi": "🛡️ 12 अंकों का पहचान नंबर भेजें। यह डेमो है, कोई भी काल्पनिक नंबर चलेगा। केवल आखिरी 4 अंक रखे जाते हैं।",
        "ta": "🛡️ 12 இலக்க அடையாள எண்ணை அனுப்பவும். இது டெமோ, ஏதேனும் கற்பனை எண்ணைப் பயன்படுத்தவும். கடைசி 4 இலக்கங்கள் மட்டுமே சேமிக்கப்படும்.",
        "te": "🛡️ 12 అంకెల గుర్తింపు సంఖ్య పంపండి. ఇది డెమో, ఏదైనా కల్పిత సంఖ్య వాడండి. చివరి 4 అంకెలు మాత్రమే ఉంచబడతాయి.",
    },
    "ask_upi": {
        "en": "Please share your UPI ID for payouts (e.g. ravi@upi):",
        "kn": "ಪಾವತಿಗಾಗಿ ನಿಮ್ಮ UPI ID ಹಂಚಿಕೊಳ್ಳಿ (ಉದಾ: ravi@upi):",
        "hi": "पेमेंट के लिए अपना UPI ID दें (जैसे: ravi@upi):",
        "ta": "பணம் பெற உங்கள் UPI ID அனுப்பவும் (எ.கா: ravi@upi):",
        "te": "పేమెంట్ కోసం మీ UPI ID పంపండి (ఉదా: ravi@upi):",
    },
    "ask_pincode": {
        "en": "Share the pin codes of areas you deliver in (up to 5, comma-separated).\nExample: 560034, 560038",
        "kn": "ನೀವು ಡೆಲಿವರಿ ಮಾಡುವ ಪ್ರದೇಶಗಳ ಪಿನ್ ಕೋಡ್ ಕಳುಹಿಸಿ (5 ವರೆಗೆ):\nಉದಾ: 560034, 560038",
        "hi": "जिन इलाकों में आप डिलीवरी करते हैं उनके पिन कोड भेजें (5 तक):\nजैसे: 560034, 560038",
        "ta": "நீங்கள் டெலிவரி செய்யும் பகுதிகளின் பின் குறியீடுகள் அனுப்பவும் (5 வரை):\nஉதா: 560034, 560038",
        "te": "మీరు డెలివరీ చేసే ప్రాంతాల పిన్ కోడ్‌లు పంపండి (5 వరకు):\nఉదా: 560034, 560038",
    },
    "ask_plan": {
        "en": "Choose your weekly plan:\n\n{plans}",
        "kn": "ನಿಮ್ಮ ವಾರದ ಯೋಜನೆ ಆಯ್ಕೆ ಮಾಡಿ:\n\n{plans}",
        "hi": "अपनी साप्ताहिक योजना चुनें:\n\n{plans}",
        "ta": "உங்கள் வாராந்திர திட்டத்தை தேர்ந்தெடுக்கவும்:\n\n{plans}",
        "te": "మీ వారపు ప్లాన్ ఎంచుకోండి:\n\n{plans}",
    },
    "plan_line": {
        "en": "{n} {name}: ₹{price}/week, {pct}% of daily earnings protected",
        "kn": "{n} {name}: ₹{price}/ವಾರ, ದಿನದ ಸಂಪಾದನೆಯ {pct}% ರಕ್ಷಣೆ",
        "hi": "{n} {name}: ₹{price}/हफ्ता, रोज़ की कमाई का {pct}% सुरक्षित",
        "ta": "{n} {name}: ₹{price}/வாரம், தினசரி வருமானத்தில் {pct}% பாதுகாப்பு",
        "te": "{n} {name}: ₹{price}/వారం, రోజువారీ సంపాదనలో {pct}% రక్షణ",
    },
    "ask_payment": {
        "en": "{name} costs ₹{price} for the week. Tap Pay to finish. (Demo payment, no real money.)",
        "kn": "{name} ವಾರಕ್ಕೆ ₹{price}. ಮುಗಿಸಲು Pay ಒತ್ತಿ. (ಡೆಮೊ ಪಾವತಿ, ನಿಜವಾದ ಹಣವಲ್ಲ.)",
        "hi": "{name} की कीमत एक हफ्ते के लिए ₹{price} है। पूरा करने के लिए Pay दबाएं। (डेमो पेमेंट, असली पैसा नहीं।)",
        "ta": "{name} ஒரு வாரத்திற்கு ₹{price}. முடிக்க Pay அழுத்தவும். (டெமோ கட்டணம், உண்மையான பணம் அல்ல.)",
        "te": "{name} వారానికి ₹{price}. పూర్తి చేయడానికి Pay నొక్కండి. (డెమో పేమెంట్, నిజమైన డబ్బు కాదు.)",
    },
    "onboarding_complete": {
        "en": "✅ Payment received. {plan} covers you from {start} to {end}.\nType STATUS any time to check your area.",
        "kn": "✅ ಪಾವತಿ ಸ್ವೀಕರಿಸಲಾಗಿದೆ. {plan} ರಕ್ಷಣೆ {start} ರಿಂದ {end} ವರೆಗೆ.\nನಿಮ್ಮ ಪ್ರದೇಶದ ಸ್ಥಿತಿಗೆ STATUS ಟೈಪ್ ಮಾಡಿ.",
        "hi": "✅ पेमेंट मिल गया। {plan} की सुरक्षा {start} से {end} तक है।\nअपने इलाके की स्थिति के लिए STATUS टाइप करें।",
        "ta": "✅ கட்டணம் பெறப்பட்டது. {plan} பாதுகாப்பு {start} முதல் {end} வரை.\nஉங்கள் பகுதி நிலைக்கு STATUS என்று தட்டச்சு செய்யவும்.",
        "te": "✅ పేమెంట్ అందింది. {plan} రక్షణ {start} నుండి {end} వరకు.\nమీ ప్రాంత స్థితి కోసం STATUS టైప్ చేయండి.",
    },
    "signup_held": {
        "en": "⏳ Your sign-up needs a quick check because several accounts were created from this phone or network. We'll message you when it's done.",
        "kn": "⏳ ಈ ಫೋನ್ ಅಥವಾ ನೆಟ್‌ವರ್ಕ್‌ನಿಂದ ಹಲವು ಖಾತೆಗಳು ಬಂದಿರುವುದರಿಂದ ನಿಮ್ಮ ನೋಂದಣಿಯನ್ನು ಪರಿಶೀಲಿಸಬೇಕಿದೆ. ಮುಗಿದಾಗ ತಿಳಿಸುತ್ತೇವೆ.",
        "hi": "⏳ इस फोन या नेटवर्क से कई खाते बने हैं, इसलिए आपके रजिस्ट्रेशन की जांच होगी। पूरा होने पर हम बताएंगे।",
        "ta": "⏳ இந்த போன் அல்லது நெட்வொர்க்கில் இருந்து பல கணக்குகள் உருவாக்கப்பட்டதால் உங்கள் பதிவு சரிபார்க்கப்படுகிறது. முடிந்ததும் தெரிவிப்போம்.",
        "te": "⏳ ఈ ఫోన్ లేదా నెట్‌వర్క్ నుండి చాలా ఖాతాలు వచ్చినందున మీ నమోదును తనిఖీ చేయాలి. పూర్తయ్యాక తెలియజేస్తాం.",
    },
    "account_released": {
        "en": "✅ Your account has been checked and is now active.",
        "kn": "✅ ನಿಮ್ಮ ಖಾತೆಯನ್ನು ಪರಿಶೀಲಿಸಲಾಗಿದೆ, ಈಗ ಸಕ್ರಿಯವಾಗಿದೆ.",
        "hi": "✅ आपके खाते की जांच हो गई है और वह अब चालू है।",
        "ta": "✅ உங்கள் கணக்கு சரிபார்க்கப்பட்டு இப்போது செயலில் உள்ளது.",
        "te": "✅ మీ ఖాతా తనిఖీ పూర్తయింది, ఇప్పుడు యాక్టివ్‌గా ఉంది.",
    },
    "already_onboarded": {
        "en": "✅ You're already registered! Type STATUS to check your cover.",
        "kn": "✅ ನೀವು ಈಗಾಗಲೇ ನೋಂದಾಯಿತರಾಗಿದ್ದೀರಿ! STATUS ಟೈಪ್ ಮಾಡಿ ಕವರೇಜ್ ಪರಿಶೀಲಿಸಿ.",
        "hi": "✅ आप पहले से पंजीकृत हैं! STATUS टाइप करके कवरेज जांचें।",
        "ta": "✅ நீங்கள் ஏற்கனவே பதிவுசெய்யப்பட்டுள்ளீர்கள்! STATUS என்று தட்டச்சு செய்து பாதுகாப்பை சரிபார்க்கவும்.",
        "te": "✅ మీరు ఇప్పటికే నమోదు చేయబడ్డారు! STATUS టైప్ చేసి కవరేజ్ చెక్ చేయండి.",
    },
    "not_registered": {
        "en": "You're not registered yet. Send JOIN to start.",
        "kn": "ನೀವು ಇನ್ನೂ ನೋಂದಾಯಿಸಿಲ್ಲ. ಪ್ರಾರಂಭಿಸಲು JOIN ಕಳುಹಿಸಿ.",
        "hi": "आप अभी पंजीकृत नहीं हैं। शुरू करने के लिए JOIN भेजें।",
        "ta": "நீங்கள் இன்னும் பதிவு செய்யவில்லை. தொடங்க JOIN அனுப்பவும்.",
        "te": "మీరు ఇంకా నమోదు కాలేదు. ప్రారంభించడానికి JOIN పంపండి.",
    },
    "invalid_choice": {
        "en": "❌ Please choose one of the options.",
        "kn": "❌ ದಯವಿಟ್ಟು ಒಂದು ಆಯ್ಕೆಯನ್ನು ಆರಿಸಿ.",
        "hi": "❌ कृपया दिए गए विकल्पों में से एक चुनें।",
        "ta": "❌ கொடுக்கப்பட்ட விருப்பங்களில் ஒன்றைத் தேர்ந்தெடுக்கவும்.",
        "te": "❌ దయచేసి ఇచ్చిన ఎంపికలలో ఒకటి ఎంచుకోండి.",
    },
    "invalid_id": {
        "en": "❌ The ID number needs exactly 12 digits.",
        "kn": "❌ ಗುರುತಿನ ಸಂಖ್ಯೆಯಲ್ಲಿ ಸರಿಯಾಗಿ 12 ಅಂಕಿಗಳಿರಬೇಕು.",
        "hi": "❌ पहचान नंबर में ठीक 12 अंक होने चाहिए।",
        "ta": "❌ அடையாள எண்ணில் சரியாக 12 இலக்கங்கள் இருக்க வேண்டும்.",
        "te": "❌ గుర్తింపు సంఖ్యలో సరిగ్గా 12 అంకెలు ఉండాలి.",
    },
    "invalid_upi": {
        "en": "❌ That doesn't look like a UPI ID. It should look like ravi@upi.",
        "kn": "❌ ಇದು UPI ID ರೀತಿ ಕಾಣುತ್ತಿಲ್ಲ. ravi@upi ರೀತಿ ಇರಬೇಕು.",
        "hi": "❌ यह UPI ID सही नहीं लगता। यह ravi@upi जैसा होना चाहिए।",
        "ta": "❌ இது UPI ID போல் இல்லை. ravi@upi போல் இருக்க வேண்டும்.",
        "te": "❌ ఇది UPI ID లా లేదు. ravi@upi లా ఉండాలి.",
    },
    "invalid_pincode": {
        "en": "❌ We don't cover {bad} yet. Areas near you: {known}",
        "kn": "❌ {bad} ನಲ್ಲಿ ಇನ್ನೂ ಸೇವೆ ಇಲ್ಲ. ಲಭ್ಯವಿರುವ ಪ್ರದೇಶಗಳು: {known}",
        "hi": "❌ {bad} में अभी सेवा नहीं है। उपलब्ध इलाके: {known}",
        "ta": "❌ {bad} பகுதியில் இன்னும் சேவை இல்லை. கிடைக்கும் பகுதிகள்: {known}",
        "te": "❌ {bad} లో ఇంకా సేవ లేదు. అందుబాటులో ఉన్న ప్రాంతాలు: {known}",
    },
    "disruption_alert": {
        "en": "🚨 Disruption in {area} (score {dci}/100).\nYour cover is active. Your payout is worked out when the disruption ends.",
        "kn": "🚨 {area} ನಲ್ಲಿ ಅಡಚಣೆ (ಸ್ಕೋರ್ {dci}/100).\nನಿಮ್ಮ ಕವರೇಜ್ ಸಕ್ರಿಯವಾಗಿದೆ. ಅಡಚಣೆ ಮುಗಿದಾಗ ಪಾವತಿ ಲೆಕ್ಕ ಹಾಕಲಾಗುವುದು.",
        "hi": "🚨 {area} में बाधा (स्कोर {dci}/100)।\nआपकी कवरेज चालू है। बाधा खत्म होने पर भुगतान की गणना होगी।",
        "ta": "🚨 {area} பகுதியில் இடையூறு (மதிப்பெண் {dci}/100).\nஉங்கள் பாதுகாப்பு செயலில் உள்ளது. இடையூறு முடிந்ததும் தொகை கணக்கிடப்படும்.",
        "te": "🚨 {area} లో అంతరాయం (స్కోర్ {dci}/100).\nమీ కవరేజ్ యాక్టివ్‌గా ఉంది. అంతరాయం ముగిశాక చెల్లింపు లెక్కించబడుతుంది.",
    },
    "payout_sent": {
        "en": "💸 ₹{amount} sent to {upi}. Ref: {ref}.\nYour income is protected. 🛡️",
        "kn": "💸 ₹{amount} {upi} ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ. Ref: {ref}.\nನಿಮ್ಮ ಆದಾಯ ಸುರಕ್ಷಿತ. 🛡️",
        "hi": "💸 ₹{amount} {upi} में भेज दिया गया। Ref: {ref}.\nआपकी कमाई सुरक्षित है। 🛡️",
        "ta": "💸 ₹{amount} {upi} க்கு அனுப்பப்பட்டது. Ref: {ref}.\nஉங்கள் வருமானம் பாதுகாக்கப்பட்டுள்ளது. 🛡️",
        "te": "💸 ₹{amount} {upi} కి పంపబడింది. Ref: {ref}.\nమీ సంపాదన రక్షించబడింది. 🛡️",
    },
    "payout_partial": {
        "en": "Your claim needs a quick check, so ₹{amount} (half) is being sent now. The rest follows within 48 hours if all is well. You don't need to do anything.",
        "kn": "ನಿಮ್ಮ ಕ್ಲೈಮ್ ಪರಿಶೀಲನೆಯಲ್ಲಿದೆ, ಆದ್ದರಿಂದ ಈಗ ₹{amount} (ಅರ್ಧ) ಕಳುಹಿಸಲಾಗುತ್ತಿದೆ. ಎಲ್ಲವೂ ಸರಿಯಿದ್ದರೆ ಉಳಿದದ್ದು 48 ಗಂಟೆಗಳಲ್ಲಿ ಬರುತ್ತದೆ. ನೀವು ಏನೂ ಮಾಡಬೇಕಿಲ್ಲ.",
        "hi": "आपके क्लेम की जांच हो रही है, इसलिए अभी ₹{amount} (आधा) भेजा जा रहा है। सब ठीक रहा तो बाकी 48 घंटों में आएगा। आपको कुछ नहीं करना है।",
        "ta": "உங்கள் கோரிக்கை சரிபார்க்கப்படுகிறது, எனவே இப்போது ₹{amount} (பாதி) அனுப்பப்படுகிறது. எல்லாம் சரியாக இருந்தால் மீதி 48 மணி நேரத்தில் வரும். நீங்கள் எதுவும் செய்ய வேண்டாம்.",
        "te": "మీ క్లెయిమ్ తనిఖీలో ఉంది, కాబట్టి ఇప్పుడు ₹{amount} (సగం) పంపుతున్నాం. అన్నీ సరిగ్గా ఉంటే మిగిలింది 48 గంటల్లో వస్తుంది. మీరు ఏమీ చేయనవసరం లేదు.",
    },
    "claim_blocked": {
        "en": "⚠️ We couldn't pay this claim: {reason}.\nIf this is wrong, reply APPEAL and what happened within 48 hours.",
        "kn": "⚠️ ಈ ಕ್ಲೈಮ್ ಪಾವತಿಸಲಾಗಲಿಲ್ಲ: {reason}.\nಇದು ತಪ್ಪಾಗಿದ್ದರೆ, 48 ಗಂಟೆಗಳೊಳಗೆ APPEAL ಎಂದು ಬರೆದು ಏನಾಯಿತು ಎಂದು ತಿಳಿಸಿ.",
        "hi": "⚠️ हम यह क्लेम नहीं दे सके: {reason}.\nअगर यह गलत है, तो 48 घंटों में APPEAL लिखकर बताएं कि क्या हुआ।",
        "ta": "⚠️ இந்த கோரிக்கைக்கு பணம் தர முடியவில்லை: {reason}.\nஇது தவறு என்றால், 48 மணி நேரத்திற்குள் APPEAL என்று எழுதி நடந்ததை சொல்லவும்.",
        "te": "⚠️ ఈ క్లెయిమ్ చెల్లించలేకపోయాం: {reason}.\nఇది తప్పు అయితే, 48 గంటల్లో APPEAL అని రాసి ఏం జరిగిందో చెప్పండి.",
    },
    "upi_failed": {
        "en": "⚠️ We couldn't send ₹{amount} to {upi}. Please reply with your correct UPI ID within 48 hours, or this payout lapses.",
        "kn": "⚠️ ₹{amount} {upi} ಗೆ ಕಳುಹಿಸಲಾಗಲಿಲ್ಲ. 48 ಗಂಟೆಗಳೊಳಗೆ ಸರಿಯಾದ UPI ID ಕಳುಹಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಈ ಪಾವತಿ ರದ್ದಾಗುತ್ತದೆ.",
        "hi": "⚠️ ₹{amount} {upi} में नहीं भेज सके। 48 घंटों में सही UPI ID भेजें, नहीं तो यह भुगतान रद्द हो जाएगा।",
        "ta": "⚠️ ₹{amount} {upi} க்கு அனுப்ப முடியவில்லை. 48 மணி நேரத்திற்குள் சரியான UPI ID அனுப்பவும், இல்லையெனில் இந்த தொகை ரத்தாகும்.",
        "te": "⚠️ ₹{amount} {upi} కి పంపలేకపోయాం. 48 గంటల్లో సరైన UPI ID పంపండి, లేకపోతే ఈ చెల్లింపు రద్దవుతుంది.",
    },
    "upi_updated": {
        "en": "✅ UPI ID updated. {count} waiting payout(s) will be sent again now.",
        "kn": "✅ UPI ID ನವೀಕರಿಸಲಾಗಿದೆ. ಬಾಕಿ ಇರುವ {count} ಪಾವತಿಗಳನ್ನು ಈಗ ಮತ್ತೆ ಕಳುಹಿಸಲಾಗುತ್ತದೆ.",
        "hi": "✅ UPI ID बदल दिया गया। रुके हुए {count} भुगतान अभी फिर भेजे जाएंगे।",
        "ta": "✅ UPI ID மாற்றப்பட்டது. காத்திருக்கும் {count} தொகைகள் இப்போது மீண்டும் அனுப்பப்படும்.",
        "te": "✅ UPI ID మార్చబడింది. ఆగిన {count} చెల్లింపులు ఇప్పుడు మళ్లీ పంపబడతాయి.",
    },
    "renewal_reminder": {
        "en": "⏰ Your cover ends at {until}. Reply RENEW to stay protected next week.",
        "kn": "⏰ ನಿಮ್ಮ ರಕ್ಷಣೆ {until} ಕ್ಕೆ ಮುಗಿಯುತ್ತದೆ. ಮುಂದಿನ ವಾರವೂ ರಕ್ಷಣೆಗಾಗಿ RENEW ಕಳುಹಿಸಿ.",
        "hi": "⏰ आपकी सुरक्षा {until} को खत्म होती है। अगले हफ्ते के लिए RENEW भेजें।",
        "ta": "⏰ உங்கள் பாதுகாப்பு {until} அன்று முடிகிறது. அடுத்த வாரத்திற்கு RENEW அனுப்பவும்.",
        "te": "⏰ మీ రక్షణ {until} కి ముగుస్తుంది. వచ్చే వారం కోసం RENEW పంపండి.",
    },
    "renewed": {
        "en": "✅ Renewed. {plan} (₹{price}) covers you from {start} to {end}.",
        "kn": "✅ ನವೀಕರಿಸಲಾಗಿದೆ. {plan} (₹{price}) ರಕ್ಷಣೆ {start} ರಿಂದ {end} ವರೆಗೆ.",
        "hi": "✅ नवीनीकरण हो गया। {plan} (₹{price}) की सुरक्षा {start} से {end} तक है।",
        "ta": "✅ புதுப்பிக்கப்பட்டது. {plan} (₹{price}) பாதுகாப்பு {start} முதல் {end} வரை.",
        "te": "✅ రెన్యూ అయింది. {plan} (₹{price}) రక్షణ {start} నుండి {end} వరకు.",
    },
    "already_renewed": {
        "en": "You've already paid for next week.",
        "kn": "ಮುಂದಿನ ವಾರಕ್ಕೆ ನೀವು ಈಗಾಗಲೇ ಪಾವತಿಸಿದ್ದೀರಿ.",
        "hi": "आप अगले हफ्ते का पेमेंट पहले ही कर चुके हैं।",
        "ta": "அடுத்த வாரத்திற்கு நீங்கள் ஏற்கனவே கட்டணம் செலுத்திவிட்டீர்கள்.",
        "te": "వచ్చే వారానికి మీరు ఇప్పటికే చెల్లించారు.",
    },
    "status_response": {
        "en": "📊 {area} ({pin}):\nDisruption score: {dci}/100\nCover: {plan}, until {until}\nShift: {shift}\nGigScore: {score}",
        "kn": "📊 {area} ({pin}):\nಅಡಚಣೆ ಸ್ಕೋರ್: {dci}/100\nರಕ್ಷಣೆ: {plan}, {until} ವರೆಗೆ\nಶಿಫ್ಟ್: {shift}\nGigScore: {score}",
        "hi": "📊 {area} ({pin}):\nबाधा स्कोर: {dci}/100\nसुरक्षा: {plan}, {until} तक\nशिफ्ट: {shift}\nGigScore: {score}",
        "ta": "📊 {area} ({pin}):\nஇடையூறு மதிப்பெண்: {dci}/100\nபாதுகாப்பு: {plan}, {until} வரை\nஷிப்ட்: {shift}\nGigScore: {score}",
        "te": "📊 {area} ({pin}):\nఅంతరాయ స్కోర్: {dci}/100\nరక్షణ: {plan}, {until} వరకు\nషిఫ్ట్: {shift}\nGigScore: {score}",
    },
    "status_no_cover": {
        "en": "📊 {area} ({pin}):\nDisruption score: {dci}/100\nYou have no active cover. Reply RENEW to buy a week.",
        "kn": "📊 {area} ({pin}):\nಅಡಚಣೆ ಸ್ಕೋರ್: {dci}/100\nನಿಮಗೆ ಸಕ್ರಿಯ ರಕ್ಷಣೆ ಇಲ್ಲ. ಒಂದು ವಾರಕ್ಕೆ RENEW ಕಳುಹಿಸಿ.",
        "hi": "📊 {area} ({pin}):\nबाधा स्कोर: {dci}/100\nआपकी कोई सुरक्षा चालू नहीं है। एक हफ्ते के लिए RENEW भेजें।",
        "ta": "📊 {area} ({pin}):\nஇடையூறு மதிப்பெண்: {dci}/100\nஉங்களுக்கு செயலில் உள்ள பாதுகாப்பு இல்லை. ஒரு வாரத்திற்கு RENEW அனுப்பவும்.",
        "te": "📊 {area} ({pin}):\nఅంతరాయ స్కోర్: {dci}/100\nమీకు యాక్టివ్ రక్షణ లేదు. ఒక వారానికి RENEW పంపండి.",
    },
    "area_risk": {
        "en": "{area}: disruption score {dci}/100.",
        "kn": "{area}: ಅಡಚಣೆ ಸ್ಕೋರ್ {dci}/100.",
        "hi": "{area}: बाधा स्कोर {dci}/100।",
        "ta": "{area}: இடையூறு மதிப்பெண் {dci}/100.",
        "te": "{area}: అంతరాయ స్కోరు {dci}/100.",
    },
    "week_report": {
        "en": "Last 7 days: ₹{paid} paid to you.",
        "kn": "ಕಳೆದ 7 ದಿನ: ನಿಮಗೆ ₹{paid} ಪಾವತಿಸಲಾಗಿದೆ.",
        "hi": "पिछले 7 दिन: आपको ₹{paid} मिले।",
        "ta": "கடந்த 7 நாட்கள்: உங்களுக்கு ₹{paid} செலுத்தப்பட்டது.",
        "te": "గత 7 రోజులు: మీకు ₹{paid} చెల్లించబడింది.",
    },
    "shift_updated": {
        "en": "✅ Shift updated.",
        "kn": "✅ ಶಿಫ್ಟ್ ನವೀಕರಿಸಲಾಗಿದೆ.",
        "hi": "✅ शिफ्ट बदल दी गई है।",
        "ta": "✅ ஷிப்ட் மாற்றப்பட்டது.",
        "te": "✅ షిఫ్ట్ మార్చబడింది.",
    },
    "language_updated": {
        "en": "✅ Language changed to English.",
        "kn": "✅ ಭಾಷೆ ಕನ್ನಡಕ್ಕೆ ಬದಲಾಗಿದೆ.",
        "hi": "✅ भाषा हिंदी में बदल गई है।",
        "ta": "✅ மொழி தமிழுக்கு மாற்றப்பட்டது.",
        "te": "✅ భాష తెలుగుకు మార్చబడింది.",
    },
    "profile_link": {
        "en": "📱 Your profile:\n{url}\nThis link works for 7 days. Don't share it.",
        "kn": "📱 ನಿಮ್ಮ ಪ್ರೊಫೈಲ್:\n{url}\nಈ ಲಿಂಕ್ 7 ದಿನ ಕೆಲಸ ಮಾಡುತ್ತದೆ. ಯಾರಿಗೂ ಕೊಡಬೇಡಿ.",
        "hi": "📱 आपकी प्रोफाइल:\n{url}\nयह लिंक 7 दिन चलेगा। इसे किसी को न दें।",
        "ta": "📱 உங்கள் சுயவிவரம்:\n{url}\nஇந்த இணைப்பு 7 நாட்கள் செயல்படும். யாருடனும் பகிர வேண்டாம்.",
        "te": "📱 మీ ప్రొఫైల్:\n{url}\nఈ లింక్ 7 రోజులు పనిచేస్తుంది. ఎవరికీ ఇవ్వకండి.",
    },
    "history_link": {
        "en": "💰 Your payouts:\n{url}\nThis link works for 7 days. Don't share it.",
        "kn": "💰 ನಿಮ್ಮ ಪಾವತಿಗಳು:\n{url}\nಈ ಲಿಂಕ್ 7 ದಿನ ಕೆಲಸ ಮಾಡುತ್ತದೆ. ಯಾರಿಗೂ ಕೊಡಬೇಡಿ.",
        "hi": "💰 आपके भुगतान:\n{url}\nयह लिंक 7 दिन चलेगा। इसे किसी को न दें।",
        "ta": "💰 உங்கள் தொகைகள்:\n{url}\nஇந்த இணைப்பு 7 நாட்கள் செயல்படும். யாருடனும் பகிர வேண்டாம்.",
        "te": "💰 మీ చెల్లింపులు:\n{url}\nఈ లింక్ 7 రోజులు పనిచేస్తుంది. ఎవరికీ ఇవ్వకండి.",
    },
    "start_link": {
        "en": "🚀 Your shift has started. Open this to share your location, so claims are paid without a check:\n{url}\nSend STOP when you finish.",
        "kn": "🚀 ನಿಮ್ಮ ಶಿಫ್ಟ್ ಶುರುವಾಗಿದೆ. ಪರಿಶೀಲನೆ ಇಲ್ಲದೆ ಪಾವತಿಗಾಗಿ ಇದನ್ನು ತೆರೆದು ಸ್ಥಳ ಹಂಚಿಕೊಳ್ಳಿ:\n{url}\nಮುಗಿದಾಗ STOP ಕಳುಹಿಸಿ.",
        "hi": "🚀 आपकी शिफ्ट शुरू हो गई है। बिना जांच के भुगतान के लिए इसे खोलकर लोकेशन दें:\n{url}\nखत्म होने पर STOP भेजें।",
        "ta": "🚀 உங்கள் ஷிப்ட் தொடங்கியது. சரிபார்ப்பின்றி பணம் பெற இதைத் திறந்து இருப்பிடத்தைப் பகிரவும்:\n{url}\nமுடிந்ததும் STOP அனுப்பவும்.",
        "te": "🚀 మీ షిఫ్ట్ మొదలైంది. తనిఖీ లేకుండా చెల్లింపు కోసం దీన్ని తెరిచి లొకేషన్ ఇవ్వండి:\n{url}\nముగిశాక STOP పంపండి.",
    },
    "shift_stopped": {
        "en": "🏁 Your shift has ended and location sharing has stopped.",
        "kn": "🏁 ನಿಮ್ಮ ಶಿಫ್ಟ್ ಮುಗಿದಿದೆ, ಸ್ಥಳ ಹಂಚಿಕೆ ನಿಂತಿದೆ.",
        "hi": "🏁 आपकी शिफ्ट खत्म हो गई है और लोकेशन शेयर होना बंद हो गया है।",
        "ta": "🏁 உங்கள் ஷிப்ட் முடிந்தது, இருப்பிடப் பகிர்வு நிறுத்தப்பட்டது.",
        "te": "🏁 మీ షిఫ్ట్ ముగిసింది, లొకేషన్ షేరింగ్ ఆగింది.",
    },
    "not_working": {
        "en": "You haven't started a shift. Send START when you begin work.",
        "kn": "ನೀವು ಶಿಫ್ಟ್ ಶುರು ಮಾಡಿಲ್ಲ. ಕೆಲಸ ಶುರುವಾದಾಗ START ಕಳುಹಿಸಿ.",
        "hi": "आपने शिफ्ट शुरू नहीं की है। काम शुरू होने पर START भेजें।",
        "ta": "நீங்கள் ஷிப்டைத் தொடங்கவில்லை. வேலை தொடங்கும்போது START அனுப்பவும்.",
        "te": "మీరు షిఫ్ట్ మొదలుపెట్టలేదు. పని మొదలైనప్పుడు START పంపండి.",
    },
    "appeal_received": {
        "en": "✅ Appeal received. We'll look at it within 48 hours.",
        "kn": "✅ ಮನವಿ ಸ್ವೀಕರಿಸಲಾಗಿದೆ. 48 ಗಂಟೆಗಳಲ್ಲಿ ಪರಿಶೀಲಿಸುತ್ತೇವೆ.",
        "hi": "✅ अपील मिल गई। हम 48 घंटों में इसे देखेंगे।",
        "ta": "✅ மேல்முறையீடு பெறப்பட்டது. 48 மணி நேரத்தில் பரிசீலிப்போம்.",
        "te": "✅ అప్పీల్ అందింది. 48 గంటల్లో పరిశీలిస్తాం.",
    },
    "appeal_none": {
        "en": "There's no refused claim from the last 48 hours to appeal.",
        "kn": "ಕಳೆದ 48 ಗಂಟೆಗಳಲ್ಲಿ ಮನವಿ ಮಾಡಲು ತಿರಸ್ಕೃತ ಕ್ಲೈಮ್ ಇಲ್ಲ.",
        "hi": "पिछले 48 घंटों में अपील के लिए कोई अस्वीकृत क्लेम नहीं है।",
        "ta": "கடந்த 48 மணி நேரத்தில் மேல்முறையீடு செய்ய மறுக்கப்பட்ட கோரிக்கை இல்லை.",
        "te": "గత 48 గంటల్లో అప్పీల్ చేయడానికి తిరస్కరించిన క్లెయిమ్ లేదు.",
    },
    "appeal_accepted": {
        "en": "✅ Your appeal was accepted. The money is on its way.",
        "kn": "✅ ನಿಮ್ಮ ಮನವಿ ಒಪ್ಪಿಕೊಳ್ಳಲಾಗಿದೆ. ಹಣ ಬರುತ್ತಿದೆ.",
        "hi": "✅ आपकी अपील मान ली गई है। पैसा आ रहा है।",
        "ta": "✅ உங்கள் மேல்முறையீடு ஏற்கப்பட்டது. பணம் வந்துகொண்டிருக்கிறது.",
        "te": "✅ మీ అప్పీల్ అంగీకరించబడింది. డబ్బు వస్తోంది.",
    },
    "appeal_rejected": {
        "en": "Your appeal was reviewed and the decision stays the same.",
        "kn": "ನಿಮ್ಮ ಮನವಿಯನ್ನು ಪರಿಶೀಲಿಸಲಾಗಿದೆ, ನಿರ್ಧಾರ ಬದಲಾಗಿಲ್ಲ.",
        "hi": "आपकी अपील की जांच हुई और फैसला वही रहेगा।",
        "ta": "உங்கள் மேல்முறையீடு பரிசீலிக்கப்பட்டது, முடிவில் மாற்றமில்லை.",
        "te": "మీ అప్పీల్ పరిశీలించబడింది, నిర్ణయం మారలేదు.",
    },
    "login_code": {
        "en": "🔑 Your GigKavach login code is {code}. It works for 2 minutes. Don't share it.",
        "kn": "🔑 ನಿಮ್ಮ GigKavach ಲಾಗಿನ್ ಕೋಡ್ {code}. ಇದು 2 ನಿಮಿಷ ಕೆಲಸ ಮಾಡುತ್ತದೆ. ಯಾರಿಗೂ ಕೊಡಬೇಡಿ.",
        "hi": "🔑 आपका GigKavach लॉगिन कोड {code} है। यह 2 मिनट चलेगा। इसे किसी को न दें।",
        "ta": "🔑 உங்கள் GigKavach உள்நுழைவு குறியீடு {code}. இது 2 நிமிடம் செயல்படும். யாருடனும் பகிர வேண்டாம்.",
        "te": "🔑 మీ GigKavach లాగిన్ కోడ్ {code}. ఇది 2 నిమిషాలు పనిచేస్తుంది. ఎవరికీ ఇవ్వకండి.",
    },
    "move_requested": {
        "en": "✅ Request received. An admin will check it before moving your account to this number.",
        "kn": "✅ ವಿನಂತಿ ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ಖಾತೆಯನ್ನು ಈ ಸಂಖ್ಯೆಗೆ ಬದಲಿಸುವ ಮೊದಲು ಅಡ್ಮಿನ್ ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
        "hi": "✅ अनुरोध मिल गया। खाता इस नंबर पर लाने से पहले एडमिन जांच करेंगे।",
        "ta": "✅ கோரிக்கை பெறப்பட்டது. கணக்கை இந்த எண்ணுக்கு மாற்றும் முன் நிர்வாகி சரிபார்ப்பார்.",
        "te": "✅ అభ్యర్థన అందింది. ఖాతాను ఈ నంబర్‌కు మార్చే ముందు అడ్మిన్ తనిఖీ చేస్తారు.",
    },
    "help": {
        "en": "GigKavach commands:\n• START: begin work\n• STOP: end work\n• STATUS: your area and cover\n• RISK: what is happening in your area\n• REPORT: your last 7 days\n• RENEW: pay for next week\n• SHIFT: change working hours\n• LANG: change language\n• PROFILE: your details\n• HISTORY: your payouts\n• APPEAL: question a decision",
        "kn": "GigKavach ಆಜ್ಞೆಗಳು:\n• START: ಕೆಲಸ ಪ್ರಾರಂಭಿಸಿ\n• STOP: ಕೆಲಸ ನಿಲ್ಲಿಸಿ\n• STATUS: ಪ್ರದೇಶ ಮತ್ತು ರಕ್ಷಣೆ\n• RENEW: ಮುಂದಿನ ವಾರಕ್ಕೆ ಪಾವತಿಸಿ\n• SHIFT: ಕೆಲಸದ ಸಮಯ ಬದಲಿಸಿ\n• LANG: ಭಾಷೆ ಬದಲಿಸಿ\n• PROFILE: ನಿಮ್ಮ ವಿವರಗಳು\n• HISTORY: ನಿಮ್ಮ ಪಾವತಿಗಳು\n• APPEAL: ನಿರ್ಧಾರವನ್ನು ಪ್ರಶ್ನಿಸಿ",
        "hi": "GigKavach कमांड:\n• START: काम शुरू करें\n• STOP: काम बंद करें\n• STATUS: इलाका और सुरक्षा\n• RENEW: अगले हफ्ते का पेमेंट\n• SHIFT: काम का समय बदलें\n• LANG: भाषा बदलें\n• PROFILE: आपकी जानकारी\n• HISTORY: आपके भुगतान\n• APPEAL: फैसले पर सवाल करें",
        "ta": "GigKavach கட்டளைகள்:\n• START: வேலையைத் தொடங்கு\n• STOP: வேலையை நிறுத்து\n• STATUS: பகுதி மற்றும் பாதுகாப்பு\n• RENEW: அடுத்த வாரக் கட்டணம்\n• SHIFT: வேலை நேரத்தை மாற்று\n• LANG: மொழியை மாற்று\n• PROFILE: உங்கள் விவரங்கள்\n• HISTORY: உங்கள் தொகைகள்\n• APPEAL: முடிவை எதிர்த்து கேள்",
        "te": "GigKavach కమాండ్లు:\n• START: పని ప్రారంభించు\n• STOP: పని ఆపు\n• STATUS: ప్రాంతం మరియు రక్షణ\n• RENEW: వచ్చే వారం చెల్లింపు\n• SHIFT: పని సమయం మార్చు\n• LANG: భాష మార్చు\n• PROFILE: మీ వివరాలు\n• HISTORY: మీ చెల్లింపులు\n• APPEAL: నిర్ణయాన్ని ప్రశ్నించు",
    },
}

_SHIFTS = {
    "en": ("Morning", "Day", "Night", "Flexible"), "kn": ("ಬೆಳಿಗ್ಗೆ", "ಹಗಲು", "ರಾತ್ರಿ", "ಯಾವುದಾದರೂ"),
    "hi": ("सुबह", "दिन", "रात", "कभी भी"), "ta": ("காலை", "பகல்", "இரவு", "நெகிழ்வான"),
    "te": ("ఉదయం", "పగలు", "రాత్రి", "ఎప్పుడైనా"),
}
SHIFT_ORDER = ("morning", "day", "night", "flexible")


def shift_name(shift: str, language: str) -> str:
    return _SHIFTS[language][SHIFT_ORDER.index(shift)]


def _numbered(labels):
    return [{"label": label, "send": str(i)} for i, label in enumerate(labels, 1)]


def _buttons(kind: str, language: str) -> list[dict]:
    say = lambda *words: [{"label": w, "send": w} for w in words]
    return {
        "welcome": lambda: _numbered(LANGUAGE_NAMES.values()),
        "ask_platform": lambda: _numbered(("Zomato", "Swiggy")),
        "ask_shift": lambda: _numbered(_SHIFTS[language]),
        "ask_plan": lambda: _numbered(("Basic", "Plus", "Pro")),
        "ask_payment": lambda: say("PAY"),
        "not_registered": lambda: say("JOIN"),
        "renewal_reminder": lambda: say("RENEW"),
        "status_no_cover": lambda: say("RENEW"),
        "onboarding_complete": lambda: say("STATUS", "START", "HELP"),
        "claim_blocked": lambda: say("APPEAL"),
        "start_link": lambda: say("STOP"),
        "help": lambda: say("STATUS", "START", "HISTORY"),
    }.get(kind, list)()


def render(kind: str, language: str, **values) -> tuple[str, list[dict]]:
    options = TEXTS[kind]
    return options.get(language, options["en"]).format(**values), _buttons(kind, language)

/**
 * StockAI Localization Engine
 */

const Locales = {
    en: {
        welcome: "Welcome to StockAI Enterprise Intelligence Room",
        terminal_init: "Terminal Initialized",
        realtime_feed_active: "Real-time telemetry feed active.",
        theme_toggled: "Theme Toggled",
        theme_loaded: "Successfully loaded standard mode.",
        nav_dashboard: "Dashboard",
        nav_registry: "Assets Registry",
        nav_models: "AI Models Arena",
        nav_automation: "Automation & Trading Bots",
        nav_alerts: "AI Alerts Ledger",
        nav_system: "System Status & Latency"
    },
    hi: {
        welcome: "स्टॉकएआई एंटरप्राइज इंटेलिजेंस रूम में आपका स्वागत है",
        terminal_init: "टर्मिनल इनिशियलाइज़्ड",
        realtime_feed_active: "रियल-टाइम टेलीमेट्री फीड सक्रिय।",
        theme_toggled: "थीम टॉगल किया गया",
        theme_loaded: "सफलतापूर्वक मानक मोड लोड किया गया।",
        nav_dashboard: "डैशबोर्ड",
        nav_registry: "एसेट रजिस्ट्री",
        nav_models: "एआई मॉडल अखाड़ा",
        nav_automation: "स्वचालन और ट्रेडिंग बॉट",
        nav_alerts: "एआई अलर्ट लेज़र",
        nav_system: "सिस्टम स्थिति और विलंबता"
    },
    ar: {
        welcome: "مرحبًا بكم في غرفة استخبارات StockAI",
        terminal_init: "تم تهيئة المحطة",
        realtime_feed_active: "تغذية القياس عن بعد في الوقت الحقيقي نشطة.",
        theme_toggled: "تم تبديل السمة",
        theme_loaded: "تم تحميل الوضع القياسي بنجاح.",
        nav_dashboard: "لوحة القيادة",
        nav_registry: "سجل الأصول",
        nav_models: "ساحة نماذج الذكاء الاصطناعي",
        nav_automation: "الأتمتة وروبوتات التداول",
        nav_alerts: "دفتر تنبيهات الذكاء الاصطناعي",
        nav_system: "حالة النظام وزمن الوصول"
    }
};

let currentLang = 'en';

function t(key) {
    return Locales[currentLang][key] || key;
}

function setLanguage(lang) {
    if (Locales[lang]) {
        currentLang = lang;
        if (lang === 'ar') {
            document.documentElement.dir = 'rtl';
        } else {
            document.documentElement.dir = 'ltr';
        }
        // In a real app, we would trigger a re-render or reload.
        console.log(`Language set to ${lang}`);
    }
}

// Auto-detect language from browser if possible
const browserLang = navigator.language.split('-')[0];
if (Locales[browserLang]) {
    setLanguage(browserLang);
}

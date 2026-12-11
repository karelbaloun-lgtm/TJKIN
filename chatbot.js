/* =========================================
   KIN Asistent – chatbot widget
   Volán přes initChatbot() z komponenty.js
   ========================================= */

function initChatbot() {
    if (document.getElementById('kin-chat-widget')) return;

    // ── CSS ──
    const style = document.createElement('style');
    style.textContent = `
    #kin-chat-widget * { box-sizing: border-box; margin: 0; padding: 0; }

    #kin-chat-widget {
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 9999;
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 12px;
        font-family: 'Barlow', 'Segoe UI', sans-serif;
        transition: transform 0.35s cubic-bezier(0.4, 0, 0.2, 1),
                    opacity  0.35s cubic-bezier(0.4, 0, 0.2, 1);
    }
    #kin-chat-widget.skryty-scroll {
        transform: translateX(calc(100% + 32px));
        opacity: 0;
    }

    #kin-chat-window {
        width: 340px;
        max-height: 520px;
        background: #fff;
        border-radius: 20px;
        box-shadow: 0 16px 48px rgba(211,47,47,0.22), 0 4px 12px rgba(0,0,0,0.08);
        display: flex;
        flex-direction: column;
        overflow: hidden;
        border: none;
        transform-origin: bottom right;
        animation: kinChatPopIn 0.28s cubic-bezier(0.34,1.56,0.64,1) both;
    }

    @keyframes kinChatPopIn {
        from { opacity: 0; transform: scale(0.85); }
        to   { opacity: 1; transform: scale(1); }
    }

    #kin-chat-window.skryto {
        display: none !important;
    }

    .kin-chat-header {
        background: linear-gradient(160deg, #7b1313 0%, #c62828 45%, #d32f2f 100%);
        padding: 14px 16px;
        display: flex;
        align-items: center;
        gap: 10px;
        flex-shrink: 0;
    }

    .kin-chat-avatar {
        width: 38px; height: 38px;
        background: #fbc02d;
        border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        font-family: 'Barlow Condensed', 'Segoe UI', sans-serif;
        font-weight: 800;
        font-size: 1.15rem;
        color: #7b1313;
        flex-shrink: 0;
        box-shadow: 0 2px 10px rgba(0,0,0,0.25);
        letter-spacing: -0.02em;
    }

    .kin-chat-header-info { flex: 1; min-width: 0; }

    .kin-chat-name {
        font-family: 'Barlow Condensed', 'Segoe UI', sans-serif;
        font-size: 1.05rem;
        font-weight: 700;
        color: #fff;
        letter-spacing: 0.02em;
        text-transform: uppercase;
    }

    .kin-chat-status {
        font-size: 0.72rem;
        color: rgba(255,255,255,0.78);
        display: flex;
        align-items: center;
        gap: 4px;
    }

    .kin-status-dot {
        width: 6px; height: 6px;
        background: #69f0ae;
        border-radius: 50%;
        display: inline-block;
    }

    .kin-chat-close {
        background: none;
        border: none;
        color: rgba(255,255,255,0.8);
        font-size: 1.2rem;
        cursor: pointer;
        padding: 2px 4px;
        line-height: 1;
    }
    .kin-chat-close:hover { color: #fff; }

    .kin-chat-messages {
        flex: 1;
        overflow-y: auto;
        padding: 16px 14px;
        display: flex;
        flex-direction: column;
        gap: 10px;
        scroll-behavior: smooth;
        background: #fff;
    }

    .kin-chat-messages::-webkit-scrollbar { width: 4px; }
    .kin-chat-messages::-webkit-scrollbar-thumb { background: rgba(211,47,47,0.15); border-radius: 4px; }

    .kin-msg { display: flex; gap: 8px; align-items: flex-end; max-width: 88%; }
    .kin-msg.bot  { align-self: flex-start; }
    .kin-msg.user { align-self: flex-end; flex-direction: row-reverse; }

    .kin-msg-avatar {
        width: 28px; height: 28px;
        background: #fbc02d;
        border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        font-family: 'Barlow Condensed', 'Segoe UI', sans-serif;
        font-weight: 800;
        font-size: 0.65rem;
        color: #7b1313;
        flex-shrink: 0;
        box-shadow: 0 1px 4px rgba(0,0,0,0.15);
    }

    .kin-bubble {
        padding: 9px 13px;
        border-radius: 14px;
        font-size: 0.875rem;
        line-height: 1.55;
        max-width: 100%;
    }

    .kin-msg.bot  .kin-bubble { background: #f6f4f4; color: #1a1010; border-bottom-left-radius: 4px; border: none; box-shadow: none; }
    .kin-msg.user .kin-bubble { background: linear-gradient(135deg, #d32f2f, #e53935); color: #fff; border-bottom-right-radius: 4px; box-shadow: 0 2px 8px rgba(211,47,47,0.3); }

    .kin-typing-dots { display: flex; gap: 4px; align-items: center; padding: 4px 2px; }
    .kin-typing-dots span {
        width: 6px; height: 6px;
        background: #aaa;
        border-radius: 50%;
        animation: kinDot 1.2s infinite;
    }
    .kin-typing-dots span:nth-child(2) { animation-delay: 0.2s; }
    .kin-typing-dots span:nth-child(3) { animation-delay: 0.4s; }

    @keyframes kinDot {
        0%, 80%, 100% { transform: scale(0.7); opacity: 0.4; }
        40% { transform: scale(1); opacity: 1; }
    }

    .kin-quick-replies {
        padding: 6px 14px 10px;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        flex-shrink: 0;
        background: #fff;
        border-top: 1px solid #f0ecec;
    }

    .kin-chip {
        background: #fff;
        border: 1.5px solid rgba(211,47,47,0.22);
        color: #c62828;
        font-family: inherit;
        font-size: 0.78rem;
        font-weight: 600;
        padding: 5px 12px;
        border-radius: 20px;
        cursor: pointer;
        transition: background 0.15s, transform 0.12s, box-shadow 0.15s;
        white-space: nowrap;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }
    .kin-chip:hover { background: #d32f2f; color: #fff; border-color: #d32f2f; transform: translateY(-1px); box-shadow: 0 3px 8px rgba(211,47,47,0.25); }

    .kin-chip.kin-chip-napsat {
        background: #fff8e1;
        border-color: rgba(251,192,45,0.5);
        color: #b8860b;
    }
    .kin-chip.kin-chip-napsat:hover { background: #fbc02d; color: #1a1010; border-color: #fbc02d; }

    .kin-chat-input-row {
        padding: 10px 12px;
        display: flex;
        gap: 8px;
        align-items: center;
        border-top: 1px solid rgba(211,47,47,0.1);
        flex-shrink: 0;
        background: #fff;
    }

    .kin-chat-input {
        flex: 1;
        border: 1.5px solid rgba(211,47,47,0.15);
        border-radius: 20px;
        padding: 8px 14px;
        font-family: inherit;
        font-size: 0.85rem;
        background: #f6f4f4;
        color: #1a1010;
        outline: none;
    }
    .kin-chat-input:focus { border-color: #d32f2f; }
    .kin-chat-input:focus-visible { outline: 2px solid #d32f2f; outline-offset: 2px; }
    .kin-chat-input::placeholder { color: #b08080; }

    .kin-send-btn {
        width: 36px; height: 36px;
        background: #d32f2f;
        border: none;
        border-radius: 50%;
        color: #fff;
        font-size: 1rem;
        cursor: pointer;
        display: flex; align-items: center; justify-content: center;
        flex-shrink: 0;
        transition: background 0.15s, transform 0.1s;
    }
    .kin-send-btn:hover { background: #b71c1c; transform: scale(1.05); }

    #kin-chat-fab {
        width: 58px; height: 58px;
        background: linear-gradient(135deg, #d32f2f, #e53935);
        border: none;
        border-radius: 50%;
        color: #fff;
        font-size: 1.5rem;
        cursor: pointer;
        box-shadow: 0 8px 24px rgba(211,47,47,0.4);
        display: flex; align-items: center; justify-content: center;
        transition: transform 0.15s, box-shadow 0.15s;
        position: relative;
        animation: kinFabPulse 2.5s ease-in-out infinite;
    }
    #kin-chat-fab:hover { transform: scale(1.08); box-shadow: 0 10px 30px rgba(211,47,47,0.5); }

    @keyframes kinFabPulse {
        0%, 100% { box-shadow: 0 8px 24px rgba(211,47,47,0.4); }
        50% { box-shadow: 0 8px 28px rgba(211,47,47,0.5), 0 0 0 8px rgba(211,47,47,0.12); }
    }

    .kin-fab-badge {
        position: absolute;
        top: -2px; right: -2px;
        width: 18px; height: 18px;
        background: #fbc02d;
        border-radius: 50%;
        font-size: 0.65rem;
        font-weight: 700;
        color: #1a1010;
        display: flex; align-items: center; justify-content: center;
    }

    /* Kontaktní formulář uvnitř chatu */
    .kin-contact-form-wrap { max-width: 100% !important; width: 100%; }
    .kin-contact-form { padding: 12px 14px !important; width: 220px; }
    .kin-contact-form p { font-weight: 600; margin-bottom: 8px; font-size: 0.82rem; }
    .kin-form-field {
        width: 100%;
        border: 1.5px solid rgba(211,47,47,0.2);
        border-radius: 10px;
        padding: 7px 10px;
        font-family: inherit;
        font-size: 0.82rem;
        background: #fdf8f8;
        color: #1a1010;
        outline: none;
        margin-bottom: 6px;
        display: block;
    }
    .kin-form-field:focus { border-color: #d32f2f; }
    .kin-form-field:focus-visible { outline: 2px solid #d32f2f; outline-offset: 2px; }
    textarea.kin-form-field { resize: vertical; min-height: 60px; }
    .kin-form-send-btn {
        background: #d32f2f;
        color: #fff;
        border: none;
        border-radius: 20px;
        padding: 7px 16px;
        font-family: inherit;
        font-size: 0.82rem;
        font-weight: 600;
        cursor: pointer;
        width: 100%;
        transition: background 0.15s;
        margin-top: 2px;
    }
    .kin-form-send-btn:hover { background: #b71c1c; }
    .kin-form-send-btn:disabled { background: #aaa; cursor: default; }

    @media (max-width: 768px) {
        #kin-chat-widget { bottom: calc(68px + 12px + env(safe-area-inset-bottom, 0px)); }
    }

    @media (max-width: 400px) {
        #kin-chat-window { width: calc(100vw - 32px); }
        #kin-chat-widget { right: 16px; bottom: calc(68px + 12px + env(safe-area-inset-bottom, 0px)); }
    }

    @media (prefers-reduced-motion: reduce) {
        #kin-chat-window { animation: none; }
        .kin-typing-dots span { animation: none; opacity: 0.6; }
    }

    #kin-fab-hint {
        background: #fff;
        color: #c62828;
        border: 1.5px solid rgba(211,47,47,0.22);
        border-radius: 20px;
        padding: 8px 14px;
        font-size: 0.82rem;
        font-weight: 600;
        box-shadow: 0 4px 16px rgba(211,47,47,0.18);
        animation: kinHintPop 0.28s cubic-bezier(0.34,1.56,0.64,1) both;
        cursor: pointer;
        white-space: nowrap;
        max-width: 220px;
    }
    @keyframes kinHintPop {
        from { opacity: 0; transform: scale(0.85) translateY(8px); }
        to   { opacity: 1; transform: scale(1) translateY(0); }
    }
    `;
    document.head.appendChild(style);

    // ── HTML ──
    const widget = document.createElement('div');
    widget.id = 'kin-chat-widget';
    widget.innerHTML = `
        <div id="kin-chat-window" class="skryto">
            <div class="kin-chat-header">
                <div class="kin-chat-avatar">K</div>
                <div class="kin-chat-header-info">
                    <div class="kin-chat-name">KIN Asistent</div>
                    <div class="kin-chat-status"><span class="kin-status-dot"></span> Online – odpovím hned</div>
                </div>
                <button class="kin-chat-close" id="kinChatClose" aria-label="Zavřít chat">✕</button>
            </div>
            <div class="kin-chat-messages" id="kinMessages"></div>
            <div class="kin-quick-replies" id="kinQuickReplies">
                <button class="kin-chip" data-q="tréninky">🕐 Kdy trénuje přípravka?</button>
                <button class="kin-chip" data-q="cena">💰 Kolik stojí členství?</button>
                <button class="kin-chip" data-q="zápis">📝 Jak se zapsat do oddílu?</button>
                <button class="kin-chip" data-q="kurzy">🐠 Kurzy pro neplavce</button>
                <button class="kin-chip" data-q="dite">🧒 Mám dítě – co nabízíte?</button>
                <button class="kin-chip kin-chip-napsat" data-q="napsat">✉️ Napište nám</button>
            </div>
            <div class="kin-chat-input-row">
                <input class="kin-chat-input" id="kinInput" type="text" placeholder="Napište dotaz…" autocomplete="off">
                <button class="kin-send-btn" id="kinSend" aria-label="Odeslat">➤</button>
            </div>
        </div>
        <button id="kin-chat-fab" aria-label="Otevřít chat">
            💬
            <span class="kin-fab-badge">1</span>
        </button>
    `;
    document.body.appendChild(widget);

    // ── Logika ──
    const answers = {
        tréninky: "Tréninky probíhají v bazénu na Střeleckém ostrově. Nová sezóna 2026/2027 začíná <strong>2. září 2026</strong> pro všechny skupiny. Přesný rozvrh sdělíme osobně při zápisu. 🏊",
        cena: "Členský příspěvek se liší podle skupiny a sezóny. Podrobnosti najdete v <a href='/terminovka.html' style='color:#d32f2f;font-weight:600;'>ekonomických podmínkách</a>. Rádi vše vysvětlíme osobně!",
        zápis: "Zápis do sezóny 2026/2027 probíhá – <strong>25.–27. 8. 2026</strong> od 16:00 do 18:30, vstup přes dětské hřiště. Přijďte osobně.📝",
        kurzy: "Kurzy pro neplavce (Plavecká škola Rybky) začínají <strong>7. zárí 2026</strong>. Děti od 4 let, 1× týdně. Závodění není podmínkou! 🐠",
        věk: "Do závodní skupiny přijímáme od <strong>6 let</strong>. Kurzy pro neplavce jsou od <strong>4 let</strong>. Nejste si jistí? Přijďte na zápis, vše probereme. 👋",
        dite: "👶 Podle věku dítěte nabízíme:<br><br>🐠 <strong>4–5 let</strong> – Plavecká škola Rybky: kurzy pro neplavce, 1× týdně, začínáme <strong>7. 9. 2026</strong><br>🏊 <strong>6–10 let</strong> – Závodní přípravka KIN: tréninky 3–4× týdně (i pro začátečníky!)<br>🏆 <strong>10+ let</strong> – Závodní skupiny s účastí na závodech<br><br>Promeškali jste zápis? Nevadí – napište nebo zavolejte: <strong><a href='tel:723062048' style='color:#d32f2f;font-weight:600;'>723 062 048</a></strong> 📞",
        kontakt: "Napište nám na <a href='mailto:plavani.tjkin@gmail.com' style='color:#d32f2f;font-weight:600;'>plavani.tjkin@gmail.com</a> nebo volejte <strong>723 062 048</strong>. 📞",
        bazén: "Trénujeme v bazénu na <strong>Střeleckém ostrovę</strong> v Českých Budějovicích. 📍",
        závody: "Termínovku závodů najdete na <a href='/terminovka.html' style='color:#d32f2f;font-weight:600;'>stránce Termínovka</a>. Závodění není povinné. 🏁",
        volnost: "Zavolejte paní Šmausové na <strong><a href='tel:723062048' style='color:#d32f2f;font-weight:600;'>723 062 048</a></strong> – poradí vám s místem i zápisem. 📞",
        soustředěnõ: "Soustředění pořádáme v průběhu sez�óny. Termíny sledujte v <a href='/aktuality.html' style='color:#d32f2f;font-weight:600;'>Aktualitách</a>. 🏕️",
    };

    const keywords = [
        ["od kolika", "věk"], ["kolika let", "věk"], ["kolik let", "věk"], ["roků", "věk"], ["staré", "věk"],
        ["dítě", "dite"], ["syn", "dite"], ["dcera", "dite"], ["chlapec", "dite"], ["kluk", "dite"], ["holka", "dite"], ["dívka", "dite"], ["potomk", "dite"], ["promeška", "dite"],
        ["trénink", "tréninky"], ["trénin", "tréninky"], ["plavání", "tréninky"], ["rozvrh", "tréninky"],
        ["příspěvek", "cena"], ["poplatek", "cena"], ["cen", "cena"], ["plat", "cena"], ["stojí", "cena"],
        ["zápis", "zápis"], ["zapsat", "zápis"], ["přihlásit", "zápis"], ["registrace", "zápis"],
        ["kurz.", "kurzy"], ["neplavec", "kurzy"], ["rybky", "kurzy"], ["začátečník", "kurzy"], ["neumí plavat", "kurzy"],
        ["bazén", "bazén"], ["bazenu", "bazén"], ["kde plavete", "bazìn"],
        ["závod", "závody"], ["soutěž", "závody"],
        ["soustředění", "soustředění"], ["soustředeni", "soustředění"],
        ["místo", "volnost"], ["volné", "volnost"], ["volno", "volnost"], ["kapacita", "volnost"], ["ještě přijímáte", "volnost"], ["přijímáte", "volnost"],
        ["kontakt", "kontakt"], ["telefon", "kontakt"], ["email", "kontakt"], ["e-mail", "kontakt"], ["napsat", "kontakt"], ["obrátit", "kontakt"], ["volat", "kontakt"],
        ["kdy", "tréninky"],
    ];

    function detectKey(text) {
        const t = text.toLowerCase();
        for (const [kw, key] of keywords) {
            if (t.includes(kw)) return key;
        }
        return null;
    }

    const msgs = document.getElementById('kinMessages');
    const input = document.getElementById('kinInput');
    const sendBtn = document.getElementById('kinSend');
    const closeBtn = document.getElementById('kinChatClose');
    const fab = document.getElementById('kin-chat-fab');
    const chatWindow = document.getElementById('kin-chat-window');
    const quickReplies = document.getElementById('kinQuickReplies');

    const CTA = "Máte další dotazy? Jsme tu pro vás! 😊<br>📧 <a href='mailto:plavani.tjkin@gmail.com' style='color:#d32f2f;font-weight:600;'>plavani.tjkin@gmail.com</a><br>💬 <a href='https://wa.me/420723062048' target='_blank' style='color:#25d366;font-weight:600;'>WhatsApp</a>";

    function addMsg(text, who) {
        const div = document.createElement('div');
        div.className = `kin-msg ${who}`;
        div.innerHTML = who === 'bot'
            ? `<div class="kin-msg-avatar">K</div><div class="kin-bubble">${text}</div>`
            : `<div class="kin-bubble">${text}</div>`;
        msgs.appendChild(div);
        msgs.scrollTop = msgs.scrollHeight;
    }

    function addTyping() {
        const div = document.createElement('div');
        div.className = 'kin-msg bot';
        div.id = 'kin-typing';
        div.innerHTML = `<div class="kin-msg-avatar">K</div><div class="kin-bubble"><div class="kin-typing-dots"><span></span><span></span><span></span></div></div>`;
        msgs.appendChild(div);
        msgs.scrollTop = msgs.scrollHeight;
        return div;
    }

    function showContactForm() {
        // Neukázat formulář, pokud už je jeden viditelný
        if (document.querySelector('.kin-contact-form-wrap')) return;

        const formWrap = document.createElement('div');
        formWrap.className = 'kin-msg bot kin-contact-form-wrap';
        formWrap.innerHTML = `
            <div class="kin-msg-avatar">🏊</div>
            <div class="kin-bubble kin-contact-form">
                <p>Nenařli jste, co jste hledali?<br>Napište nám přímo:</p>
                <input class="kin-form-field" id="kinFormEmail" type="email" placeholder="Váš e-mail (pro odpověĩ)" autocomplete="email">
                <textarea class="kin-form-field" id="kinFormMsg" placeholder="Vaše zpráva…" rows="3"></textarea>
                <button class="kin-form-send-btn" id="kinFormSend">Odeslat ➤</button>
            </div>
        `;
        msgs.appendChild(formWrap);
        msgs.scrollTop = msgs.scrollHeight;

        document.getElementById('kinFormSend').addEventListener('click', function() {
            const email = (document.getElementById('kinFormEmail').value || '').trim();
            const msg = (document.getElementById('kinFormMsg').value || '').trim();
            if (!msg) {
                document.getElementById('kinFormMsg').focus();
                return;
            }

            const btn = document.getElementById('kinFormSend');
            btn.disabled = true;
            btn.textContent = 'Odesílám…';

            fetch('/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams({
                    'form-name': 'kin-chatbot',
                    'email': email,
                    'zprava': msg
                }).toString()
            })
            .then(function(r) {
                formWrap.remove();
                if (r.ok) {
                    addMsg("✅ Zpráva odeslána! Ozveme se vám co nejdříve. 😊", 'bot');
                    gaEvent('napsat_nam_odeslano', email ? 's_emailem' : 'bez_emailu');
                } else {
                    addMsg("❌ Nepodařilo se odeslat. Zkuste nás kontaktovat přímo: <a href='mailto:plavani.tjkin@gmail.com' style='color:#d32f2f;font-weight:600;'>plavani.tjkin@gmail.com</a>", 'bot');
                }
                msgs.scrollTop = msgs.scrollHeight;
            })
            .catch(function() {
                formWrap.remove();
                addMsg("❌ Nepodařilo se odeslat. Zkuste nás kontaktovat přímo: <a href='mailto:plavani.tjkin@gmail.com' style='color:#d32f2f;font-weight:600;'>plavani.tjkin@gmail.com</a>", 'bot');
                msgs.scrollTop = msgs.scrollHeight;
            });
        });
    }

    function botReply(key) {
        quickReplies.style.display = 'none';
        const t = addTyping();
        setTimeout(function() {
            t.remove();
            if (!key) {
                // Neznámý dotaz → ukáž formulář
                addMsg("Hmm, tuto otázku teď neumím zodpovědět. 🤔", 'bot');
                setTimeout(function() {
                    showContactForm();
                    quickReplies.style.display = 'flex';
                }, 500);
            } else {
                addMsg(answers[key], 'bot');
                setTimeout(function() {
                    addMsg(CTA, 'bot');
                    quickReplies.style.display = 'flex';
                }, 600);
            }
        }, 900 + Math.random() * 400);
    }

    function gaEvent(action, label) {
        if (typeof gtag === 'function') {
            gtag('event', action, { event_category: 'chatbot', event_label: label });
        }
    }

    function send() {
        const val = input.value.trim();
        if (!val) return;
        addMsg(val, 'user');
        input.value = '';
        const key = detectKey(val);
        gaEvent('zprava_odeslana', key || val.substring(0, 50));
        botReply(key);
    }

    sendBtn.addEventListener('click', send);
    input.addEventListener('keydown', function(e) { if (e.key === 'Enter') send(); });

    document.querySelectorAll('.kin-chip').forEach(function(c) {
        c.addEventListener('click', function() {
            if (c.dataset.q === 'napsat') {
                gaEvent('napsat_nam_kliknuto', 'chip');
                quickReplies.style.display = 'none';
                showContactForm();
                quickReplies.style.display = 'flex';
                return;
            }
            addMsg(c.textContent.trim(), 'user');
            gaEvent('chip_kliknuti', c.dataset.q);
            botReply(c.dataset.q);
        });
    });

    closeBtn.addEventListener('click', function() {
        chatWindow.classList.add('skryto');
        fab.style.display = 'flex';
        gaEvent('chat_zavreni', 'close_button');
    });

    let pozdravZobrazen = false;
    let fabHint = null;

    const hintTimer = setTimeout(function() {
        if (chatWindow.classList.contains('skryto')) {
            const page = window.location.pathname;
            const hintText = page.includes('treninky') ? 'Hledáte tréninkové časy? →'
                           : page.includes('terminovka') ? 'Termíny závodů nebo zápisů? →'
                           : page.includes('kontakt') ? 'Potřebujete kontakt? →'
                           : 'Hledáte tréninkové časy? →';
            fabHint = document.createElement('div');
            fabHint.id = 'kin-fab-hint';
            fabHint.textContent = hintText;
            widget.insertBefore(fabHint, fab);
            fabHint.addEventListener('click', function() {
                fabHint.remove();
                fabHint = null;
                fab.click();
            });
            setTimeout(function() { if (fabHint) { fabHint.remove(); fabHint = null; } }, 6000);
        }
    }, 10000);

    // Schovat widget při scrollu dolů, ukázat při scrollu nahoru
    (function() {
        var widget = document.getElementById('kin-chat-widget');
        if (!widget) return;
        var lastY = window.scrollY;
        var ticking = false;
        function update() {
            var y = window.scrollY;
            var chatOpen = !chatWindow.classList.contains('skryto');
            if (chatOpen || y < 60) {
                widget.classList.remove('skryty-scroll');
            } else if (y > lastY + 4) {
                widget.classList.add('skryty-scroll');
            } else if (y < lastY - 4) {
                widget.classList.remove('skryty-scroll');
            }
            lastY = y;
            ticking = false;
        }
        window.addEventListener('scroll', function() {
            if (!ticking) { requestAnimationFrame(update); ticking = true; }
        }, { passive: true });
    }());

    fab.addEventListener('click', function() {
        clearTimeout(hintTimer);
        if (fabHint) { fabHint.remove(); fabHint = null; }
        fab.style.display = 'none';
        chatWindow.classList.remove('skryto');
        msgs.scrollTop = msgs.scrollHeight;
        gaEvent('chat_otevreni', 'fab');
        if (!pozdravZobrazen) {
            pozdravZobrazen = true;
            const page = window.location.pathname;
            let pozdrav;
            if (page.includes('treninky')) {
                pozdrav = 'Hledáte informace o trénincích? 🏊 Sdělím vám časy skupin nebo podmínky přijetí.';
            } else if (page.includes('kontakt')) {
                pozdrav = 'Potřebujete nás kontaktovat? 📞 Poradím s e-mailem, telefonem nebo kde nás najdete.';
            } else if (page.includes('terminovka')) {
                pozdrav = 'Hledáte termíny závodů nebo zápisů? 🏁 Zeptejte se, poradím!';
            } else if (page.includes('aktuality')) {
                pozdrav = 'Zajímají vás aktuality nebo plánované akce? 📰 Rád pomůžu.';
            } else {
                pozdrav = 'Dobrý den! 👋 Pomohu vám s informacemi o trénincích, zápisech nebo cenách.';
            }
            setTimeout(function() { addMsg(pozdrav, 'bot'); }, 300);
        }
    });
}

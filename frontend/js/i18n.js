// Interface translations. The whole UI follows the learner's explanation language;
// the conversation and the card sentences stay in the language being learned.
//
// In HTML:  data-i18n="key"        -> textContent
//           data-i18n-html="key"   -> innerHTML (only for our own strings with <kbd>)
//           data-i18n-ph="key"     -> placeholder
//           data-i18n-title="key"  -> title and aria-label
//           data-lang-options      -> <select> filled with the languages, names translated
// In JS:    t("key", { var: value }), langName("French"), onUiLanguageChange(callback)

const LANGS = ["Italian", "Spanish", "French", "English", "German", "Portuguese"];
export const LANGUAGES = LANGS;
const CODES = { English: "en", Italian: "it", Spanish: "es", French: "fr", German: "de", Portuguese: "pt" };

// Language names in each interface language (order of LANGS)
const NAMES = {
  English:    ["Italian", "Spanish", "French", "English", "German", "Portuguese"],
  Italian:    ["Italiano", "Spagnolo", "Francese", "Inglese", "Tedesco", "Portoghese"],
  Spanish:    ["Italiano", "Español", "Francés", "Inglés", "Alemán", "Portugués"],
  French:     ["Italien", "Espagnol", "Français", "Anglais", "Allemand", "Portugais"],
  German:     ["Italienisch", "Spanisch", "Französisch", "Englisch", "Deutsch", "Portugiesisch"],
  Portuguese: ["Italiano", "Espanhol", "Francês", "Inglês", "Alemão", "Português"],
};
// Inside a sentence these languages write language names in lowercase ("in francese")
const LOWERCASE_IN_SENTENCE = new Set(["Italian", "Spanish", "French", "Portuguese"]);

const STRINGS = {
  English: {
    nav_talk: "Talk", nav_review: "Review", nav_progress: "Progress",
    chat_you: "You", chat_tutor: "Tutor",
    advanced_settings: "Advanced settings", interface_language: "Interface language", api_settings: "API settings",
    api_personal_hint: "Your key stays in this browser tab and is sent through this app for your API calls. Close the tab to clear it. Use a trusted deployment only.",
    api_provider: "Provider", api_key: "API key", api_save: "Use this key", api_clear: "Clear key",
    api_active: "Using your {provider} key in this tab.", api_cleared: "Personal key cleared.",
    api_env_file: "Or choose a local .env file", api_file_invalid: "This file needs an OPENAI_API_KEY or OPENROUTER_API_KEY.",
    api_file_ready: "Key loaded into the form. Select Use this key to activate it.",
    api_settings_hint: "Choose a local .env file to switch API providers and keys. Restart the backend after importing.",
    api_import: "Import .env", api_importing: "Importing settings...", api_imported: "Saved {provider} settings. Restart the backend to use them.",
    welcome: "Welcome", onb_title: "Let's get you talking.",
    onb_sub: "Yapper is a voice tutor that remembers your mistakes and turns them into practice.",
    your_name: "Your name", want_learn: "I want to learn", explanations_in: "Explanations in", my_goal: "My goal",
    goal_ph: "Erasmus, travel, work...", start: "Start",
    new_session: "New session", setup_title: "What do you want to practise?", language: "Language", topic: "Topic",
    start_session: "Start session", starting: "Starting…",
    sc_free: "Free conversation", sc_free_sub: "Chat about anything",
    sc_rest: "At a restaurant", sc_rest_sub: "Menu, allergies, the bill",
    sc_flat: "Renting a flat", sc_flat_sub: "Rooms, rent, landlords",
    sc_weekend: "Your weekend", sc_weekend_sub: "Tell a friend what you did",
    sc_dir: "Directions", sc_dir_sub: "Streets, stations, maps",
    talk_hint: "Hold the button or the <kbd>space</kbd> bar to talk", type_here: "...or type here", send: "Send",
    transcript: "Transcript", hold_to_talk: "Hold to talk", end_session: "End session", close: "Close",
    st_idle: "Hold to talk", st_listening: "Listening…", st_thinking: "Thinking…", st_speaking: "Speaking",
    err_prefix: "Error: ", too_short: "Too short: hold while you speak.", mic_unavailable: "Microphone not available: ",
    cant_hear: "I couldn't hear anything. Hold the button while you speak, a bit closer to the mic.",
    analysing: "Analysing your session…", expl_changed: "Explanations will now be in {lang}.",
    session_complete: "Session complete", how_it_went: "How it went", your_mistakes: "Your mistakes", new_cards: "New cards",
    remove_hint: "Remove any card you don't want. The rest are in your Review tab.", new_session_btn: "New session",
    no_learner_msgs: "No learner messages in this session.", no_mistakes: "No mistakes found. Bravo!",
    no_new_cards: "No new cards: mistakes you already have cards for were moved back into review.", remove: "Remove",
    all_caught_up: "All caught up", nothing_due: "Nothing to review right now. Come back later!",
    play_audio: "Play audio", dont_know: "I don't know: show answer",
    rating_help: "How well did you know it? This decides when the card comes back.",
    again: "Again", hard: "Hard", good: "Good", easy: "Easy",
    again_t: "Didn't know it: see it again in a few minutes", hard_t: "Got it with difficulty", good_t: "Got it",
    easy_t: "Too easy: wait longer", check: "Check",
    leave_title: "Leave the conversation?", leave_body: "What you said so far will not be analysed.", btn_leave: "Leave", btn_cancel: "Cancel",
    kind_cloze: "Fill the gap", kind_vocab: "Vocabulary", kind_reverse: "Translate",
    ph_cloze: "Type the missing word(s)…", ph_vocab: "What does it mean?", ph_reverse: "Write it in {lang}…",
    fb_correct: "Correct!", fb_accent: "Almost: check the accents.", fb_wrong: "Not quite. The answer is:",
    fb_skipped: "The answer is:", fb_selfcheck: "Compare with the answer:", you_wrote: "You wrote “{answer}”.",
    you_said: "You said",
    most_frequent: "Most frequent mistakes",
    grouped_hint: "Similar mistakes are grouped together, even when they were explained with different words. Click one to see every sentence where you made it.", loading: "Loading…",
    search_title: "Search what you said", search_btn: "Search",
    search_hint: "A word or a topic, e.g. football, my friend, the weekend…", searching: "Searching…",
    said_one: "You said “{q}” {n} time in {lang}.", said_other: "You said “{q}” {n} times in {lang}.",
    similar_things: "Similar things you said:", pct_similar: "{n}% similar",
    level_title: "{lang} · Level {level}",
    s_sessions: "Sessions", s_minutes: "Minutes spoken (est.)", s_accuracy: "Review accuracy", s_cards: "Cards",
    s_due: "Due now", s_level: "Level",
    no_lang_mistakes: "No {lang} mistakes yet. Have a conversation first.", fixed: "fixed", in_sessions: "{n} sessions",
    // New interface (React)
    onb_first: "First, your name.", onb_little: "A little practice starts here.", learning_prefs: "Learning preferences",
    next_conversation: "Your next conversation", settings: "Settings", loop_text: "Speak. Stumble. Try again.",
    hint_voice: "Tap to record, tap again to send. Hold to talk, or slide left to cancel.", speak_lang: "Speak {lang}", recap_title: "Your conversation recap",
    swipe_hint: "Swipe a card to remove it, or use its Remove button. The rest are in Review.", review_title: "Your daily practice", review_sub: "Your words. Another chance to make them yours.",
    progress_title: "Your learning progress", vs_idle: "Ready when you are", vs_listening: "Listening",
    vs_thinking: "Preparing your reply", vs_speaking: "Tutor is speaking", record_aria: "Record your message",
    comfy: "Make yourself comfortable", audio_prefs: "Audio preferences", autoplay: "Play tutor audio automatically",
    autoplay_note: "You can still play flashcard audio yourself.", speed: "Tutor playback speed", speed_note: "A slower pace can make new words easier to catch.",
    t_start_fail: "Could not start the session", t_send_fail: "Message was not sent", t_mic_fail: "Microphone unavailable",
    t_mic_fail_d: "Check your browser microphone permission, or type your message.", t_cards_one: "{n} new practice card ready to review.", t_cards_other: "{n} new practice cards ready to review.",
    t_end_fail: "Could not finish the session", t_review_saved: "Review saved", t_review_saved_d: "Your next review has been scheduled.",
    t_review_fail: "Could not save your review", t_review_fail_d: "Your card is still here. ", t_card_removed: "Card removed",
    t_card_removed_d: "It will no longer appear in your reviews.", t_card_fail: "Could not remove the card", rec_cancelled: "Recording cancelled.",
    practice_card: "Practice card: {front}", remove_card: "Remove card: {front}", due_tag: "{n} due",
    preview_notice: "Sample mode · no conversations are saved", nav_home: "Home", nav_profile: "Profile",
    profile_title: "Your profile", save: "Save", saving: "Saving…",
    t_profile_saved: "Profile saved", expl_note: "Summaries, grammar rules and new cards use this language. Older ones stay as they are.", my_level: "My level in {lang}", level_note: "The tutor and new cards adapt to it. The app suggests moving up when you are ready.", level_up_title: "Ready for {level}?", level_up_body: "In your last {n} sessions you answered {acc}% of your cards correctly, and you speak like a {estimate} learner. Move up from {current} to {level}? You can change it any time in your Profile.", level_up_ok: "Move up to {level}", not_now: "Not now", t_level_up: "Level {level}", t_level_up_body: "The tutor will now speak at {level} level.", profiles_title: "Profiles on this computer",
    profiles_hint: "Each profile has its own conversations, mistakes and cards.", switch_to: "Switch", current_profile: "Current",
    new_profile: "Create a new profile", langs_practised: "Languages practised", none_yet: "none yet",
    t_switched: "Profile switched", t_switched_d: "Welcome back, {name}.", new_profile_eyebrow: "New profile",
    t_profile_fail: "Could not save the profile",
    // Home
    onb_welcome: "Welcome.", home_welcome: "Welcome, {name}.", home_welcome_back: "Welcome back, {name}.",
    home_learning: "You're learning {lang} · level {level}", home_talk: "Start a conversation in {lang}", home_due_one: "{n} card ready to review",
    home_due_other: "{n} cards ready to review", home_due_none: "Nothing to review right now", home_focus: "To work on",
    home_focus_none: "No recurring mistakes yet: have a conversation first.", home_times: "{n}× · {s}",
  },

  Italian: {
    nav_talk: "Parla", nav_review: "Ripasso", nav_progress: "Progressi",
    chat_you: "Tu", chat_tutor: "Tutor",
    api_settings: "Impostazioni API", api_settings_hint: "Scegli un file .env locale per cambiare provider e chiavi API. Riavvia il server dopo l'importazione.",
    advanced_settings: "Impostazioni avanzate", api_personal_hint: "La tua chiave resta in questa scheda ed è inviata al server per le tue chiamate API. Usa solo un sito affidabile.", api_provider: "Provider", api_key: "Chiave API", api_save: "Usa questa chiave", api_clear: "Cancella chiave", api_active: "Chiave {provider} attiva in questa scheda.", api_cleared: "Chiave rimossa.", api_env_file: "Oppure scegli un file .env locale", api_file_invalid: "Il file richiede OPENAI_API_KEY o OPENROUTER_API_KEY.", api_file_ready: "Chiave caricata nel modulo. Seleziona Usa questa chiave.",
    api_import: "Importa .env", api_importing: "Importazione...", api_imported: "Impostazioni {provider} salvate. Riavvia il server.",
    welcome: "Ciao", onb_title: "Iniziamo a parlare.",
    onb_sub: "Yapper è un tutor vocale che ricorda i tuoi errori e li trasforma in esercizi.",
    your_name: "Il tuo nome", want_learn: "Voglio imparare", explanations_in: "Spiegazioni in", my_goal: "Il mio obiettivo",
    goal_ph: "Erasmus, viaggi, lavoro...", start: "Inizia",
    new_session: "Nuova sessione", setup_title: "Cosa vuoi praticare?", language: "Lingua", topic: "Argomento",
    start_session: "Inizia la sessione", starting: "Avvio…",
    sc_free: "Conversazione libera", sc_free_sub: "Parla di quello che vuoi",
    sc_rest: "Al ristorante", sc_rest_sub: "Menù, allergie, il conto",
    sc_flat: "Affittare casa", sc_flat_sub: "Stanze, affitto, proprietari",
    sc_weekend: "Il tuo weekend", sc_weekend_sub: "Racconta a un amico cosa hai fatto",
    sc_dir: "Indicazioni", sc_dir_sub: "Strade, stazioni, mappe",
    talk_hint: "Tieni premuto il pulsante o la <kbd>barra spaziatrice</kbd> per parlare", type_here: "...oppure scrivi qui",
    send: "Invia", transcript: "Trascrizione", hold_to_talk: "Tieni premuto per parlare", end_session: "Termina la sessione",
    close: "Chiudi",
    st_idle: "Tieni premuto per parlare", st_listening: "Ti ascolto…", st_thinking: "Sto pensando…", st_speaking: "Sto parlando",
    err_prefix: "Errore: ", too_short: "Troppo breve: tieni premuto mentre parli.", mic_unavailable: "Microfono non disponibile: ",
    cant_hear: "Non ho sentito niente. Tieni premuto il pulsante mentre parli, un po' più vicino al microfono.",
    analysing: "Analizzo la sessione…", expl_changed: "Ora le spiegazioni saranno in {lang}.",
    session_complete: "Sessione completata", how_it_went: "Com'è andata", your_mistakes: "I tuoi errori", new_cards: "Nuove carte",
    remove_hint: "Rimuovi le carte che non vuoi. Le altre sono nella scheda Ripasso.", new_session_btn: "Nuova sessione",
    no_learner_msgs: "In questa sessione non hai detto niente.", no_mistakes: "Nessun errore trovato. Ottimo lavoro!",
    no_new_cards: "Nessuna carta nuova: gli errori che avevano già una carta sono tornati nel ripasso.", remove: "Rimuovi",
    all_caught_up: "Tutto ripassato", nothing_due: "Per ora non c'è niente da ripassare. Torna più tardi!",
    play_audio: "Ascolta", dont_know: "Non lo so: mostra la risposta",
    rating_help: "Quanto la sapevi? Da questo dipende quando la carta tornerà.",
    again: "Ancora", hard: "Difficile", good: "Bene", easy: "Facile",
    again_t: "Non la sapevo: la rivedrai tra pochi minuti", hard_t: "La sapevo a fatica", good_t: "La sapevo",
    easy_t: "Troppo facile: tornerà più avanti", check: "Verifica",
    leave_title: "Vuoi uscire dalla conversazione?", leave_body: "Quello che hai detto finora non verrà analizzato.", btn_leave: "Esci", btn_cancel: "Annulla",
    kind_cloze: "Completa la frase", kind_vocab: "Vocabolario", kind_reverse: "Traduci",
    ph_cloze: "Scrivi la parola mancante…", ph_vocab: "Cosa significa?", ph_reverse: "Scrivilo in {lang}…",
    fb_correct: "Giusto!", fb_accent: "Quasi: controlla gli accenti.", fb_wrong: "Non proprio. La risposta è:",
    fb_skipped: "La risposta è:", fb_selfcheck: "Confronta con la risposta:", you_wrote: "Hai scritto “{answer}”.",
    you_said: "Avevi detto",
    most_frequent: "Errori più frequenti",
    grouped_hint: "Gli errori simili sono raggruppati, anche se sono stati spiegati con parole diverse. Clicca su un errore per vedere tutte le frasi in cui l'hai fatto.", loading: "Caricamento…",
    search_title: "Cerca cosa hai detto", search_btn: "Cerca",
    search_hint: "Una parola o un argomento, es. calcio, la mia amica, il weekend…", searching: "Cerco…",
    said_one: "Hai detto “{q}” {n} volta in {lang}.", said_other: "Hai detto “{q}” {n} volte in {lang}.",
    similar_things: "Cose simili che hai detto:", pct_similar: "simile al {n}%",
    level_title: "{lang} · Livello {level}",
    s_sessions: "Sessioni", s_minutes: "Minuti parlati (stima)", s_accuracy: "Precisione nel ripasso", s_cards: "Carte",
    s_due: "Da ripassare", s_level: "Livello",
    no_lang_mistakes: "Ancora nessun errore in {lang}. Fai prima una conversazione.", fixed: "risolto",
    in_sessions: "{n} sessioni",
    // New interface (React)
    onb_first: "Prima di tutto, il tuo nome.", onb_little: "Un po' di pratica comincia da qui.", learning_prefs: "Preferenze di studio",
    next_conversation: "La tua prossima conversazione", settings: "Impostazioni", loop_text: "Parla. Inciampa. Riprova.",
    hint_voice: "Tocca per registrare, tocca di nuovo per inviare. Tieni premuto per parlare, o scorri a sinistra per annullare.", speak_lang: "Parla in {lang}", recap_title: "Il riepilogo della conversazione",
    swipe_hint: "Scorri una carta per rimuoverla, o usa il suo pulsante Rimuovi. Le altre sono nel Ripasso.", review_title: "La tua pratica quotidiana", review_sub: "Le tue parole. Un'altra occasione per farle tue.",
    progress_title: "I tuoi progressi", vs_idle: "Pronto quando vuoi", vs_listening: "Ti ascolto",
    vs_thinking: "Preparo la risposta", vs_speaking: "Il tutor sta parlando", record_aria: "Registra il tuo messaggio",
    comfy: "Mettiti comodo", audio_prefs: "Preferenze audio", autoplay: "Riproduci l'audio del tutor automaticamente",
    autoplay_note: "Puoi comunque ascoltare l'audio delle carte quando vuoi.", speed: "Velocità del tutor", speed_note: "Un ritmo più lento aiuta a capire le parole nuove.",
    t_start_fail: "Impossibile avviare la sessione", t_send_fail: "Messaggio non inviato", t_mic_fail: "Microfono non disponibile",
    t_mic_fail_d: "Controlla il permesso del microfono nel browser, oppure scrivi il messaggio.", t_cards_one: "{n} nuova carta pronta per il ripasso.", t_cards_other: "{n} nuove carte pronte per il ripasso.",
    t_end_fail: "Impossibile terminare la sessione", t_review_saved: "Ripasso salvato", t_review_saved_d: "Il prossimo ripasso è stato programmato.",
    t_review_fail: "Impossibile salvare il ripasso", t_review_fail_d: "La carta è ancora qui. ", t_card_removed: "Carta rimossa",
    t_card_removed_d: "Non comparirà più nei ripassi.", t_card_fail: "Impossibile rimuovere la carta", rec_cancelled: "Registrazione annullata.",
    practice_card: "Carta: {front}", remove_card: "Rimuovi la carta: {front}", due_tag: "{n} da ripassare",
    preview_notice: "Modalità di prova · le conversazioni non vengono salvate", nav_home: "Home", nav_profile: "Profilo",
    profile_title: "Il tuo profilo", save: "Salva", saving: "Salvataggio…",
    t_profile_saved: "Profilo salvato", expl_note: "Riepiloghi, regole e nuove carte useranno questa lingua. Quelli già creati restano come sono.", my_level: "Il mio livello di {lang}", level_note: "Il tutor e le nuove carte si adattano al livello. L'app ti propone di salire quando è il momento.", level_up_title: "Passiamo al {level}?", level_up_body: "Nelle ultime {n} sessioni hai risposto bene al {acc}% delle carte e parli come uno studente di livello {estimate}. Vuoi passare da {current} a {level}? Puoi cambiarlo quando vuoi dal Profilo.", level_up_ok: "Passa al {level}", not_now: "Non ora", t_level_up: "Livello {level}", t_level_up_body: "Da ora il tutor parlerà a livello {level}.", profiles_title: "Profili su questo computer",
    profiles_hint: "Ogni profilo ha le sue conversazioni, i suoi errori e le sue carte.", switch_to: "Passa a questo", current_profile: "Attuale",
    new_profile: "Crea un nuovo profilo", langs_practised: "Lingue praticate", none_yet: "ancora nessuna",
    t_switched: "Profilo cambiato", t_switched_d: "Bentornato, {name}.", new_profile_eyebrow: "Nuovo profilo",
    t_profile_fail: "Impossibile salvare il profilo",
    // Home
    onb_welcome: "Benvenuto.", home_welcome: "Benvenuto, {name}.", home_welcome_back: "Bentornato, {name}.",
    home_learning: "Stai imparando {lang} · livello {level}", home_talk: "Inizia una conversazione in {lang}", home_due_one: "{n} carta da ripassare",
    home_due_other: "{n} carte da ripassare", home_due_none: "Niente da ripassare per ora", home_focus: "Da sistemare",
    home_focus_none: "Ancora nessun errore ricorrente: fai prima una conversazione.", home_times: "{n}× · {s}",
  },

  Spanish: {
    nav_talk: "Hablar", nav_review: "Repaso", nav_progress: "Progreso",
    chat_you: "Tú", chat_tutor: "Tutor",
    api_settings: "Ajustes de API", api_settings_hint: "Elige un archivo .env local para cambiar proveedor y claves. Reinicia el servidor después de importarlo.",
    advanced_settings: "Ajustes avanzados", api_personal_hint: "Tu clave permanece en esta pestaña y se envía al servidor para tus llamadas API. Usa solo un sitio de confianza.", api_provider: "Proveedor", api_key: "Clave API", api_save: "Usar esta clave", api_clear: "Borrar clave", api_active: "Clave {provider} activa en esta pestaña.", api_cleared: "Clave borrada.", api_env_file: "O elige un archivo .env local", api_file_invalid: "El archivo necesita OPENAI_API_KEY u OPENROUTER_API_KEY.", api_file_ready: "Clave cargada en el formulario. Selecciona Usar esta clave.",
    api_import: "Importar .env", api_importing: "Importando...", api_imported: "Ajustes de {provider} guardados. Reinicia el servidor.",
    welcome: "Hola", onb_title: "Empecemos a hablar.",
    onb_sub: "Yapper es un tutor de voz que recuerda tus errores y los convierte en práctica.",
    your_name: "Tu nombre", want_learn: "Quiero aprender", explanations_in: "Explicaciones en", my_goal: "Mi objetivo",
    goal_ph: "Erasmus, viajes, trabajo...", start: "Empezar",
    new_session: "Nueva sesión", setup_title: "¿Qué quieres practicar?", language: "Idioma", topic: "Tema",
    start_session: "Empezar la sesión", starting: "Empezando…",
    sc_free: "Conversación libre", sc_free_sub: "Habla de lo que quieras",
    sc_rest: "En un restaurante", sc_rest_sub: "Menú, alergias, la cuenta",
    sc_flat: "Alquilar un piso", sc_flat_sub: "Habitaciones, alquiler, caseros",
    sc_weekend: "Tu fin de semana", sc_weekend_sub: "Cuéntale a un amigo qué hiciste",
    sc_dir: "Direcciones", sc_dir_sub: "Calles, estaciones, mapas",
    talk_hint: "Mantén pulsado el botón o la <kbd>barra espaciadora</kbd> para hablar", type_here: "...o escribe aquí",
    send: "Enviar", transcript: "Transcripción", hold_to_talk: "Mantén pulsado para hablar", end_session: "Terminar la sesión",
    close: "Cerrar",
    st_idle: "Mantén pulsado para hablar", st_listening: "Te escucho…", st_thinking: "Pensando…", st_speaking: "Hablando",
    err_prefix: "Error: ", too_short: "Demasiado corto: mantén pulsado mientras hablas.", mic_unavailable: "Micrófono no disponible: ",
    cant_hear: "No he oído nada. Mantén pulsado el botón mientras hablas, un poco más cerca del micrófono.",
    analysing: "Analizando tu sesión…", expl_changed: "Ahora las explicaciones estarán en {lang}.",
    session_complete: "Sesión completada", how_it_went: "Cómo ha ido", your_mistakes: "Tus errores", new_cards: "Tarjetas nuevas",
    remove_hint: "Quita las tarjetas que no quieras. Las demás están en la pestaña Repaso.", new_session_btn: "Nueva sesión",
    no_learner_msgs: "No has dicho nada en esta sesión.", no_mistakes: "No hay errores. ¡Muy bien!",
    no_new_cards: "No hay tarjetas nuevas: los errores que ya tenían tarjeta han vuelto al repaso.", remove: "Quitar",
    all_caught_up: "Todo al día", nothing_due: "Ahora no hay nada que repasar. ¡Vuelve más tarde!",
    play_audio: "Escuchar", dont_know: "No lo sé: ver la respuesta",
    rating_help: "¿Cómo de bien lo sabías? Esto decide cuándo vuelve la tarjeta.",
    again: "Otra vez", hard: "Difícil", good: "Bien", easy: "Fácil",
    again_t: "No lo sabía: vuelve en unos minutos", hard_t: "Lo sabía con dificultad", good_t: "Lo sabía",
    easy_t: "Demasiado fácil: vuelve más tarde", check: "Comprobar",
    leave_title: "¿Salir de la conversación?", leave_body: "Lo que has dicho hasta ahora no se analizará.", btn_leave: "Salir", btn_cancel: "Cancelar",
    kind_cloze: "Completa el hueco", kind_vocab: "Vocabulario", kind_reverse: "Traduce",
    ph_cloze: "Escribe lo que falta…", ph_vocab: "¿Qué significa?", ph_reverse: "Escríbelo en {lang}…",
    fb_correct: "¡Correcto!", fb_accent: "Casi: revisa los acentos.", fb_wrong: "No exactamente. La respuesta es:",
    fb_skipped: "La respuesta es:", fb_selfcheck: "Compara con la respuesta:", you_wrote: "Has escrito «{answer}».",
    you_said: "Dijiste",
    most_frequent: "Errores más frecuentes",
    grouped_hint: "Los errores parecidos se agrupan, aunque se hayan explicado con palabras distintas. Haz clic en uno para ver todas las frases en las que lo cometiste.", loading: "Cargando…",
    search_title: "Busca lo que has dicho", search_btn: "Buscar",
    search_hint: "Una palabra o un tema, p. ej. fútbol, mi amiga, el fin de semana…", searching: "Buscando…",
    said_one: "Has dicho «{q}» {n} vez en {lang}.", said_other: "Has dicho «{q}» {n} veces en {lang}.",
    similar_things: "Cosas parecidas que has dicho:", pct_similar: "{n}% parecido",
    level_title: "{lang} · Nivel {level}",
    s_sessions: "Sesiones", s_minutes: "Minutos hablados (aprox.)", s_accuracy: "Acierto en el repaso", s_cards: "Tarjetas",
    s_due: "Para repasar", s_level: "Nivel",
    no_lang_mistakes: "Aún no hay errores en {lang}. Primero ten una conversación.", fixed: "corregido",
    in_sessions: "{n} sesiones",
    // New interface (React)
    onb_first: "Primero, tu nombre.", onb_little: "Aquí empieza un poco de práctica.", learning_prefs: "Preferencias de aprendizaje",
    next_conversation: "Tu próxima conversación", settings: "Ajustes", loop_text: "Habla. Tropieza. Inténtalo otra vez.",
    hint_voice: "Toca para grabar, toca otra vez para enviar. Mantén pulsado para hablar o desliza a la izquierda para cancelar.", speak_lang: "Habla en {lang}", recap_title: "Resumen de tu conversación",
    swipe_hint: "Desliza una tarjeta para quitarla, o usa su botón Quitar. Las demás están en Repaso.", review_title: "Tu práctica diaria", review_sub: "Tus palabras. Otra oportunidad para hacerlas tuyas.",
    progress_title: "Tu progreso", vs_idle: "Listo cuando quieras", vs_listening: "Escuchando",
    vs_thinking: "Preparando la respuesta", vs_speaking: "El tutor está hablando", record_aria: "Graba tu mensaje",
    comfy: "Ponte cómodo", audio_prefs: "Preferencias de audio", autoplay: "Reproducir el audio del tutor automáticamente",
    autoplay_note: "Puedes seguir escuchando el audio de las tarjetas tú mismo.", speed: "Velocidad del tutor", speed_note: "Un ritmo más lento ayuda a captar las palabras nuevas.",
    t_start_fail: "No se pudo empezar la sesión", t_send_fail: "El mensaje no se envió", t_mic_fail: "Micrófono no disponible",
    t_mic_fail_d: "Revisa el permiso del micrófono en el navegador, o escribe tu mensaje.", t_cards_one: "{n} tarjeta nueva lista para repasar.", t_cards_other: "{n} tarjetas nuevas listas para repasar.",
    t_end_fail: "No se pudo terminar la sesión", t_review_saved: "Repaso guardado", t_review_saved_d: "Tu próximo repaso está programado.",
    t_review_fail: "No se pudo guardar el repaso", t_review_fail_d: "Tu tarjeta sigue aquí. ", t_card_removed: "Tarjeta quitada",
    t_card_removed_d: "Ya no aparecerá en tus repasos.", t_card_fail: "No se pudo quitar la tarjeta", rec_cancelled: "Grabación cancelada.",
    practice_card: "Tarjeta: {front}", remove_card: "Quitar la tarjeta: {front}", due_tag: "{n} para repasar",
    preview_notice: "Modo de prueba · las conversaciones no se guardan", nav_home: "Inicio", nav_profile: "Perfil",
    profile_title: "Tu perfil", save: "Guardar", saving: "Guardando…",
    t_profile_saved: "Perfil guardado", expl_note: "Los resúmenes, las reglas y las tarjetas nuevas usarán este idioma. Los anteriores se quedan como están.", my_level: "Mi nivel de {lang}", level_note: "El tutor y las tarjetas nuevas se adaptan a él. La app te propone subir cuando llegue el momento.", level_up_title: "¿Subimos a {level}?", level_up_body: "En tus últimas {n} sesiones acertaste el {acc}% de las tarjetas y hablas como un estudiante de nivel {estimate}. ¿Pasar de {current} a {level}? Puedes cambiarlo cuando quieras en tu Perfil.", level_up_ok: "Subir a {level}", not_now: "Ahora no", t_level_up: "Nivel {level}", t_level_up_body: "A partir de ahora el tutor hablará a nivel {level}.", profiles_title: "Perfiles en este ordenador",
    profiles_hint: "Cada perfil tiene sus propias conversaciones, errores y tarjetas.", switch_to: "Cambiar", current_profile: "Actual",
    new_profile: "Crear un perfil nuevo", langs_practised: "Idiomas practicados", none_yet: "ninguno todavía",
    t_switched: "Perfil cambiado", t_switched_d: "Bienvenido de nuevo, {name}.", new_profile_eyebrow: "Perfil nuevo",
    t_profile_fail: "No se pudo guardar el perfil",
    // Home
    onb_welcome: "Bienvenido.", home_welcome: "Bienvenido, {name}.", home_welcome_back: "Bienvenido de nuevo, {name}.",
    home_learning: "Estás aprendiendo {lang} · nivel {level}", home_talk: "Empieza una conversación en {lang}", home_due_one: "{n} tarjeta para repasar",
    home_due_other: "{n} tarjetas para repasar", home_due_none: "Nada que repasar por ahora", home_focus: "Por mejorar",
    home_focus_none: "Aún no hay errores repetidos: primero ten una conversación.", home_times: "{n}× · {s}",
  },

  French: {
    nav_talk: "Parler", nav_review: "Révision", nav_progress: "Progrès",
    chat_you: "Toi", chat_tutor: "Tuteur",
    api_settings: "Paramètres API", api_settings_hint: "Choisis un fichier .env local pour changer de fournisseur et de clés. Redémarre le serveur après l'importation.",
    api_import: "Importer .env", api_importing: "Importation...", api_imported: "Paramètres {provider} enregistrés. Redémarre le serveur.",
    welcome: "Bonjour", onb_title: "Commençons à parler.",
    onb_sub: "Yapper est un tuteur vocal qui retient tes erreurs et les transforme en exercices.",
    your_name: "Ton prénom", want_learn: "Je veux apprendre", explanations_in: "Explications en", my_goal: "Mon objectif",
    goal_ph: "Erasmus, voyage, travail...", start: "Commencer",
    new_session: "Nouvelle session", setup_title: "Que veux-tu pratiquer ?", language: "Langue", topic: "Sujet",
    start_session: "Commencer la session", starting: "Démarrage…",
    sc_free: "Conversation libre", sc_free_sub: "Parle de ce que tu veux",
    sc_rest: "Au restaurant", sc_rest_sub: "Menu, allergies, l'addition",
    sc_flat: "Louer un appartement", sc_flat_sub: "Pièces, loyer, propriétaires",
    sc_weekend: "Ton week-end", sc_weekend_sub: "Raconte à un ami ce que tu as fait",
    sc_dir: "Itinéraire", sc_dir_sub: "Rues, gares, plans",
    talk_hint: "Maintiens le bouton ou la <kbd>barre d'espace</kbd> pour parler", type_here: "...ou écris ici",
    send: "Envoyer", transcript: "Transcription", hold_to_talk: "Maintiens pour parler", end_session: "Terminer la session",
    close: "Fermer",
    st_idle: "Maintiens pour parler", st_listening: "Je t'écoute…", st_thinking: "Je réfléchis…", st_speaking: "Je parle",
    err_prefix: "Erreur : ", too_short: "Trop court : maintiens le bouton pendant que tu parles.", mic_unavailable: "Micro indisponible : ",
    cant_hear: "Je n'ai rien entendu. Maintiens le bouton pendant que tu parles, un peu plus près du micro.",
    analysing: "Analyse de ta session…", expl_changed: "Les explications seront désormais en {lang}.",
    session_complete: "Session terminée", how_it_went: "Bilan", your_mistakes: "Tes erreurs", new_cards: "Nouvelles cartes",
    remove_hint: "Supprime les cartes dont tu ne veux pas. Les autres sont dans l'onglet Révision.", new_session_btn: "Nouvelle session",
    no_learner_msgs: "Tu n'as rien dit pendant cette session.", no_mistakes: "Aucune erreur. Bravo !",
    no_new_cards: "Pas de nouvelles cartes : les erreurs qui avaient déjà une carte sont revenues en révision.", remove: "Supprimer",
    all_caught_up: "Tout est à jour", nothing_due: "Rien à réviser pour l'instant. Reviens plus tard !",
    play_audio: "Écouter", dont_know: "Je ne sais pas : voir la réponse",
    rating_help: "Tu la connaissais bien ? Cela décide quand la carte reviendra.",
    again: "Encore", hard: "Difficile", good: "Bien", easy: "Facile",
    again_t: "Je ne savais pas : elle revient dans quelques minutes", hard_t: "Je savais, avec difficulté", good_t: "Je savais",
    easy_t: "Trop facile : elle reviendra plus tard", check: "Vérifier",
    leave_title: "Quitter la conversation ?", leave_body: "Ce que tu as dit jusqu'ici ne sera pas analysé.", btn_leave: "Quitter", btn_cancel: "Annuler",
    kind_cloze: "Complète la phrase", kind_vocab: "Vocabulaire", kind_reverse: "Traduis",
    ph_cloze: "Écris le ou les mots manquants…", ph_vocab: "Qu'est-ce que ça veut dire ?", ph_reverse: "Écris-le en {lang}…",
    fb_correct: "Correct !", fb_accent: "Presque : vérifie les accents.", fb_wrong: "Pas tout à fait. La réponse est :",
    fb_skipped: "La réponse est :", fb_selfcheck: "Compare avec la réponse :", you_wrote: "Tu as écrit « {answer} ».",
    you_said: "Tu avais dit",
    most_frequent: "Erreurs les plus fréquentes",
    grouped_hint: "Les erreurs semblables sont regroupées, même si elles ont été expliquées avec des mots différents. Clique sur une erreur pour voir toutes les phrases où tu l'as faite.", loading: "Chargement…",
    search_title: "Cherche ce que tu as dit", search_btn: "Chercher",
    search_hint: "Un mot ou un sujet, ex. football, mon amie, le week-end…", searching: "Recherche…",
    said_one: "Tu as dit « {q} » {n} fois en {lang}.", said_other: "Tu as dit « {q} » {n} fois en {lang}.",
    similar_things: "Des phrases semblables que tu as dites :", pct_similar: "similaire à {n} %",
    level_title: "{lang} · Niveau {level}",
    s_sessions: "Sessions", s_minutes: "Minutes parlées (estim.)", s_accuracy: "Réussite en révision", s_cards: "Cartes",
    s_due: "À réviser", s_level: "Niveau",
    no_lang_mistakes: "Pas encore d'erreurs en {lang}. Commence par une conversation.", fixed: "corrigé",
    in_sessions: "{n} sessions",
    // New interface (React)
    onb_first: "D'abord, ton prénom.", onb_little: "Un peu de pratique commence ici.", learning_prefs: "Préférences d'apprentissage",
    next_conversation: "Ta prochaine conversation", settings: "Réglages", loop_text: "Parle. Trébuche. Recommence.",
    hint_voice: "Touche pour enregistrer, touche encore pour envoyer. Maintiens pour parler, ou glisse à gauche pour annuler.", speak_lang: "Parle en {lang}", recap_title: "Le bilan de ta conversation",
    swipe_hint: "Fais glisser une carte pour la supprimer, ou utilise son bouton Supprimer. Les autres sont dans Révision.", review_title: "Ta pratique du jour", review_sub: "Tes mots. Une autre chance de te les approprier.",
    progress_title: "Tes progrès", vs_idle: "Prêt quand tu veux", vs_listening: "Je t'écoute",
    vs_thinking: "Je prépare la réponse", vs_speaking: "Le tuteur parle", record_aria: "Enregistre ton message",
    comfy: "Installe-toi confortablement", audio_prefs: "Préférences audio", autoplay: "Lire l'audio du tuteur automatiquement",
    autoplay_note: "Tu peux toujours écouter l'audio des cartes toi-même.", speed: "Vitesse du tuteur", speed_note: "Un rythme plus lent aide à saisir les nouveaux mots.",
    t_start_fail: "Impossible de démarrer la session", t_send_fail: "Le message n'a pas été envoyé", t_mic_fail: "Micro indisponible",
    t_mic_fail_d: "Vérifie l'autorisation du micro dans le navigateur, ou écris ton message.", t_cards_one: "{n} nouvelle carte prête à réviser.", t_cards_other: "{n} nouvelles cartes prêtes à réviser.",
    t_end_fail: "Impossible de terminer la session", t_review_saved: "Révision enregistrée", t_review_saved_d: "Ta prochaine révision est programmée.",
    t_review_fail: "Impossible d'enregistrer la révision", t_review_fail_d: "Ta carte est toujours là. ", t_card_removed: "Carte supprimée",
    t_card_removed_d: "Elle n'apparaîtra plus dans tes révisions.", t_card_fail: "Impossible de supprimer la carte", rec_cancelled: "Enregistrement annulé.",
    practice_card: "Carte : {front}", remove_card: "Supprimer la carte : {front}", due_tag: "{n} à réviser",
    preview_notice: "Mode démo · les conversations ne sont pas enregistrées", nav_home: "Accueil", nav_profile: "Profil",
    profile_title: "Ton profil", save: "Enregistrer", saving: "Enregistrement…",
    t_profile_saved: "Profil enregistré", expl_note: "Les bilans, les règles et les nouvelles cartes utiliseront cette langue. Les anciens restent tels quels.", my_level: "Mon niveau en {lang}", level_note: "Le tuteur et les nouvelles cartes s'y adaptent. L'appli te propose de monter de niveau au bon moment.", level_up_title: "On passe au {level} ?", level_up_body: "Lors de tes {n} dernières séances, tu as bien répondu à {acc} % des cartes et tu parles comme un apprenant de niveau {estimate}. Passer de {current} à {level} ? Tu peux le changer à tout moment dans ton Profil.", level_up_ok: "Passer au {level}", not_now: "Pas maintenant", t_level_up: "Niveau {level}", t_level_up_body: "Le tuteur parlera désormais au niveau {level}.", profiles_title: "Profils sur cet ordinateur",
    profiles_hint: "Chaque profil a ses propres conversations, erreurs et cartes.", switch_to: "Choisir", current_profile: "Actuel",
    new_profile: "Créer un nouveau profil", langs_practised: "Langues pratiquées", none_yet: "aucune pour l'instant",
    t_switched: "Profil changé", t_switched_d: "Bon retour, {name}.", new_profile_eyebrow: "Nouveau profil",
    t_profile_fail: "Impossible d'enregistrer le profil",
    // Home
    onb_welcome: "Bienvenue.", home_welcome: "Bienvenue, {name}.", home_welcome_back: "Bon retour, {name}.",
    home_learning: "Langue étudiée : {lang} · niveau {level}", home_talk: "Commence une conversation en {lang}", home_due_one: "{n} carte à réviser",
    home_due_other: "{n} cartes à réviser", home_due_none: "Rien à réviser pour l'instant", home_focus: "À travailler",
    home_focus_none: "Pas encore d'erreur récurrente : commence par une conversation.", home_times: "{n}× · {s}",
  },

  German: {
    nav_talk: "Sprechen", nav_review: "Wiederholen", nav_progress: "Fortschritt",
    chat_you: "Du", chat_tutor: "Tutor",
    api_settings: "API-Einstellungen", api_settings_hint: "Wähle eine lokale .env-Datei, um Anbieter und Schlüssel zu wechseln. Starte danach den Server neu.",
    api_import: ".env importieren", api_importing: "Importiere...", api_imported: "{provider}-Einstellungen gespeichert. Starte den Server neu.",
    welcome: "Hallo", onb_title: "Lass uns loslegen.",
    onb_sub: "Yapper ist ein Sprachtutor, der sich deine Fehler merkt und daraus Übungen macht.",
    your_name: "Dein Name", want_learn: "Ich möchte lernen", explanations_in: "Erklärungen auf", my_goal: "Mein Ziel",
    goal_ph: "Erasmus, Reisen, Arbeit...", start: "Los geht's",
    new_session: "Neue Sitzung", setup_title: "Was möchtest du üben?", language: "Sprache", topic: "Thema",
    start_session: "Sitzung starten", starting: "Startet…",
    sc_free: "Freies Gespräch", sc_free_sub: "Sprich über alles",
    sc_rest: "Im Restaurant", sc_rest_sub: "Speisekarte, Allergien, Rechnung",
    sc_flat: "Wohnung mieten", sc_flat_sub: "Zimmer, Miete, Vermieter",
    sc_weekend: "Dein Wochenende", sc_weekend_sub: "Erzähl einem Freund, was du gemacht hast",
    sc_dir: "Wegbeschreibung", sc_dir_sub: "Straßen, Bahnhöfe, Karten",
    talk_hint: "Halte den Knopf oder die <kbd>Leertaste</kbd> gedrückt, um zu sprechen", type_here: "...oder hier tippen",
    send: "Senden", transcript: "Transkript", hold_to_talk: "Gedrückt halten zum Sprechen", end_session: "Sitzung beenden",
    close: "Schließen",
    st_idle: "Gedrückt halten zum Sprechen", st_listening: "Ich höre zu…", st_thinking: "Ich denke nach…", st_speaking: "Ich spreche",
    err_prefix: "Fehler: ", too_short: "Zu kurz: halte den Knopf gedrückt, während du sprichst.", mic_unavailable: "Mikrofon nicht verfügbar: ",
    cant_hear: "Ich habe nichts gehört. Halte den Knopf gedrückt, während du sprichst, etwas näher am Mikrofon.",
    analysing: "Deine Sitzung wird ausgewertet…", expl_changed: "Erklärungen kommen jetzt auf {lang}.",
    session_complete: "Sitzung beendet", how_it_went: "So lief es", your_mistakes: "Deine Fehler", new_cards: "Neue Karten",
    remove_hint: "Entferne Karten, die du nicht willst. Die anderen findest du unter Wiederholen.", new_session_btn: "Neue Sitzung",
    no_learner_msgs: "Du hast in dieser Sitzung nichts gesagt.", no_mistakes: "Keine Fehler gefunden. Super!",
    no_new_cards: "Keine neuen Karten: Fehler, für die es schon Karten gibt, sind wieder in der Wiederholung.", remove: "Entfernen",
    all_caught_up: "Alles erledigt", nothing_due: "Gerade gibt es nichts zu wiederholen. Schau später wieder vorbei!",
    play_audio: "Anhören", dont_know: "Weiß ich nicht: Antwort zeigen",
    rating_help: "Wie gut wusstest du es? Davon hängt ab, wann die Karte wiederkommt.",
    again: "Nochmal", hard: "Schwer", good: "Gut", easy: "Leicht",
    again_t: "Wusste ich nicht: kommt in ein paar Minuten wieder", hard_t: "Mit Mühe gewusst", good_t: "Gewusst",
    easy_t: "Zu leicht: kommt später wieder", check: "Prüfen",
    leave_title: "Gespräch verlassen?", leave_body: "Was du bisher gesagt hast, wird nicht ausgewertet.", btn_leave: "Verlassen", btn_cancel: "Abbrechen",
    kind_cloze: "Lücke füllen", kind_vocab: "Wortschatz", kind_reverse: "Übersetzen",
    ph_cloze: "Fehlende Wörter eingeben…", ph_vocab: "Was bedeutet das?", ph_reverse: "Schreib es auf {lang}…",
    fb_correct: "Richtig!", fb_accent: "Fast: achte auf die Akzente.", fb_wrong: "Nicht ganz. Die Antwort ist:",
    fb_skipped: "Die Antwort ist:", fb_selfcheck: "Vergleiche mit der Antwort:", you_wrote: "Du hast „{answer}“ geschrieben.",
    you_said: "Du hast gesagt",
    most_frequent: "Häufigste Fehler",
    grouped_hint: "Ähnliche Fehler werden zusammengefasst, auch wenn sie unterschiedlich erklärt wurden. Klicke auf einen Fehler, um alle Sätze zu sehen, in denen er vorkam.", loading: "Wird geladen…",
    search_title: "Suche, was du gesagt hast", search_btn: "Suchen",
    search_hint: "Ein Wort oder ein Thema, z. B. Fußball, meine Freundin, das Wochenende…", searching: "Suche…",
    said_one: "Du hast „{q}“ {n}-mal auf {lang} gesagt.", said_other: "Du hast „{q}“ {n}-mal auf {lang} gesagt.",
    similar_things: "Ähnliches, das du gesagt hast:", pct_similar: "{n} % ähnlich",
    level_title: "{lang} · Niveau {level}",
    s_sessions: "Sitzungen", s_minutes: "Gesprochene Minuten (ca.)", s_accuracy: "Trefferquote", s_cards: "Karten",
    s_due: "Jetzt fällig", s_level: "Niveau",
    no_lang_mistakes: "Noch keine Fehler auf {lang}. Führ zuerst ein Gespräch.", fixed: "behoben",
    in_sessions: "{n} Sitzungen",
    // New interface (React)
    onb_first: "Zuerst dein Name.", onb_little: "Hier beginnt ein bisschen Übung.", learning_prefs: "Lerneinstellungen",
    next_conversation: "Dein nächstes Gespräch", settings: "Einstellungen", loop_text: "Sprechen. Stolpern. Nochmal versuchen.",
    hint_voice: "Tippen zum Aufnehmen, nochmal tippen zum Senden. Gedrückt halten zum Sprechen oder nach links wischen zum Abbrechen.", speak_lang: "Sprich {lang}", recap_title: "Rückblick auf dein Gespräch",
    swipe_hint: "Wische eine Karte weg oder nutze ihren Entfernen-Knopf. Die anderen findest du unter Wiederholen.", review_title: "Deine tägliche Übung", review_sub: "Deine Wörter. Noch eine Chance, sie dir zu eigen zu machen.",
    progress_title: "Dein Lernfortschritt", vs_idle: "Bereit, wenn du es bist", vs_listening: "Ich höre zu",
    vs_thinking: "Antwort wird vorbereitet", vs_speaking: "Der Tutor spricht", record_aria: "Nachricht aufnehmen",
    comfy: "Mach es dir bequem", audio_prefs: "Audio-Einstellungen", autoplay: "Tutor-Audio automatisch abspielen",
    autoplay_note: "Karten-Audio kannst du weiterhin selbst abspielen.", speed: "Sprechtempo des Tutors", speed_note: "Ein langsameres Tempo hilft, neue Wörter zu verstehen.",
    t_start_fail: "Sitzung konnte nicht gestartet werden", t_send_fail: "Nachricht wurde nicht gesendet", t_mic_fail: "Mikrofon nicht verfügbar",
    t_mic_fail_d: "Prüfe die Mikrofonberechtigung im Browser oder tippe deine Nachricht.", t_cards_one: "{n} neue Karte bereit zum Wiederholen.", t_cards_other: "{n} neue Karten bereit zum Wiederholen.",
    t_end_fail: "Sitzung konnte nicht beendet werden", t_review_saved: "Wiederholung gespeichert", t_review_saved_d: "Deine nächste Wiederholung ist geplant.",
    t_review_fail: "Wiederholung konnte nicht gespeichert werden", t_review_fail_d: "Deine Karte ist noch da. ", t_card_removed: "Karte entfernt",
    t_card_removed_d: "Sie erscheint nicht mehr in deinen Wiederholungen.", t_card_fail: "Karte konnte nicht entfernt werden", rec_cancelled: "Aufnahme abgebrochen.",
    practice_card: "Karte: {front}", remove_card: "Karte entfernen: {front}", due_tag: "{n} fällig",
    preview_notice: "Beispielmodus · Gespräche werden nicht gespeichert", nav_home: "Start", nav_profile: "Profil",
    profile_title: "Dein Profil", save: "Speichern", saving: "Wird gespeichert…",
    t_profile_saved: "Profil gespeichert", expl_note: "Zusammenfassungen, Regeln und neue Karten verwenden diese Sprache. Ältere bleiben, wie sie sind.", my_level: "Mein Niveau in {lang}", level_note: "Der Tutor und neue Karten passen sich daran an. Die App schlägt dir das nächste Niveau vor, wenn es so weit ist.", level_up_title: "Weiter zu {level}?", level_up_body: "In deinen letzten {n} Sitzungen hast du {acc} % der Karten richtig beantwortet und sprichst wie jemand auf Niveau {estimate}. Von {current} auf {level} wechseln? Du kannst es jederzeit in deinem Profil ändern.", level_up_ok: "Auf {level} wechseln", not_now: "Nicht jetzt", t_level_up: "Niveau {level}", t_level_up_body: "Der Tutor spricht jetzt auf Niveau {level}.", profiles_title: "Profile auf diesem Computer",
    profiles_hint: "Jedes Profil hat eigene Gespräche, Fehler und Karten.", switch_to: "Wechseln", current_profile: "Aktuell",
    new_profile: "Neues Profil erstellen", langs_practised: "Geübte Sprachen", none_yet: "noch keine",
    t_switched: "Profil gewechselt", t_switched_d: "Willkommen zurück, {name}.", new_profile_eyebrow: "Neues Profil",
    t_profile_fail: "Profil konnte nicht gespeichert werden",
    // Home
    onb_welcome: "Willkommen.", home_welcome: "Willkommen, {name}.", home_welcome_back: "Willkommen zurück, {name}.",
    home_learning: "Du lernst {lang} · Niveau {level}", home_talk: "Starte ein Gespräch auf {lang}", home_due_one: "{n} Karte zum Wiederholen",
    home_due_other: "{n} Karten zum Wiederholen", home_due_none: "Gerade nichts zu wiederholen", home_focus: "Daran arbeiten",
    home_focus_none: "Noch keine wiederkehrenden Fehler: führ zuerst ein Gespräch.", home_times: "{n}× · {s}",
  },

  Portuguese: {
    nav_talk: "Falar", nav_review: "Revisão", nav_progress: "Progresso",
    chat_you: "Você", chat_tutor: "Tutor",
    api_settings: "Configurações da API", api_settings_hint: "Escolha um arquivo .env local para trocar o provedor e as chaves. Reinicie o servidor após importar.",
    api_import: "Importar .env", api_importing: "Importando...", api_imported: "Configurações de {provider} salvas. Reinicie o servidor.",
    welcome: "Olá", onb_title: "Vamos começar a falar.",
    onb_sub: "Yapper é um tutor de voz que se lembra dos seus erros e os transforma em prática.",
    your_name: "Seu nome", want_learn: "Quero aprender", explanations_in: "Explicações em", my_goal: "Meu objetivo",
    goal_ph: "Erasmus, viagens, trabalho...", start: "Começar",
    new_session: "Nova sessão", setup_title: "O que você quer praticar?", language: "Idioma", topic: "Tema",
    start_session: "Começar a sessão", starting: "Começando…",
    sc_free: "Conversa livre", sc_free_sub: "Fale sobre o que quiser",
    sc_rest: "No restaurante", sc_rest_sub: "Cardápio, alergias, a conta",
    sc_flat: "Alugar um apartamento", sc_flat_sub: "Quartos, aluguel, proprietários",
    sc_weekend: "Seu fim de semana", sc_weekend_sub: "Conte a um amigo o que você fez",
    sc_dir: "Direções", sc_dir_sub: "Ruas, estações, mapas",
    talk_hint: "Segure o botão ou a <kbd>barra de espaço</kbd> para falar", type_here: "...ou escreva aqui",
    send: "Enviar", transcript: "Transcrição", hold_to_talk: "Segure para falar", end_session: "Encerrar a sessão",
    close: "Fechar",
    st_idle: "Segure para falar", st_listening: "Estou ouvindo…", st_thinking: "Pensando…", st_speaking: "Falando",
    err_prefix: "Erro: ", too_short: "Curto demais: segure o botão enquanto fala.", mic_unavailable: "Microfone indisponível: ",
    cant_hear: "Não ouvi nada. Segure o botão enquanto fala, um pouco mais perto do microfone.",
    analysing: "Analisando a sua sessão…", expl_changed: "Agora as explicações serão em {lang}.",
    session_complete: "Sessão concluída", how_it_went: "Como foi", your_mistakes: "Seus erros", new_cards: "Cartões novos",
    remove_hint: "Remova os cartões que não quiser. Os outros estão na aba Revisão.", new_session_btn: "Nova sessão",
    no_learner_msgs: "Você não disse nada nesta sessão.", no_mistakes: "Nenhum erro encontrado. Muito bem!",
    no_new_cards: "Nenhum cartão novo: os erros que já tinham cartão voltaram para a revisão.", remove: "Remover",
    all_caught_up: "Tudo em dia", nothing_due: "Nada para revisar agora. Volte mais tarde!",
    play_audio: "Ouvir", dont_know: "Não sei: mostrar a resposta",
    rating_help: "Quão bem você sabia? Isso decide quando o cartão volta.",
    again: "De novo", hard: "Difícil", good: "Bem", easy: "Fácil",
    again_t: "Não sabia: volta em poucos minutos", hard_t: "Sabia com dificuldade", good_t: "Sabia",
    easy_t: "Fácil demais: volta mais tarde", check: "Verificar",
    leave_title: "Sair da conversa?", leave_body: "O que você disse até agora não será analisado.", btn_leave: "Sair", btn_cancel: "Cancelar",
    kind_cloze: "Complete a frase", kind_vocab: "Vocabulário", kind_reverse: "Traduza",
    ph_cloze: "Escreva o que falta…", ph_vocab: "O que significa?", ph_reverse: "Escreva em {lang}…",
    fb_correct: "Certo!", fb_accent: "Quase: confira os acentos.", fb_wrong: "Não exatamente. A resposta é:",
    fb_skipped: "A resposta é:", fb_selfcheck: "Compare com a resposta:", you_wrote: "Você escreveu “{answer}”.",
    you_said: "Você disse",
    most_frequent: "Erros mais frequentes",
    grouped_hint: "Erros parecidos são agrupados, mesmo quando foram explicados com palavras diferentes. Clique em um erro para ver todas as frases em que você o cometeu.", loading: "Carregando…",
    search_title: "Procure o que você disse", search_btn: "Procurar",
    search_hint: "Uma palavra ou um tema, ex. futebol, minha amiga, o fim de semana…", searching: "Procurando…",
    said_one: "Você disse “{q}” {n} vez em {lang}.", said_other: "Você disse “{q}” {n} vezes em {lang}.",
    similar_things: "Coisas parecidas que você disse:", pct_similar: "{n}% parecido",
    level_title: "{lang} · Nível {level}",
    s_sessions: "Sessões", s_minutes: "Minutos falados (estim.)", s_accuracy: "Acerto na revisão", s_cards: "Cartões",
    s_due: "Para revisar", s_level: "Nível",
    no_lang_mistakes: "Ainda não há erros em {lang}. Faça uma conversa primeiro.", fixed: "corrigido",
    in_sessions: "{n} sessões",
    // New interface (React)
    onb_first: "Primeiro, seu nome.", onb_little: "Um pouco de prática começa aqui.", learning_prefs: "Preferências de estudo",
    next_conversation: "Sua próxima conversa", settings: "Configurações", loop_text: "Fale. Tropece. Tente de novo.",
    hint_voice: "Toque para gravar, toque de novo para enviar. Segure para falar ou deslize para a esquerda para cancelar.", speak_lang: "Fale {lang}", recap_title: "Resumo da sua conversa",
    swipe_hint: "Deslize um cartão para removê-lo, ou use o botão Remover. Os outros estão na Revisão.", review_title: "Sua prática diária", review_sub: "Suas palavras. Mais uma chance de torná-las suas.",
    progress_title: "Seu progresso", vs_idle: "Pronto quando você estiver", vs_listening: "Ouvindo",
    vs_thinking: "Preparando a resposta", vs_speaking: "O tutor está falando", record_aria: "Grave sua mensagem",
    comfy: "Fique à vontade", audio_prefs: "Preferências de áudio", autoplay: "Tocar o áudio do tutor automaticamente",
    autoplay_note: "Você ainda pode ouvir o áudio dos cartões quando quiser.", speed: "Velocidade do tutor", speed_note: "Um ritmo mais lento ajuda a entender palavras novas.",
    t_start_fail: "Não foi possível começar a sessão", t_send_fail: "A mensagem não foi enviada", t_mic_fail: "Microfone indisponível",
    t_mic_fail_d: "Verifique a permissão do microfone no navegador, ou escreva sua mensagem.", t_cards_one: "{n} cartão novo pronto para revisar.", t_cards_other: "{n} cartões novos prontos para revisar.",
    t_end_fail: "Não foi possível encerrar a sessão", t_review_saved: "Revisão salva", t_review_saved_d: "Sua próxima revisão foi agendada.",
    t_review_fail: "Não foi possível salvar a revisão", t_review_fail_d: "Seu cartão continua aqui. ", t_card_removed: "Cartão removido",
    t_card_removed_d: "Ele não vai mais aparecer nas suas revisões.", t_card_fail: "Não foi possível remover o cartão", rec_cancelled: "Gravação cancelada.",
    practice_card: "Cartão: {front}", remove_card: "Remover o cartão: {front}", due_tag: "{n} para revisar",
    preview_notice: "Modo de demonstração · as conversas não são salvas", nav_home: "Início", nav_profile: "Perfil",
    profile_title: "Seu perfil", save: "Salvar", saving: "Salvando…",
    t_profile_saved: "Perfil salvo", expl_note: "Resumos, regras e cartões novos vão usar este idioma. Os anteriores ficam como estão.", my_level: "Meu nível de {lang}", level_note: "O tutor e os novos cartões se adaptam a ele. O app sugere subir de nível na hora certa.", level_up_title: "Vamos para o {level}?", level_up_body: "Nas suas últimas {n} sessões você acertou {acc}% dos cartões e fala como um estudante de nível {estimate}. Passar de {current} para {level}? Você pode mudar quando quiser no seu Perfil.", level_up_ok: "Subir para {level}", not_now: "Agora não", t_level_up: "Nível {level}", t_level_up_body: "A partir de agora o tutor vai falar no nível {level}.", profiles_title: "Perfis neste computador",
    profiles_hint: "Cada perfil tem suas próprias conversas, erros e cartões.", switch_to: "Trocar", current_profile: "Atual",
    new_profile: "Criar um novo perfil", langs_practised: "Idiomas praticados", none_yet: "nenhum ainda",
    t_switched: "Perfil trocado", t_switched_d: "Bem-vindo de volta, {name}.", new_profile_eyebrow: "Novo perfil",
    t_profile_fail: "Não foi possível salvar o perfil",
    // Home
    onb_welcome: "Bem-vindo.", home_welcome: "Bem-vindo, {name}.", home_welcome_back: "Bem-vindo de volta, {name}.",
    home_learning: "Você está aprendendo {lang} · nível {level}", home_talk: "Comece uma conversa em {lang}", home_due_one: "{n} cartão para revisar",
    home_due_other: "{n} cartões para revisar", home_due_none: "Nada para revisar agora", home_focus: "Para melhorar",
    home_focus_none: "Ainda não há erros recorrentes: faça uma conversa primeiro.", home_times: "{n}× · {s}",
  },
};

let ui = "English";
const PLACEMENT = {
  English: { sc_placement: "Find my level", placement_done: "Your estimated level is {level}. It is saved in your profile.", placement_incomplete: "Answer four questions to get a level estimate. Your level was not changed.", t_audio_fail: "Audio unavailable", t_review_load_fail: "Could not load your cards", retry: "Retry", text_only_hint: "Voice needs a speech provider. Please type your message in text-only mode." },
  Italian: { sc_placement: "Scopri il mio livello", placement_done: "Il tuo livello stimato è {level}. È salvato nel profilo.", placement_incomplete: "Rispondi a quattro domande per stimare il livello. Il livello non è cambiato." },
  Spanish: { sc_placement: "Descubrir mi nivel", placement_done: "Tu nivel estimado es {level}. Se guardó en tu perfil.", placement_incomplete: "Responde a cuatro preguntas para estimar tu nivel. Tu nivel no cambió." },
  French: { sc_placement: "Évaluer mon niveau", placement_done: "Ton niveau estimé est {level}. Il est enregistré dans ton profil.", placement_incomplete: "Réponds à quatre questions pour estimer ton niveau. Il n'a pas changé." },
  German: { sc_placement: "Mein Niveau bestimmen", placement_done: "Dein geschätztes Niveau ist {level}. Es ist im Profil gespeichert.", placement_incomplete: "Beantworte vier Fragen für eine Einstufung. Dein Niveau wurde nicht geändert." },
  Portuguese: { sc_placement: "Descobrir meu nível", placement_done: "Seu nível estimado é {level}. Ele foi salvo no perfil.", placement_incomplete: "Responda a quatro perguntas para estimar seu nível. Seu nível não mudou." },
};
Object.assign(PLACEMENT.English, {
  finish_for_review: "Finish & save", review_no_cards_title: "No cards yet",
  review_no_cards_help: "Finish a normal conversation after a few messages. Mistakes found there become review cards.",
  unfinished_sessions: "{n} conversation(s) are unfinished. Finish a normal conversation to save its progress and make review cards.",
  s_minutes: "Practice minutes (estimated)",
  s_accuracy: "Good / Easy ratings",
});
Object.assign(PLACEMENT.Italian, {
  finish_for_review: "Termina e salva", review_no_cards_title: "Ancora nessuna carta",
  review_no_cards_help: "Termina una conversazione dopo alcuni messaggi. Gli errori diventano carte da ripassare.",
  unfinished_sessions: "Conversazioni non terminate: {n}. Termina una conversazione per salvare i progressi.",
  s_minutes: "Minuti di pratica (stima)",
  s_accuracy: "Valutazioni Buono / Facile",
});
Object.assign(PLACEMENT.Spanish, {
  finish_for_review: "Terminar y guardar", review_no_cards_title: "Aún no hay tarjetas",
  review_no_cards_help: "Termina una conversación después de varios mensajes. Los errores se convertirán en tarjetas.",
  unfinished_sessions: "Conversaciones sin terminar: {n}. Termina una conversación para guardar el progreso.",
  s_minutes: "Minutos de práctica (estimados)",
  s_accuracy: "Valoraciones Bien / Fácil",
});
Object.assign(PLACEMENT.French, {
  finish_for_review: "Terminer et enregistrer", review_no_cards_title: "Pas encore de cartes",
  review_no_cards_help: "Termine une conversation après quelques messages. Les erreurs deviendront des cartes à réviser.",
  unfinished_sessions: "Conversations non terminées : {n}. Termine une conversation pour enregistrer tes progrès.",
  s_minutes: "Minutes de pratique (estimation)",
  s_accuracy: "Évaluations Bien / Facile",
});
Object.assign(PLACEMENT.German, {
  finish_for_review: "Beenden und speichern", review_no_cards_title: "Noch keine Karten",
  review_no_cards_help: "Beende ein Gespräch nach einigen Nachrichten. Fehler werden zu Lernkarten.",
  unfinished_sessions: "Offene Gespräche: {n}. Beende ein Gespräch, um den Fortschritt zu speichern.",
  s_minutes: "Übungsminuten (geschätzt)",
  s_accuracy: "Bewertungen Gut / Einfach",
});
Object.assign(PLACEMENT.Portuguese, {
  finish_for_review: "Terminar e salvar", review_no_cards_title: "Ainda não há cartões",
  review_no_cards_help: "Termine uma conversa após algumas mensagens. Os erros virarão cartões de revisão.",
  unfinished_sessions: "Conversas não terminadas: {n}. Termine uma conversa para salvar o progresso.",
  s_minutes: "Minutos de prática (estimativa)",
  s_accuracy: "Avaliações Bom / Fácil",
});
const listeners = [];
const CONTINUITY = {
  English: { resume_session: "Resume conversation", discard_session: "Discard", resume_description: "Unfinished {scenario} in {lang}.",
    replace_session: "Discard the unfinished conversation before starting a new one?", edit_card: "Edit card",
    card_question: "Question", card_answer: "Answer", card_explanation: "Explanation", card_saved: "Card saved",
    voice_fallback: "Speech is unavailable; you can continue by typing." },
  Italian: { resume_session: "Riprendi conversazione", discard_session: "Scarta", resume_description: "Conversazione non terminata: {scenario} in {lang}.",
    replace_session: "Scartare la conversazione prima di iniziarne una nuova?", edit_card: "Modifica carta",
    card_question: "Domanda", card_answer: "Risposta", card_explanation: "Spiegazione", card_saved: "Carta salvata",
    voice_fallback: "Audio non disponibile; puoi continuare scrivendo." },
  Spanish: { resume_session: "Reanudar conversación", discard_session: "Descartar", resume_description: "Conversación sin terminar: {scenario} en {lang}.",
    replace_session: "¿Descartar la conversación antes de empezar otra?", edit_card: "Editar tarjeta",
    card_question: "Pregunta", card_answer: "Respuesta", card_explanation: "Explicación", card_saved: "Tarjeta guardada",
    voice_fallback: "Audio no disponible; puedes seguir escribiendo." },
  French: { resume_session: "Reprendre la conversation", discard_session: "Abandonner", resume_description: "Conversation inachevée : {scenario} en {lang}.",
    replace_session: "Abandonner la conversation avant d'en commencer une autre ?", edit_card: "Modifier la carte",
    card_question: "Question", card_answer: "Réponse", card_explanation: "Explication", card_saved: "Carte enregistrée",
    voice_fallback: "Audio indisponible ; tu peux continuer par écrit." },
  German: { resume_session: "Gespräch fortsetzen", discard_session: "Verwerfen", resume_description: "Unfertiges Gespräch: {scenario} auf {lang}.",
    replace_session: "Das unfertige Gespräch verwerfen und ein neues beginnen?", edit_card: "Karte bearbeiten",
    card_question: "Frage", card_answer: "Antwort", card_explanation: "Erklärung", card_saved: "Karte gespeichert",
    voice_fallback: "Audio nicht verfügbar; du kannst weiterschreiben." },
  Portuguese: { resume_session: "Retomar conversa", discard_session: "Descartar", resume_description: "Conversa inacabada: {scenario} em {lang}.",
    replace_session: "Descartar a conversa antes de iniciar outra?", edit_card: "Editar cartão",
    card_question: "Pergunta", card_answer: "Resposta", card_explanation: "Explicação", card_saved: "Cartão salvo",
    voice_fallback: "Áudio indisponível; você pode continuar digitando." },
};
for (const [language, strings] of Object.entries(CONTINUITY)) Object.assign(PLACEMENT[language], strings);
Object.assign(PLACEMENT.Italian, { interface_language: "Lingua dell'interfaccia" });
Object.assign(PLACEMENT.Spanish, { interface_language: "Idioma de la interfaz" });
Object.assign(PLACEMENT.French, { interface_language: "Langue de l'interface" });
Object.assign(PLACEMENT.German, { interface_language: "Sprache der Oberfläche" });
Object.assign(PLACEMENT.Portuguese, { interface_language: "Idioma da interface" });
Object.assign(PLACEMENT.English, { mistake_count_one: "1 time", mistake_count_other: "{n} times" });
Object.assign(PLACEMENT.Italian, { mistake_count_one: "1 volta", mistake_count_other: "{n} volte" });
Object.assign(PLACEMENT.Spanish, { mistake_count_one: "1 vez", mistake_count_other: "{n} veces" });
Object.assign(PLACEMENT.French, { mistake_count_one: "1 fois", mistake_count_other: "{n} fois" });
Object.assign(PLACEMENT.German, { mistake_count_one: "1 Mal", mistake_count_other: "{n} Mal" });
Object.assign(PLACEMENT.Portuguese, { mistake_count_one: "1 vez", mistake_count_other: "{n} vezes" });
const AUTH_STRINGS = {
  English: { auth_title: "Sign in to Yapper.", auth_intro: "Your conversations and progress belong to your account.", auth_email: "Email", auth_password: "Password", auth_signin: "Sign in", auth_signup: "Create account", auth_signout: "Sign out", auth_check_email: "Check your email to confirm your account, then sign in." },
  Italian: { auth_title: "Accedi a Yapper.", auth_intro: "Le tue conversazioni e i tuoi progressi sono legati al tuo account.", auth_email: "Email", auth_password: "Password", auth_signin: "Accedi", auth_signup: "Crea account", auth_signout: "Esci", auth_check_email: "Conferma il tuo account via email, poi accedi." },
  Spanish: { auth_title: "Inicia sesión en Yapper.", auth_intro: "Tus conversaciones y tu progreso pertenecen a tu cuenta.", auth_email: "Correo", auth_password: "Contraseña", auth_signin: "Entrar", auth_signup: "Crear cuenta", auth_signout: "Salir", auth_check_email: "Confirma tu cuenta por correo y vuelve a entrar." },
  French: { auth_title: "Connectez-vous à Yapper.", auth_intro: "Vos conversations et vos progrès sont liés à votre compte.", auth_email: "E-mail", auth_password: "Mot de passe", auth_signin: "Se connecter", auth_signup: "Créer un compte", auth_signout: "Se déconnecter", auth_check_email: "Confirmez votre compte par e-mail, puis connectez-vous." },
  German: { auth_title: "Bei Yapper anmelden.", auth_intro: "Deine Gespräche und Fortschritte gehören zu deinem Konto.", auth_email: "E-Mail", auth_password: "Passwort", auth_signin: "Anmelden", auth_signup: "Konto erstellen", auth_signout: "Abmelden", auth_check_email: "Bestätige dein Konto per E-Mail und melde dich dann an." },
  Portuguese: { auth_title: "Entre no Yapper.", auth_intro: "Suas conversas e seu progresso pertencem à sua conta.", auth_email: "E-mail", auth_password: "Senha", auth_signin: "Entrar", auth_signup: "Criar conta", auth_signout: "Sair", auth_check_email: "Confirme sua conta por e-mail e depois entre." },
};
for (const [language, strings] of Object.entries(AUTH_STRINGS)) Object.assign(PLACEMENT[language], strings);
const STARTUP_STRINGS = {
  English: { loading_account: "Loading your learning space…", retry: "Try again" },
  Italian: { loading_account: "Caricamento dei tuoi progressi…", retry: "Riprova" },
  Spanish: { loading_account: "Cargando tu progreso…", retry: "Reintentar" },
  French: { loading_account: "Chargement de votre progression…", retry: "Réessayer" },
  German: { loading_account: "Dein Lernfortschritt wird geladen…", retry: "Erneut versuchen" },
  Portuguese: { loading_account: "Carregando seu progresso…", retry: "Tentar novamente" },
};
for (const [language, strings] of Object.entries(STARTUP_STRINGS)) Object.assign(PLACEMENT[language], strings);
const ACCESS_STRINGS = {
  English: { loading_review: "Loading your review cards…", access_pending_title: "Access awaiting approval", access_pending_text: "Your account is registered. An administrator must approve premium access before you can use Yapper." },
  Italian: { loading_review: "Caricamento delle schede di ripasso…", access_pending_title: "Accesso in attesa di approvazione", access_pending_text: "Il tuo account è registrato. Un amministratore deve approvare l’accesso premium prima che tu possa usare Yapper." },
  Spanish: { loading_review: "Cargando tus tarjetas de repaso…", access_pending_title: "Acceso pendiente de aprobación", access_pending_text: "Tu cuenta está registrada. Un administrador debe aprobar el acceso prémium antes de usar Yapper." },
  French: { loading_review: "Chargement de vos cartes de révision…", access_pending_title: "Accès en attente d’approbation", access_pending_text: "Votre compte est enregistré. Un administrateur doit approuver votre accès premium avant de pouvoir utiliser Yapper." },
  German: { loading_review: "Deine Lernkarten werden geladen…", access_pending_title: "Zugang wartet auf Freigabe", access_pending_text: "Dein Konto ist registriert. Vor der Nutzung von Yapper muss ein Administrator deinen Premiumzugang freigeben." },
  Portuguese: { loading_review: "Carregando seus cartões de revisão…", access_pending_title: "Acesso aguardando aprovação", access_pending_text: "Sua conta está registrada. Um administrador precisa aprovar o acesso premium antes que você use o Yapper." },
};
for (const [language, strings] of Object.entries(ACCESS_STRINGS)) Object.assign(PLACEMENT[language], strings);
const ADMIN_STRINGS = {
  English: { admin_link: "Manage accounts", admin_title: "Account approvals", admin_intro: "Approve registered accounts or deny their access.", admin_loading: "Loading accounts…", admin_previous: "Previous", admin_next: "Next", admin_page: "{start}–{end} of {total}", admin_role: "Administrator", admin_pending: "Pending", admin_active: "Approved", admin_revoked: "Denied", admin_expired: "Expired", admin_approve: "Approve", admin_deny: "Deny access", admin_confirm_deny: "Deny access for {email}?" },
  Italian: { admin_link: "Gestisci account", admin_title: "Approvazione account", admin_intro: "Approva gli account registrati o nega l’accesso.", admin_loading: "Caricamento degli account…", admin_previous: "Precedenti", admin_next: "Successivi", admin_page: "{start}–{end} di {total}", admin_role: "Amministratore", admin_pending: "In attesa", admin_active: "Approvato", admin_revoked: "Negato", admin_expired: "Scaduto", admin_approve: "Approva", admin_deny: "Nega accesso", admin_confirm_deny: "Negare l’accesso a {email}?" },
  Spanish: { admin_link: "Gestionar cuentas", admin_title: "Aprobación de cuentas", admin_intro: "Aprueba cuentas registradas o deniega el acceso.", admin_loading: "Cargando cuentas…", admin_previous: "Anterior", admin_next: "Siguiente", admin_page: "{start}–{end} de {total}", admin_role: "Administrador", admin_pending: "Pendiente", admin_active: "Aprobada", admin_revoked: "Denegada", admin_expired: "Caducada", admin_approve: "Aprobar", admin_deny: "Denegar acceso", admin_confirm_deny: "¿Denegar acceso a {email}?" },
  French: { admin_link: "Gérer les comptes", admin_title: "Approbation des comptes", admin_intro: "Approuvez les comptes inscrits ou refusez leur accès.", admin_loading: "Chargement des comptes…", admin_previous: "Précédent", admin_next: "Suivant", admin_page: "{start}–{end} sur {total}", admin_role: "Administrateur", admin_pending: "En attente", admin_active: "Approuvé", admin_revoked: "Refusé", admin_expired: "Expiré", admin_approve: "Approuver", admin_deny: "Refuser l’accès", admin_confirm_deny: "Refuser l’accès à {email} ?" },
  German: { admin_link: "Konten verwalten", admin_title: "Kontofreigaben", admin_intro: "Registrierte Konten freigeben oder den Zugriff verweigern.", admin_loading: "Konten werden geladen…", admin_previous: "Zurück", admin_next: "Weiter", admin_page: "{start}–{end} von {total}", admin_role: "Administrator", admin_pending: "Ausstehend", admin_active: "Freigegeben", admin_revoked: "Gesperrt", admin_expired: "Abgelaufen", admin_approve: "Freigeben", admin_deny: "Zugriff sperren", admin_confirm_deny: "Zugriff für {email} sperren?" },
  Portuguese: { admin_link: "Gerenciar contas", admin_title: "Aprovação de contas", admin_intro: "Aprove contas registradas ou negue o acesso.", admin_loading: "Carregando contas…", admin_previous: "Anterior", admin_next: "Próximo", admin_page: "{start}–{end} de {total}", admin_role: "Administrador", admin_pending: "Pendente", admin_active: "Aprovada", admin_revoked: "Negada", admin_expired: "Expirada", admin_approve: "Aprovar", admin_deny: "Negar acesso", admin_confirm_deny: "Negar acesso a {email}?" },
};
for (const [language, strings] of Object.entries(ADMIN_STRINGS)) Object.assign(PLACEMENT[language], strings);

export const getUiLanguage = () => ui;
export const getLocale = () => CODES[ui];

export function t(key, vars = {}) {
  const s = PLACEMENT[ui]?.[key] ?? STRINGS[ui][key] ?? PLACEMENT.English[key] ?? STRINGS.English[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
}

// Name of a language in the interface language. inSentence: lowercase where the language requires it.
export function langName(language, { inSentence = false } = {}) {
  const i = LANGS.indexOf(language);
  if (i < 0) return language;
  const name = NAMES[ui][i];
  return inSentence && LOWERCASE_IN_SENTENCE.has(ui) ? name.toLowerCase() : name;
}

// Browser language as a starting point before the learner has chosen one
export function browserLanguage() {
  const code = (navigator.language || "en").slice(0, 2);
  return Object.keys(CODES).find((l) => CODES[l] === code) || "English";
}

export function applyStatic(root = document) {
  root.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  root.querySelectorAll("[data-i18n-html]").forEach((el) => { el.innerHTML = t(el.dataset.i18nHtml); });
  root.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  root.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.title = t(el.dataset.i18nTitle);
    el.setAttribute("aria-label", el.title);
  });
  root.querySelectorAll("select[data-lang-options]").forEach((sel) => {
    const value = sel.value;
    sel.innerHTML = LANGS.map((l) => `<option value="${l}">${langName(l)}</option>`).join("");
    if (value) sel.value = value;
  });
}

export function setUiLanguage(language) {
  const next = STRINGS[language] ? language : "English";
  ui = next;
  document.documentElement.lang = CODES[ui];
  applyStatic();
  listeners.forEach((fn) => fn(ui));
  window.dispatchEvent(new CustomEvent("tutor:ui-language", { detail: ui }));   // React parts listen to this
}

export function onUiLanguageChange(fn) { listeners.push(fn); }

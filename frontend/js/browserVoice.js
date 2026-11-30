// Browser voice needs no OpenRouter speech credits. Recognition support depends on the browser.
const CODES = { Italian: "it-IT", Spanish: "es-ES", French: "fr-FR", English: "en-US",
                German: "de-DE", Portuguese: "pt-PT" };

export function browserRecognitionAvailable() {
  return !!(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function listenInBrowser(language) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) throw new Error("This browser does not support speech recognition. Please type your message.");
  const recognition = new Recognition();
  recognition.lang = CODES[language] || "it-IT";
  recognition.continuous = false;
  recognition.interimResults = false;
  let transcript = "";
  let settled = false;
  let resolveResult, rejectResult;
  const result = new Promise((resolve, reject) => { resolveResult = resolve; rejectResult = reject; });
  recognition.onresult = (event) => {
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) transcript += ` ${event.results[i][0].transcript}`;
    }
  };
  recognition.onerror = (event) => {
    if (!settled) { settled = true; rejectResult(new Error(`Browser speech recognition: ${event.error}`)); }
  };
  recognition.onend = () => {
    if (!settled) { settled = true; resolveResult(transcript.trim()); }
  };
  recognition.start();
  return {
    result,
    stop: () => { try { recognition.stop(); } catch { /* already ended */ } },
    cancel: () => { recognition.abort(); if (!settled) { settled = true; resolveResult(""); } },
  };
}

export function browserSpeechAvailable() {
  return !!(window.speechSynthesis && window.SpeechSynthesisUtterance);
}

export function stopBrowserSpeech() {
  if (browserSpeechAvailable()) window.speechSynthesis.cancel();
}

export function speakInBrowser(text, language, rate = 1) {
  if (!text || !browserSpeechAvailable()) return Promise.resolve();
  stopBrowserSpeech();
  const utterance = new window.SpeechSynthesisUtterance(text);
  utterance.lang = CODES[language] || "it-IT";
  utterance.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  utterance.voice = voices.find((v) => v.lang.toLowerCase() === utterance.lang.toLowerCase()) ||
    voices.find((v) => v.lang.toLowerCase().startsWith(utterance.lang.slice(0, 2).toLowerCase())) || null;
  return new Promise((resolve) => {
    utterance.onend = utterance.onerror = resolve;
    window.speechSynthesis.speak(utterance);
  });
}

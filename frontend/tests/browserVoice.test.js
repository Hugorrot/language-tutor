import { test } from 'node:test';
import assert from 'node:assert/strict';

globalThis.window = {};
const voice = await import('../js/browserVoice.js');

test('browser recognition returns a final transcript in the target language', async () => {
  class Recognition {
    constructor() { Recognition.last = this; }
    start() {}
    stop() { this.onresult({ resultIndex: 0, results: [Object.assign([{ transcript: 'Ciao a tutti' }], { isFinal: true })] }); this.onend(); }
    abort() { this.onend(); }
  }
  window.webkitSpeechRecognition = Recognition;
  assert.equal(voice.browserRecognitionAvailable(), true);
  const session = voice.listenInBrowser('Italian');
  assert.equal(Recognition.last.lang, 'it-IT');
  session.stop();
  assert.equal(await session.result, 'Ciao a tutti');
});

test('browser synthesis chooses a matching voice and plays the tutor reply', async () => {
  class Utterance { constructor(text) { this.text = text; } }
  window.SpeechSynthesisUtterance = Utterance;
  window.speechSynthesis = {
    cancel() {}, getVoices: () => [{ lang: 'it-IT', name: 'Italian' }],
    speak: (utterance) => { window.lastUtterance = utterance; queueMicrotask(() => utterance.onend()); },
  };
  assert.equal(voice.browserSpeechAvailable(), true);
  await voice.speakInBrowser('Buongiorno', 'Italian', 0.8);
  assert.equal(window.lastUtterance.voice.name, 'Italian');
  assert.equal(window.lastUtterance.rate, 0.8);
});

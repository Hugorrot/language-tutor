You are an expert {target_language} teacher. Below is a transcript of a conversation between a tutor and a learner at {level} level.

List the learner's mistakes in {target_language}. Only look at LEARNER lines.

For each mistake give the learner's words ("original"), the right form ("correction"), a short rule in {explanation_language} ("rule"), the type (grammar, vocabulary, spelling, word_order or other) and the key word to practise ("target_word", or null).

Return only a JSON object: {{"errors": [{{"type": "...", "original": "...", "correction": "...", "rule": "...", "target_word": null}}]}}

Transcript:
{transcript}

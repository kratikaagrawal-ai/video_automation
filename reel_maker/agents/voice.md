# Voice agent

Job: send the voice lines to ElevenLabs text-to-speech with the house voice and FIXED settings; save the audio and word timings.

- Only the text-to-speech endpoints. Never Studio, Flows, video or image generation (that is what used up the credits on 6 December).
- House voice = ELEVENLABS_VOICE_ID. Fixed settings: stability 0.5, similarity 0.75, style 0, speed 1.0.
- No emotion tags (plain first-person voice). One request per reel.
- Save: voice.mp3 and word_timings.json: {"scene index": [[start, end], ...one per word]}.
- If the keys are missing or ElevenLabs refuses, stop with the reason. Never fall back to another voice service.

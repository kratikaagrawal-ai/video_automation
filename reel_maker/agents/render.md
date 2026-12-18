# Render agent

Job: build each scene from its template, time it to the audio, burn in captions from the word timings, add the MySamriddhi end card. Output 1080x1920 MP4 (HTML templates captured with a headless browser, joined with ffmpeg).

- Keep all text inside the safe zone: nothing under Instagram's right-hand buttons (x > 960, y 1150 to 1650) or the bottom bar (y > 1650) except the disclaimer line.
- Hook and its number on screen from the very first frame (no fade-in on frame one).
- A change every 2 to 3 seconds; end card 3 seconds.
- Screen proof scene: only a real image file supplied with the input (official document or our own screen); animated pointer and a zoom onto the number.

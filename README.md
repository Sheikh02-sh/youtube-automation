# AI YouTube Shorts Automation Tool

Topic -> AI script (Ollama) -> title/description/tags -> voiceover (Piper or ElevenLabs) -> Pixabay clips ->
FFmpeg edit (9:16 crop, transitions) -> animated rounded captions -> final MP4 -> optional YouTube upload.

## 1. Requirements (Windows)
1. **Python 3.10+** (tick "Add Python to PATH")
2. **FFmpeg** - download from https://www.gyan.dev/ffmpeg/builds/ , extract, add the `bin` folder to PATH.
   Verify: `ffmpeg -version` and `ffprobe -version`
3. **Ollama** - https://ollama.com/download , then: `ollama pull llama3.2`  (make sure Ollama is running)
4. **Piper TTS** - https://github.com/rhasspy/piper/releases (Windows zip, extract e.g. to `C:\piper`).
   Download a voice (e.g. `en_US-lessac-medium.onnx` **and** `en_US-lessac-medium.onnx.json`) from
   https://huggingface.co/rhasspy/piper-voices and put both files into the `piper_voices` folder.
   Set `PIPER_EXE=C:\piper\piper.exe` in `.env` (or `pip install piper-tts` and use `PIPER_EXE=python -m piper`).
5. **Pixabay API key** - free at https://pixabay.com/api/docs/

## 2. Install & run
```bat
cd youtube_shorts_automation
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
:: edit .env and set PIXABAY_API_KEY (and PIPER_EXE if needed)
python app.py
```
Open **http://localhost:5000** (use `localhost`, not `127.0.0.1`, so YouTube login works).

(macOS/Linux: `python3 -m venv venv && source venv/bin/activate`, then the same steps.)

## 3. Using it
Type a topic -> **Generate Short**. The log panel shows every step live. When done, play/download the Short.
All caption/voice/transition/YouTube options are in **Settings** (saved in your browser).
**Clear Cache** removes temp files, downloaded clips and audio; **Clear Shorts** deletes finished videos.

## 4. YouTube upload (OAuth 2.0)
1. https://console.cloud.google.com -> create a project -> **APIs & Services -> Library -> YouTube Data API v3 -> Enable**.
2. **OAuth consent screen**: External, add your Google account under *Test users*.
3. **Credentials -> Create credentials -> OAuth client ID -> Web application**.
   Authorized redirect URI: `http://localhost:5000/api/youtube/callback`
4. Download the JSON, save it as `client_secret.json` in the project folder.
5. In the app click **Connect YouTube**, approve access. Tick *Upload automatically* or use **Upload to YouTube** on any Short.
Privacy: private/public. Schedule: set a date/time (upload is private until then).
Note: unverified API projects upload as private until Google audits the project; default quota allows ~6 uploads/day.

## 4b. Error messages you may see
Missing FFmpeg, Ollama not running / model not pulled, invalid or missing Pixabay key, no clips found, missing Piper voice,
invalid ElevenLabs key, YouTube not connected / quota exceeded - each is logged in plain language in the log panel
and switches the page to the red error theme until the next successful action.

## 5. Project layout
See the structure in the assignment: `app.py`, `config.py`, `routes/`, `services/` (+`tts/`), `utils/`, `static/`, `templates/`, `media/`.
How it works: voiceover is generated per sentence so caption timing is exact; clip count = round(duration/8) clamped to 2-6;
clips are chosen randomly and previously used Pixabay IDs are avoided; final length = voiceover length.

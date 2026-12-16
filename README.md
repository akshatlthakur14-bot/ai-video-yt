# YOUR PAGE NAME: an AI video page

**Niche:** YOUR NICHE IN ONE LINE

One command in, one short vertical video out:

```bash
python make.py "your topic here"
```

You get `output/<date>-<topic>.mp4` (1080×1920, about 25 s, captions burned in) and a `.json` next to it with the script and a ready-to-paste post caption.

## What it does

| Step | Tool | What happens |
|---|---|---|
| 1. Topic | you, `topics.txt`, or Claude | Give a topic, take the next line of `topics.txt` (`--next`), or give nothing and Claude picks a new one it hasn't covered yet (`output/history.json`) |
| 2. Script | `claude -p` | A hook in the first 2 s, one idea, a payoff and a follow line, in 55–75 words. Returned as JSON with stock-footage search terms |
| 3. Voice | edge-tts (free) | Neural voice plus **timings for each word** |
| 4. Visuals | Pexels API (free) | Portrait stock clips for each search term, a cut every ~2.8 s with a slow push-in. Falls back to animated gradients if there's no key |
| 5. Captions | ASS + libass | 3 words at a time, the word being spoken highlighted, a pop-in on each phrase, a title card for the hook, a page tag at the top |
| 6. Video | ffmpeg | Puts it all together, with optional background music from `assets/music/*.mp3` at 12% volume |

## Setup (5 minutes)

```bash
# 1. ffmpeg   (mac: brew install ffmpeg · windows: winget install ffmpeg · linux: apt install ffmpeg)
# 2. python deps
pip install -r requirements.txt
# 3. Claude Code CLI (it writes the scripts), logged in with your Pro plan
npm install -g @anthropic-ai/claude-code && claude
# 4. keys
cp .env.example .env     # paste your free Pexels key: https://www.pexels.com/api/
```

Edit `page.json` to set the page name, niche, audience, tone, voice and accent colour.

## Commands

```bash
python make.py "topic"                                   # a topic you choose
python make.py                                           # Claude picks a fresh topic
python make.py --next                                    # next unused line of topics.txt
python make.py --script examples/sample_script.json      # skip the LLM step
python make.py --script examples/sample_script.json --offline   # test render: no TTS, no Pexels, no network
```

## Scheduled run

`.github/workflows/daily.yml` makes a video every day at 09:00 IST and commits it to `output/`. You can also start it by hand from the Actions tab and give it a topic. It needs two repo secrets: `ANTHROPIC_API_KEY` and `PEXELS_API_KEY`.

## Rules this repo follows

- No keys in git: `.env` is gitignored. Secrets live in `.env` locally and in GitHub Secrets for the scheduled run.
- Only footage with the right to use it: Pexels (free licence), with no real person's face or voice used without consent and no copyrighted music. Only put music you have the rights to in `assets/music/`.
- Font: Anton (SIL Open Font License), bundled in `assets/fonts/`.

# IN THIS TOWN

**Niche:** Roblox-style animated "what-if world rule" stories, told in 60 seconds by a kid narrator, the Green Hat Kid.
*"In this town, every time you tell a lie, you shrink an inch."*

## Fully automatic: idea in, video out

```bash
python auto.py "In this town, every time you yawn, you float"
```

This writes the episode, renders the video, uploads it to YouTube (if the `YT_*` keys are set) and commits and pushes it. In the cloud, the **publish** workflow does the same from the Actions tab (see below).

## One command per step

```bash
python town.py new "In this town, every time you yell, you turn into a giant"   # write the episode
python town.py voice  episodes/<episode>                                         # free voiceover.mp3 + voiceover.srt only
python town.py render episodes/<episode>                                         # make the video
python town.py all "In this town, ..."                                           # both at once
```

| Step | Tool | Output |
|---|---|---|
| 1. Rule | you or `topics.txt` | one "In this town..." rule |
| 2. Script and storyboard | `claude -p` | `episodes/<ep>/episode.json`: a 159-word voiceover in 6 blocks (hook, world, "but me?", conflict, climax, heart), a character bible and 4–6 timed shots per clip |
| 3. Video prompts | `town.py` | `prompts/clip1..6.json`, one self-contained prompt per clip (style block, the bible text word for word, timed shots, negative prompt), plus `EPISODE.md` with everything in one place |
| 4. Clips | your video generator | save the six 10-second clips as `episodes/<ep>/clips/clip1.mp4 … clip6.mp4` |
| 5. Voice | ElevenLabs (if you have a key) or edge-tts (free; default voice Andrew) | one voiceover block per clip, placed at that clip's first cut and sped up to 1.2× at most so the words stay on their shots |
| 6. Final video | ffmpeg + libass | `output/<ep>.mp4`: 1080×1920, 60 s, captions 3 words at a time with the spoken word highlighted, an "IN THIS TOWN" tag at the top |

`render` works before you have any clips: missing clips become labelled placeholders, so you can check timing first.

## Setup

```bash
# ffmpeg   (mac: brew install ffmpeg · windows: winget install ffmpeg)
pip install -r requirements.txt
npm install -g @anthropic-ai/claude-code && claude     # log in once
cp .env.example .env                                    # optional: ElevenLabs key + voice id
```

## Automation (GitHub Actions)

- **`new-episode.yml`** runs every Monday (or by hand with a topic). It takes the next rule from `topics.txt`, writes the episode and commits the prompts. Needs the `ANTHROPIC_API_KEY` secret.
- **`render.yml`** runs whenever clips are pushed. It renders every episode that has all 6 clips and commits `output/<ep>.mp4`. Uses the `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` secrets if they're set, otherwise edge-tts.

## Episodes

| Episode | Status |
|---|---|
| [The Town Where Lies Make You Shrink](episodes/lies-make-you-shrink/EPISODE.md) 🤏😳 | prompts ready |

## Rules this repo follows

- No keys in git. `.env` is gitignored, and CI uses GitHub Secrets.
- Original story and characters, no real person's face or voice, and no copyrighted music (any music in `assets/music/` must be licensed).
- The generated clips have no on-screen text. Captions are added only in the final render (`--no-captions` turns them off).
- Font: Anton (SIL Open Font License).

`make.py` is the earlier stock-footage pipeline (Pexels plus edge-tts). `town.py` reuses its caption and ffmpeg helpers.

## Publish to YouTube automatically

1. In Google Cloud Console, enable **YouTube Data API v3** and create an OAuth client (type: Desktop app).
2. Put `YT_CLIENT_ID` and `YT_CLIENT_SECRET` in `.env`, then run `python upload.py --auth` and sign in with the channel's Google account. It prints `YT_REFRESH_TOKEN`.
3. Add `ANTHROPIC_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN` as GitHub repo secrets.
4. Go to **Actions → publish → Run workflow**, type your idea, and it writes, renders, uploads and commits.

Uploads are public, and `page.json` marks them as made for kids (change `made_for_kids` if that's wrong for your channel). Videos with placeholder clips are never uploaded. Note: until Google audits your API project, uploads through the API are forced to private.

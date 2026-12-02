# Record the Siemens webinar (runbook for Claude)

Goal: record the whole webinar video, picture and sound, while the user does something else.
The user only says "yes". Claude starts the recording, checks on it, and stops it at the end.

Setup was done and tested on 2026-11-12: a test recording had picture and sound,
even with the Mac muted.

## What is installed

- OBS 33 (`/Applications/OBS.app`), with permission to record the screen and system audio.
- OBS remote control (obs-websocket) on port 4455. Password in `.obs-password`.
- `rec.py`: `setup`, `windows`, `start [TITLE_PART]`, `status`, `stop`. Run with `uv run -q rec.py ...`.
  `start` opens OBS by itself if needed and keeps the Mac awake until `stop`.
- Recordings go to `recordings/<date> <time>.mov` in this folder (`start` sets the OBS folder each time), 1920x1080 at 30 fps, Chrome's sound only (no microphone).

## Webinar

- URL: https://digitalenterprise.webinar.siemens.com/engineering-neu-gedacht-nutzen-sie/6790f71fb99ee6d6d09e/room
- Length: about 42–45 minutes (the player showed 41:25 close to the end).
- The player remembers the last position. It does not start at 0:00 by itself.

## Steps

1. Browser: `tabs_context_mcp` with `createIfEmpty: true`. Use the webinar tab if it is in the group,
   otherwise navigate to the URL. If "Dem Webinar beitreten" shows, click it.
2. Close Chrome pop-ups that cover the page. Make the Chrome window large (`resize_window`, for example 1600x1000).
3. `uv run -q rec.py windows | grep -i engineering` must show exactly one window.
   If there are two, ask the user to close the other webinar tab.
4. Hover over the video to show the controls. Click the far left end of the progress bar
   (the thin bar under the controls) to jump to 0:00. Keep it paused.
5. `uv run -q rec.py start`, then click play. Check that the time in the player moves.
6. While recording: every ~5 minutes run `uv run -q rec.py status` (time and MB must grow)
   and check that the player time still moves. Short updates to the user.
7. End: when the player time stops at the end, wait 5 seconds, then `uv run -q rec.py stop`.
8. Check the file: `ffprobe` (video and audio streams, length about the webinar length) and
   `ffmpeg -i FILE -af volumedetect -vn -f null -` (mean volume around -15 to -25 dB, not -91 dB).
   Report the file path and size to the user.

## Extract frames (optional, after step 8)

Use the CTE skill `cte-skills:video-to-agent-notes`. Its script finds scene changes (slide changes).
Each recording gets its own folder `frames/<recording name>/`, so recordings never mix:

```
REC="2026-11-12 21-12-59"   # file name without .mov
~/Dev/gitlab/cteapps/cte-skills/skills/video-to-agent-notes/scripts/extract_frames.sh \
  "recordings/$REC.mov" "frames/$REC" 0.03
```

- Output: `NNN_MMmSSs.png` (order and timestamp) in that folder. The skill's `frames.md` goes there too.
- Threshold `0.03` fits slides. Aim for 5 to 60 frames: too many, raise it; slides missing, lower it.
- The skill can also read every frame and write a timestamped `frames.md`.

## Known problems and fixes

- OBS answers "code 207, not ready" right after starting. `rec.py` waits and retries.
- The "Auto-Configuration Wizard" blocks OBS. It should not appear again. If recording does not start, run
  `osascript -e 'tell application "System Events" to get name of every window of process "OBS"'`
  and close a dialog with
  `osascript -e 'tell application "System Events" to tell process "OBS" to click button "Cancel" of window "<name>"'`.
- Sound at -91 dB means the video was paused or at its end, not that capture is broken.
- Do not minimise the Chrome window. Other windows on top are fine. The Mac must not be closed or locked.

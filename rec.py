# /// script
# requires-python = ">=3.11"
# dependencies = ["obsws-python"]
# ///
"""Record one Chrome window (picture and sound) with OBS, without anyone watching.

Usage:
  uv run rec.py setup                 # once: create the OBS scene and sources
  uv run rec.py start [TITLE_PART]    # pick the Chrome window whose title contains TITLE_PART, start recording
  uv run rec.py status                # is it recording, for how long, how big
  uv run rec.py stop                  # stop recording, print the file path

`start` also keeps the Mac and its display awake until `stop`.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import obsws_python as obs

HERE = Path(__file__).resolve().parent
PASSWORD_FILE = HERE / ".obs-password"
CAFFEINATE_PID_FILE = HERE / ".caffeinate.pid"
RECORD_DIR = HERE / "recordings"

SCENE = "Webinar"
VIDEO_INPUT = "Chrome window"
AUDIO_INPUT = "Chrome audio"
CHROME = "com.google.Chrome"
DEFAULT_TITLE_PART = "Engineering neu gedacht"

# Values of the `type` setting of OBS's macOS capture sources.
SCREEN_CAPTURE_WINDOW = 1
AUDIO_CAPTURE_APPLICATION = 1


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "setup":
        setup(connect())
    elif command == "start":
        title_part = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_TITLE_PART
        start(connect(), title_part)
    elif command == "windows":
        for window_id, title in windows(connect()):
            print(window_id, title)
    elif command == "status":
        status(connect())
    elif command == "stop":
        stop(connect())
    else:
        sys.exit(__doc__)


def connect():
    """Connect to OBS, opening OBS in the background first if it isn't running."""
    password = PASSWORD_FILE.read_text().strip()
    for attempt in range(30):
        try:
            client = obs.ReqClient(host="localhost", port=4455, password=password, timeout=5)
            client.get_scene_list()  # fails with code 207 while OBS is still starting
            return client
        except (ConnectionRefusedError, OSError, obs.error.OBSSDKRequestError):
            if attempt == 0:
                subprocess.run(["open", "-g", "-a", "OBS", "--args",
                                "--minimize-to-tray", "--disable-shutdown-check"])
            time.sleep(1)
    sys.exit("Could not reach OBS on port 4455. Is OBS open and is its websocket server on?")


def setup(client):
    scenes = [s["sceneName"] for s in client.get_scene_list().scenes]
    if SCENE not in scenes:
        client.create_scene(SCENE)
    client.set_current_program_scene(SCENE)

    inputs = client.get_input_list().inputs
    for i in inputs:  # OBS adds the microphone by default; record Chrome only
        if i["inputKind"] == "coreaudio_input_capture":
            client.remove_input(i["inputName"])
    inputs = [i["inputName"] for i in inputs]
    if VIDEO_INPUT not in inputs:
        client.create_input(SCENE, VIDEO_INPUT, "screen_capture",
                            {"type": SCREEN_CAPTURE_WINDOW, "show_cursor": False}, True)
    if AUDIO_INPUT not in inputs:
        client.create_input(SCENE, AUDIO_INPUT, "sck_audio_capture",
                            {"type": AUDIO_CAPTURE_APPLICATION, "application": CHROME}, True)

    client.set_video_settings(30, 1, 1920, 1080, 1920, 1080)
    set_record_directory(client)
    print(f"Set up: scene '{SCENE}', 1920x1080 at 30 fps, files go to {RECORD_DIR}")


def set_record_directory(client):
    RECORD_DIR.mkdir(exist_ok=True)
    client.set_record_directory(str(RECORD_DIR))


def start(client, title_part):
    if client.get_record_status().output_active:
        sys.exit("Already recording.")

    window_id = find_window(client, title_part)
    client.set_input_settings(VIDEO_INPUT, {"type": SCREEN_CAPTURE_WINDOW, "window": window_id}, True)
    fit_to_canvas(client)

    set_record_directory(client)
    keep_awake()
    client.start_record()
    print(f"Recording window {window_id}.")


def find_window(client, title_part):
    """Return the ID of the one window whose title contains title_part."""
    all_windows = windows(client)
    matches = [(i, t) for i, t in all_windows if title_part.lower() in t.lower()]
    if len(matches) != 1:
        listing = "\n  ".join(f"{i} {t}" for i, t in (matches or all_windows))
        sys.exit(f"Need exactly one window titled '*{title_part}*', found {len(matches)}:\n  {listing}")
    return matches[0][0]


def windows(client):
    items = client.get_input_properties_list_property_items(VIDEO_INPUT, "window").property_items
    return [(i["itemValue"], i.get("itemName") or "") for i in items]


def fit_to_canvas(client):
    """Scale the window to fill 1920x1080, keeping its proportions."""
    item_id = client.get_scene_item_id(SCENE, VIDEO_INPUT).scene_item_id
    client.set_scene_item_transform(SCENE, item_id, {
        "positionX": 0, "positionY": 0,
        "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsAlignment": 0,
        "boundsWidth": 1920, "boundsHeight": 1080,
    })


def status(client):
    s = client.get_record_status()
    if not s.output_active:
        print("Not recording.")
        return
    print(f"Recording: {s.output_timecode}, {s.output_bytes / 1e6:.0f} MB")


def stop(client):
    if not client.get_record_status().output_active:
        print("Not recording.")
    else:
        print(f"Saved: {client.stop_record().output_path}")
    let_sleep()


def keep_awake():
    """Stop the Mac and its display from sleeping; a sleeping display records black."""
    let_sleep()
    process = subprocess.Popen(["caffeinate", "-dimsu"], start_new_session=True)
    CAFFEINATE_PID_FILE.write_text(str(process.pid))


def let_sleep():
    if CAFFEINATE_PID_FILE.exists():
        try:
            os.kill(int(CAFFEINATE_PID_FILE.read_text()), signal.SIGTERM)
        except (ProcessLookupError, ValueError):
            pass
        CAFFEINATE_PID_FILE.unlink()


if __name__ == "__main__":
    main()

# Promo video build

`docs/media/teehee-promo.{mp4,webm,gif}` and `-poster.png` are built by
`build_promo.py` from the **real desktop-app screenshots** already in
`docs/screenshots/`. No UI is mocked or redrawn: each app frame is a real
screenshot of the NSH desktop app, placed in a rounded window frame.

There is no live cross-machine capture in the video. It was built on a
Windows machine without a Mac on the same LAN, so it tells the story with the
repo's real screens plus drawn title cards, a two-device signal diagram, and a
packet-format strip. All sizes, defaults (200 ms prebuffer, 3 ms chunks, 25-byte
header, UDP port 5000) come from the code and docs in this repo.

## What it does

`build_promo.py` composes 33 seconds of 1920 × 1080, 30 fps silent frames with
Pillow and pipes them to ffmpeg:

1. Title card.
2. Two-sides diagram: Windows PC sender → UDP/LAN → Mac receiver.
3. Real `stream-live.png` screen (live sender).
4. Real `receive-listening.png` screen (receiver waiting).
5. Real `receivers.png` and `audio.png` screens side by side.
6. Real `diagnostics.png` screen.
7. Protocol strip: 25-byte header fields plus raw f32 PCM payload, and facts.
8. End card with links.

The non-stream screenshots have a thin strip of desktop around the window;
the script trims it so only the app window is shown.

## Run it again

Needs Python with Pillow and numpy, and `ffmpeg` on `PATH`.

```bash
python tools/promo/build_promo.py
python tools/promo/build_promo.py --stills   # also writes key frames to out/promo/stills/
```

`out/promo/` is ignored by git. Outputs go to `docs/media/`.

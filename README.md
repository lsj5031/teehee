# teehee

Stream Windows system audio to a Mac (or any LAN peer) over UDP. No AirPlay,
no Python audio stack, no codec, no installer, no runtime dependencies.

![teehee promo: title, the two sides, real desktop-app screens and the protocol strip](docs/media/teehee-promo.gif)

**The 33-second promo (silent):** the two sides, the real desktop-app screens
from this repo, and the packet format.
[MP4](docs/media/teehee-promo.mp4) ·
[WebM](docs/media/teehee-promo.webm) ·
[Poster](docs/media/teehee-promo-poster.png).
It is built from the real screenshots by `python tools/promo/build_promo.py`
(see [`tools/promo/README.md`](tools/promo/README.md)).

teehee is one small Rust binary for the sender and the receiver, plus a native
desktop app in [`gui/`](gui/) built with [NSH](https://nsh.dev/). The sender
captures whatever Windows is playing through WASAPI loopback; the receiver
plays it through the default output device on the other side of the LAN.

**Platform split:** the sender needs Windows (WASAPI loopback is a Windows
API). The receiver runs on macOS, Linux, or Windows.

A short write-up on what this solves and when to use something else:
[How to stream Windows audio to a Mac without AirPlay](docs/article-stream-windows-audio-to-mac.md).

## Why

AirPlay locks you to Apple devices, and the usual open-source alternatives need
a Python audio stack or a daemon. teehee is a single self-contained binary with
a 25-byte header and raw f32 PCM payload: no codec, no compression, no pairing,
no cloud. It works on any LAN where UDP can get through, and it is designed for
the unglamorous part of the problem — staying healthy for hours in the
background on a Windows machine.

## Set up on Windows and Mac

You need:

- A **Windows PC** as the sender. The default render endpoint must use an IEEE
  float mix format (the modern Windows default). Legacy PCM-only endpoints are
  not supported yet.
- A **Mac** as the receiver (or a Linux or Windows machine), on the same
  network.
- **UDP port 5000** open on both sides. Allow teehee through Windows Defender
  Firewall and the macOS Application Firewall when prompted.

You do not need Stereo Mix, a virtual audio cable, Python, or an installer.

### Option A: desktop app on Windows, receiver on the Mac

1. Download the Windows desktop bundle from
   [Releases](https://github.com/lsj5031/teehee/releases)
   (`teehee-gui-v0.4.0-windows-x86_64.zip`), unzip it, and run `teehee.exe`.
2. On the Mac, download the CLI bundle (`teehee-v0.4.0-aarch64-apple-darwin.tar.gz`
   for Apple Silicon, or `x86_64-apple-darwin` for Intel), unzip it, and start
   the receiver so it advertises on the LAN:

   ```bash
   ./teehee recv --port 5000 --mdns --prebuffer-ms 200 --stats
   ```

   The Mac desktop bundle can also receive: pick **Receive** in the app and
   press start.
3. In the Windows app, go to **Receivers** and pick the Mac found over mDNS,
   or add its IP address as `192.168.x.x:5000`. Then choose **System audio**
   on the Stream page and press **Start streaming**.

The desktop app is the supported interactive sender: it has startup at login,
reconnect after errors, a JSONL session log, and clock-drift compensation in
its own engine. Closing the window quits the app (there is no tray menu yet).

### Option B: CLI on both sides

Install the CLI from crates.io (this installs the `teehee` command; the crate
is named `teehee-audio` because `teehee` was taken):

```bash
cargo install teehee-audio
```

Or download the prebuilt CLI binary for each OS from
[Releases](https://github.com/lsj5031/teehee/releases), or build from source
with Rust 1.98+ (`cargo build --release`).

On the Mac (receiver):

```bash
./teehee recv --port 5000 --mdns --prebuffer-ms 200 --stats
```

On the Windows PC (sender), with system audio:

```powershell
.\teehee.exe send --mdns --chunk-ms 3 --capture-source=loopback --stats
```

Use `--host <mac-ip> --port 5000` instead of `--mdns` if mDNS is blocked on
your network or you have more than one receiver; `--mdns` picks the first
receiver it finds.

### First run

- WASAPI loopback can take **5–7 seconds** to produce its first audio after
  the sender starts. `packets_sent=0` during that time is normal.
- Loopback only sends data while Windows is playing audio. When nothing plays,
  the sender stays connected and resumes when audio starts again.
- If the Mac hears nothing, check the firewall rules and run `teehee recv`
  with `--mdns` (or pass the Mac's IP explicitly).
- Want a test without real audio? Add `--sine` to the sender and run both
  ends on one machine.

Need every flag, the wire format, tuning recipes, and troubleshooting? See the
[detailed reference](docs/reference.md).

## Screenshots

Real screens from the NSH desktop app in [`gui/`](gui/):

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/stream-live.png" alt="Live sender stream view" width="440"><br>
      <b>Stream — live sender</b>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/receive-listening.png" alt="Receiver waiting for a sender" width="440"><br>
      <b>Stream — receiving</b>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/receivers.png" alt="Receivers page" width="440"><br>
      <b>Receivers — mDNS and saved</b>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/audio.png" alt="Audio and network settings" width="440"><br>
      <b>Audio — source and quality</b>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="docs/screenshots/diagnostics.png" alt="Sender diagnostics" width="440"><br>
      <b>Diagnostics — plain-language checks and live counters</b>
    </td>
  </tr>
</table>

## Key features

- **One-way audio bridge.** Windows system audio (or a microphone, or a 440 Hz
  test tone) to a Mac, Linux box, or another Windows machine.
- **Desktop app with two roles.** Send on Windows, Receive on the Mac. It
  shows the signal path, live level, packets per second, drift, capture-ring
  fill, and plain-language health checks.
- **Low-latency jitter buffer.** A prebuffer gate, sequence reordering,
  underrun resync, and clock-drift compensation on both ends keep delay stable
  over long sessions.
- **mDNS discovery.** Find a receiver by name instead of an IP address, or
  enter `host:port` by hand.
- **Operable from the CLI too.** JSONL stats logs, a localhost-only TCP control
  port (pause, resume, volume, gain), and `--follow-system-volume` on Windows.
- **Raw PCM over UDP.** A 25-byte header per packet, so a receiver can join
  mid-stream and nothing needs encoding or decoding.

## Latency and audio facts

- Packets are a 25-byte little-endian header (`TEHE`, version, sequence,
  timestamp, sample rate, channels, format tag, payload length) plus raw f32
  PCM samples. There is no codec and no compression.
- Send format is 48 kHz stereo f32 on a typical Windows setup. The receiver
  resamples when its output device uses a different rate.
- Latency is **not a fixed number**; it depends on the network and the buffer
  settings. Defaults: receiver prebuffer gate **200 ms** and ring **2000 ms**;
  the desktop app's **Balanced** preset sends **3 ms** chunks (about 333
  packets/s, about 1.2 kB per packet, fits a 1500-byte MTU). The CLI's default
  chunk is 20 ms. For a lower-latency LAN, the reference has a recipe with a
  40 ms prebuffer, a 300 ms ring, and 5 ms chunks.
- The sender's capture ring defaults to 200 ms. Excess samples are dropped
  oldest-first so lag cannot grow without limit. Watch `capture_ring_ms`,
  `capture_latency_drops`, `capture_overruns`, and `send_drift_ppm` in stats.
- `--mtu` defaults to 1500 bytes. If packets exceed the envelope, the OS
  fragments them and a `fragmentations` counter rises; lower `--chunk-ms` or
  raise `--mtu`.

## Privacy and security

teehee sends **unencrypted, unauthenticated UDP**. Anyone who can reach the
receiver's port can listen to the stream or inject audio that the receiver
will play. Use it only on a trusted LAN, and never expose the receiver port to
the public internet. There is no account, telemetry, or cloud service.

## Known limits

- **Windows sender only for system audio.** WASAPI loopback is Windows-only;
  macOS and Linux can receive, or send from a default input device.
- **One sender to one receiver.** There is no fan-out, no browser client, and
  no mobile app. `--mdns` picks the first receiver it finds.
- **No encryption or authentication.**
- **No tray or menu-bar icon yet.** Closing the desktop app quits it, so
  start-at-login and auto-reconnect need the app to stay running.
- **No supported headless sender.** The desktop app is the supported sender;
  the old Task Scheduler / watchdog recipe is retired.
- **No audio when Windows is silent**, and the first samples arrive 5–7 s
  after start.
- **Not for ultra-low-latency use** such as live instrument monitoring, and
  there is no audio/video sync or recording to disk.
- **Legacy PCM-only render endpoints** are not supported.
- The desktop app is built with NSH and currently needs the `nsh` CLI to run
  from source (`cd gui && nsh run App.tsx`); release bundles are packaged by
  CI on version tags.

## Feedback

Use [GitHub Issues](https://github.com/lsj5031/teehee/issues) for bugs and
questions. Include what each side runs (OS, CLI or desktop app), the packet
stats if you have them, and your network setup (wired or Wi-Fi). Never paste
private addresses from a public network.

## Development

```bash
cargo build --release   # CLI binary
cargo test              # full Rust suite
cargo clippy --all-targets -- -D warnings
cd gui && nsh run App.tsx   # desktop app (supported sender)
python tools/promo/build_promo.py   # rebuild the promo video
```

`just` recipes wrap the common commands (`just ci`, `just build`, `just test`,
`just lint`, `just sender`).

## Docs

- [Detailed reference](docs/reference.md) — flags, protocol, deployment,
  tuning, troubleshooting
- [Article: stream Windows audio to a Mac](docs/article-stream-windows-audio-to-mac.md)
- [GUI design specification](docs/gui-design.md) — the app's design thesis and screens
- [GUI README](gui/README.md) — how the desktop app is structured
- [TLA+ specifications](specs/README.md) — jitter ring, prebuffer, sender pacing
- [Product page](https://lsj5031.github.io/teehee/) — the same story in one page

## License

MIT — see [LICENSE](LICENSE).

# How to stream Windows audio to a Mac without AirPlay

A Windows PC and a Mac on the same desk is a common setup: the PC runs a game, a call, or a render, and the Mac has the good speakers or the headphones already plugged in. Moving the sound across should take one command.

AirPlay does not help here. It runs one way, Apple to Apple. The usual open-source answers ask for a Python audio stack, a virtual audio cable, or a daemon you have to babysit. This post is about a smaller option: **teehee**, a single Rust binary that sends Windows system audio to a Mac (or any LAN peer) over plain UDP.

## What it does

teehee captures whatever Windows is playing through WASAPI loopback. It sends the raw audio to the receiver, which plays it through the default output device. There is no codec, no compression, no pairing step and no cloud service.

- One-way audio bridge: Windows system audio to a Mac, a Linux box or another Windows machine.
- Raw f32 PCM with a 25-byte header, so there is nothing to encode and nothing to decode.
- mDNS discovery, so the sender finds the receiver by name instead of an IP address.
- A jitter buffer with a prebuffer gate, sequence reordering, underrun resync and clock-drift compensation on both ends.
- Headless operation: JSONL stats, a small TCP control port, optional follow-system-volume, and Task Scheduler recipes with watchdogs and log rotation.

## Install

```bash
cargo install teehee-audio
```

This installs the command `teehee`. The crate is called `teehee-audio` because the name `teehee` was already taken on crates.io.

You need Rust installed. If you would rather not build it, download a prebuilt binary from the [releases page](https://github.com/lsj5031/teehee/releases).

One platform note: **the sender needs Windows.** Capture uses WASAPI loopback, which is a Windows API. The receiver runs on macOS, Linux or Windows.

## Send audio from the Windows PC

On the Windows machine:

```bash
teehee send
```

Point the sender at the Mac's address. The default port is 5000, and you can pass it inline:

If you would rather not type the IP, add `--mdns` and let the sender find a receiver that is advertising on the LAN. Some routers block mDNS between clients, so explicit addressing is the more reliable option.

```bash
teehee send --host 192.168.1.42:5000
```

## Receive audio on the Mac

On the Mac:

```bash
teehee receive
```

The receiver binds UDP port 5000 and plays to the default output device. Nothing else to set up.

## Measure it instead of guessing

teehee prints live counters, so you can check the link rather than trust it:

- **Packets per second** and a running send count.
- **Drift**, measured across the stream, not assumed.
- **Capture ring** fill in milliseconds, so you can see a stall before you hear it.
- **Fragmented** and **error** counters, which should stay at zero.

If the counters show fragments climbing, the packets are too large for the path. teehee has an MTU strategy choice for exactly this case; the smaller packet size trades a little efficiency for a link that survives.

## When to use something else

Be honest about the trade-offs:

- **Latency matters more than anything** (live monitoring while playing an instrument): use a wired audio interface instead. UDP over Wi-Fi has jitter that no buffer size removes.
- **You need many listeners or a browser client**: this is a one-to-one bridge, not a streaming server.
- **Security**: the stream is unencrypted on your LAN. Keep it on a network you trust. Do not forward the port to the internet.

## Why not just use AirPlay or a virtual cable

| Option | Works Windows → Mac | Extra runtime | Setup |
| --- | --- | --- | --- |
| AirPlay | No | None | Apple devices only |
| Virtual audio cable + streaming app | Yes | Driver + app | Device routing, per-app setup |
| Python audio stack + server | Yes | Python, dependencies | Two processes, config files |
| teehee | Yes | None, one binary | `teehee send` and `teehee receive` |

## The short version

If you want Windows audio on your Mac speakers with as little machinery as possible, install one binary on each side, run `teehee send` on Windows and `teehee receive` on the Mac. If the numbers look clean and the audio is in sync, you are done.

# Remote debugging on the Switch (profiler, monitors, scene tree and remote fs over Wi-Fi)

Tags: [FACT] measured or read in the code; [SOURCE] external documentation; [HYPOTHESIS] not yet confirmed on the console.
Nothing here was run on the Switch. What was tested on the Mac is in section 7.

Placeholders used below: `<switch-ip>` is the Switch's LAN IP, `<mac-ip>` is the Mac's LAN IP, `<tools-dir>` is the folder where `nxlink` and `run-debug.sh` live (see `docs/NXLINK-TEST.md`), and `<repo>` is the root of this repository.

## 1. What is new

`dist/debug-nro/PokemonBattleAdvanced.nro` is the **debug template** of bavvtm/godot-platform-switch (Godot 4.7.2, `target=template_debug`). Only the target changed relative to release (same Vulkan/NVK, Mesa release, no Jolt, `use_lto=no`; see `docs/BUILD.md`).

- [FACT] With the debug target, `main.cpp` compiles `--remote-debug`, `--remote-fs` and `--remote-fs-password` (`DEBUG_ENABLED`). In the new binary the string "compiled without debug" does not exist (0 occurrences; release has 3).
- [FACT] Compilation differences in `platform-overlay/detect.py`: debug uses `-O2 -g3` + `DEBUG_ENABLED` + `DEBUG_MEMORY_ENABLED`; release uses `-Os`. Symbols are removed at the end (`strip --all`), as in release.
- [FACT] The NACP, icon and romfs of the debug `.nro` are byte for byte the same as those of the current release `.nro` (compared across the three sections of the ASET block).
- [FACT] `OS.is_debug_build()` becomes `true`. The only use in the project's scripts is in `scripts/world/water.gd:127`.

## 2. Prerequisites

| Item | Value |
| --- | --- |
| Switch IP | `<switch-ip>` (DHCP; confirm) |
| Mac IP | `<mac-ip>` on `en0` [FACT, measured in this session]. Check with `ipconfig getifaddr en0` |
| Editor | Godot 4.7.2 (the Godot app, Homebrew `godot`). The editor version must match the template's |
| Network | Mac and Switch on the same subnet, without client isolation on the router |
| Switch | hbmenu in title mode (R when opening the takeover game), then **Y** (NetLoader), as in `run.sh` |

## 3. Step by step: profiler, monitors and live scene tree

### 3.1 On the Mac (before sending the .nro)

1. Open the project in the editor. Use the tree of the `.pck` that is on the SD (for example `work/port-v10-mobile`) so the editor's scripts are the same as the game's:
   `godot --editor --path <repo>/work/port-v10-mobile`
2. **Editor > Editor Settings > Network > Debug > Remote Host**: change `127.0.0.1` to `<mac-ip>` (or the current IP). [FACT] The debugger server listens on the address in this field; with `127.0.0.1` the Switch cannot reach it. Tested: with the field set to `<mac-ip>`, port 6007 accepts connections on the LAN IP and refuses them on `127.0.0.1`. The port is in `Remote Port` (6007).
3. Menu **Debug > Keep Debug Server Open**: on. [FACT] In the code (`debugger_editor_plugin.cpp`) this item keeps the server open for sessions started outside the editor. Without it, the server only listens while the editor is running the game itself.
4. macOS firewall (section 6): allow incoming connections for Godot.
5. Open the **Debugger** panel (bottom of the editor). It shows "Waiting for connection" until the Switch joins.

### 3.2 Send the .nro and connect

Simplest mode (uses the `.pck` already on the SD):

```
<tools-dir>/run-debug.sh debug <switch-ip>
```

Equivalent line (the script builds this):

```
cd <tools-dir>
./nxlink -a <switch-ip> -r 30 -s -p PokemonBattleAdvanced/PokemonBattleAdvanced.nro \
  --args "--remote-debug tcp://<mac-ip>:6007 --profiling" \
  <repo>/dist/debug-nro/PokemonBattleAdvanced.nro
```

- [FACT] nxlink's `--args` is a single argument; nxlink splits it into tokens on spaces and accepts single or double quotes (`nxlink.c`, `addExtraArgs`). [FACT] `build_setup_args` hands those arguments to `Main::setup` before those from `args.txt`.
- [FACT] `-p` is the full path including the file name, and the NetLoader **writes** the `.nro` to `sdmc:/switch/<caminho>` (see `docs/NXLINK-TEST.md`, Q5). With the `-p` above, the debug `.nro` **replaces the release `.nro` in that SD folder** (the `.pck` and the saves stay). To go back to release, send the release one with `run.sh`.
- `--profiling` **does not work in a remote session**: [FACT, 4.7.2 code] it calls `profiler_enable("scripts")`, and the "scripts" profiler only exists in the `LocalDebugger` (`--debug`/`local://`). With `--remote-debug` the log shows `Can't change profiler state, no profiler: 'scripts'` (harmless). Script data goes through the `servers` profiler; the addon in section 3.5 turns it on by itself. Without the addon, turn it on in **Debugger > Profiler > Start**.
- Other arguments: `EXTRA_ARGS="--verbose" run-debug.sh` appends at the end; `ARGS="..."` replaces everything. `DRY_RUN=1` only prints the line.
- stdout still goes to the Mac through nxlink (the `.nro` already calls `nxlinkStdio`); the log is kept in `work/nxlink-debug-HHMMSS.log`.

Once connected, the editor's Debugger shows the session and the scene tree's **Remote** tab shows the Switch's tree.

### 3.3 Using it against the overworld (11 fps median; spikes of 435 ms to 2.2 s)

1. Enter the overworld and stay still for about 30 s. Then walk through a stretch that has shown spikes.
2. **Debugger > Monitors**: tick FPS, Process, Physics Process, Navigation Process, Objects, Resources, Nodes, Orphan Nodes, Draw Calls, Primitives, Video Memory. [SOURCE] these are standard `Performance` monitors. Compare `Physics Process` (v9 measured `physics_ms` 28–38 in the overworld, `docs/OPT-V10.md`) with `Process`, and check whether `Draw Calls` and `Primitives` match the log (288–366 draws, 48–60 thousand primitives).
3. **Debugger > Profiler**: Start, walk for 20 s, Stop. Sort by **Self** and by **Total**. For the spikes of hundreds of ms, look at the graph's **Frame** column: a 435 ms to 2.2 s frame shows up as an isolated bar; select the frame and read its functions. If the spike has no script function, it comes from the engine (resource load, shader, physics) and the script profiler does not show it; use the `Process` monitor and the log.
4. **Debugger > Visual Profiler** (CPU/GPU per render region): [HYPOTHESIS] depends on GPU timestamps in Vulkan/NVK; it may not report GPU on the Switch. Test: if the regions come with GPU at zero, the data is not valid.
5. **Debugger > Network Profiler** is not relevant (offline game).
6. **Scene tree Remote tab**: click a node to see its properties live; the node count (`Nodes` monitor, ~13 thousand in the overworld) points to where there is excess. Edits in the remote tree only last until restart.
7. To export what you saw: **Profiler > Save CSV**, and the full nxlink log in `work/`.

### 3.4 Care when reading the numbers

- [FACT] The debug build is `-O2` with `DEBUG_ENABLED` and `DEBUG_MEMORY_ENABLED` (tracks allocations). The engine runs slower than release (`-Os`). The debug build's absolute milliseconds are **not** the release's.
- Use the data for **order and proportion** (who dominates the frame). To validate a gain, measure again on release with the telemetry that already exists.
- [HYPOTHESIS] Sending the debugger data and the connection itself use CPU and network; the script profiler turns on per-call instrumentation. Compare with `run-debug.sh plain` (debug without a connection) to separate the debugger's cost from the debug build's cost.

### 3.5 Recording the profiler to a file (addon `profiler_export`)

Source: `tools/addons/profiler_export/` (copied into `work/port-v10-mobile/addons/` and enabled in `project.godot`; backup `project.godot.bak-profiler-*`).

Flow:
1. Open the editor on `work/port-v10-mobile` with the plugin enabled (Project > Project Settings > Plugins: "Profiler Export"). Remote Host and Keep Debug Server Open as in 3.1.
2. `<tools-dir>/run-debug.sh debug <switch-ip>`. On connect, the addon turns on `profiler:servers` (scripts + servers) and `profiler:visual` by itself, with no click.
3. The files go to `work/profiler-AAAAMMDD-HHMMSS/` and are complete when the game closes (that is when `summary.txt`, `messages.csv`, `meta.json` are written):
   `performance.csv` (monitors, 1 line/s: the engine only sends 1x/s), `servers.csv` (times per frame), `servers_funcs.csv` (per server), `script_funcs.csv` (per function: calls, self, total, internal), `visual.csv` (render areas; `cpu_ms`/`gpu_ms` = duration, `*_ts_ms` = accumulated timestamp), `scene*.csv` (remote tree, optional).
4. Summary: `python3 -I tools/profiler_summary.py [pasta]` (with no folder it uses the most recent). Shows the top 15 by function, render CPU x GPU (mean, p95), windows with frames > 100 ms (`--slow-ms`), servers and nodes per script.

Options (editor environment variables): `PROFILER_EXPORT_DIR`, `PROFILER_EXPORT_MAX_FUNCS` (16..512, default 256), `PROFILER_EXPORT_NATIVE=1` (native calls), `PROFILER_EXPORT_SCENE_S=N` (requests the remote tree every N s; with ~7 thousand nodes the message is large, use with care on Wi-Fi), `PROFILER_EXPORT_ENABLE=servers,visual|none`, `PROFILER_EXPORT_OFF=1`.

How it works [FACT, 4.7.2]: `_has_capture/_capture` of `EditorDebuggerPlugin` only receive messages **without** a built-in handler; `performance:`, `servers:` and `visual:profile_frame` already have a handler, so they never get there. The addon finds the `ScriptEditorDebugger` node in the editor tree and connects to the `debug_data(msg, data)` signal, emitted for every message. The array formats are in the header of `recorder.gd`.

About scripts (.gdc): the `.pck` uses `script_export_mode=2` (compressed binary tokens). [HYPOTHESIS, not tested with the .pck] The profiler belongs to the GDScript VM (`DEBUG_ENABLED` of the debug template) and does not depend on the source text; the names come out as `res://x.gd::line::function`. Test on the console: if `script_funcs.csv` comes out empty with `servers.csv` full, the profiler's bottleneck is the .pck; the alternative is `servers` + `visual` + monitors + per-script counts from the remote tree (`PROFILER_EXPORT_SCENE_S`).

Measured on the Mac (official 4.7.2 editor as the game, `work/profiler-test-proj`, 1500 to 5000 Sprite2D with a script): ~117 messages/s, ~1,440 CSV lines/s (servers+funcs+visual), ~0.12 ms per message in the editor (≈1.4 % of one core). Cost in the game: within the noise (±0.3 ms of CPU per frame; `work/profiler-cost-matrix.txt`); the largest value was servers+visual, ≈ +0.5 ms/frame. On the Mac's Metal, `gpu_ms` comes out 0 (no GPU timestamp); on NVK it may be the same.

## 4. Remote filesystem (project on the Mac, without copying the 594 MB .pck)

[FACT] Godot's `--remote-fs` **does not read file by file over the network at runtime**. The client (`remote_filesystem_client.cpp`) connects to the editor's file server, receives the list, **downloads what changed into a local cache** and the game runs from that cache. Practical effect:

- First run: the client downloads all the project's files (the project has ~1.3 GB in `work/port-v10-mobile`, with the texture variants). Afterwards, only the files with a different modification date.
- The cache goes to the `--path` directory (default `.`, the working directory). **It writes to the SD**, so the script passes `--path sdmc:/switch/PokemonBattleAdvanced-remotefs`.
- The gain is no longer having to generate and copy the `.pck`: you edit a script on the Mac and the next send downloads only that. The game's loading does not get faster; it gets slower the first time.

Steps:

1. **On the SD (once, done by the owner)**: create `sdmc:/switch/PokemonBattleAdvanced-remotefs/`. The NetLoader does not create folders (`docs/NXLINK-TEST.md`). Do not put a `.pck` in that folder [HYPOTHESIS: a `.pck` next to the `.nro` would take priority over the remote fs].
2. On the Mac, clone the tree so the original stays clean: `cp -cR work/port-v10-mobile work/port-remotefs` (APFS clone, no disk cost at first). Open: `godot --editor --path <repo>/work/port-remotefs`.
3. Let the import finish. [FACT] The server only sends the variants the client declares: the Switch declares `etc2` and `astc` (`remote_filesystem_client.cpp`), and the project has `import_etc2_astc=true`, so the `.etc2.ctex` and `.astc.ctex` files must exist in `.godot/imported/`. Check that the editor finished importing before sending.
4. Menu **Debug > Small Deploy with Network Filesystem**: on. [FACT] This starts the file server on the port from `Editor Settings > Filesystem > File Server > Port` (6010). Optional password in the same place (`Password`).
5. Also turn on **Keep Debug Server Open** and set the Remote Host (section 3.1).
6. Send:
   ```
   <tools-dir>/run-debug.sh remotefs <switch-ip>
   ```
   Equivalent to `--args "--path sdmc:/switch/PokemonBattleAdvanced-remotefs --remote-fs <mac-ip>:6010 --remote-debug tcp://<mac-ip>:6007 --profiling"`, with `-p PokemonBattleAdvanced-remotefs/PokemonBattleAdvanced.nro`. With a password: `FS_PASSWORD=xxx run-debug.sh remotefs`, and the same password in the editor.
7. Read the nxlink log: `Remote Filesystem: Connecting...` should appear (only with `--verbose`; use `EXTRA_ARGS="--verbose"`) and then the game starting. Possible errors: `Could not connect to remotefs: <ip>:6010.` (network, firewall, file server off) and `Unable to open file for writing to remote filesystem cache` (missing folder or full SD).

[FACT] `user://` is `<folder of the .nro>/data`; with this separate folder the saves are empty and separate from the normal game's.

## 5. How the outgoing connection works in libnx (item verified in the code)

- [FACT] `godot_switch.cpp:19` calls `socketInitializeDefault()` before everything else and `socketExit()` on exit. The same stack already does `nxlinkStdio()` (outgoing TCP connection to the Mac, port 28771), and the project's logs in `work/nxlink-*.log` show stdout arriving. The same applies to the debugger's `connect`.
- [FACT] Godot uses `NetSocketUnix` (`drivers/unix/net_socket_unix.cpp`) because `OS_Switch` inherits from `OS_Unix`, with `UNIX_ENABLED`. The compiled object references `connect`, `poll`, `fcntl`, `ioctl`, `recv`, `send`, `setsockopt`; libnx exports `poll` and `getaddrinfo` (`nm libnx.a`). The debug `.nro` link closed with no missing symbol.
- [FACT] Nothing in the platform code (`godot_switch.cpp`, `os_switch.cpp`, `detect.py`) turns off networking, blocks `connect` or filters ports.
- Name resolution: use a **numeric IP** for both addresses. libnx's `getaddrinfo` depends on the console's DNS service [HYPOTHESIS about names]; the script already uses IPs.
- [HYPOTHESIS] A risk only the console shows: `ioctl(FIONREAD)` (used in `get_available_bytes`) may not be supported by Horizon's `bsd` service. `SO_NOSIGPIPE` exists in the libnx headers (`sys/socket.h`), so it does not block. If the session connects and drops right after, look first at `Remote Debugger: Unable to connect. State: ...` in the log.
- `socketInitializeDefault` uses libnx's default configuration (default TCP buffers and `bsd` sessions; I did not measure the values). The debugger traffic is small; the first `--remote-fs` sync is limited by the Wi-Fi and by those buffers [HYPOTHESIS].

## 6. Limits and warnings

- **macOS firewall.** [FACT] The firewall is on (`socketfilterfw --getglobalstate`: State = 1). Incoming connections from the Switch to Godot (6007, 6010) may be blocked until the app is allowed. On the first listen outside loopback, macOS asks "Accept incoming connections?" on the Mac: accept. From the command line (needs sudo, not run here): `sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add <Godot.app>` and `--unblockapp <Godot.app>`, where `<Godot.app>` is the path of the installed Godot app. To test the port with the editor open, use another device on the network: `nc -z <mac-ip> 6007`. On the Switch there is no tool; the test is the nxlink log.
- **Slower loading over the network.** With `remotefs`, the first sync moves the whole project over Wi-Fi (hundreds of MB to ~1.3 GB). With `debug`, the `.pck` comes from the SD and loading is the usual.
- **Slower debug build.** See 3.4. Do not use the debug times as a target.
- **RAM.** [HYPOTHESIS] `DEBUG_MEMORY_ENABLED` and the debugger use extra memory on a console with no headroom (see `docs/BUILD.md`, section "Not tested"). If the game dies from memory only in debug, do not conclude that release has the problem.
- **No encryption.** The debugger and the file server travel as plain text on the LAN. Use only on a home network; set a password on the file server.
- **Editor and template on the same version (4.7.2).** Another version refuses the protocol.
- **The editor is the server.** Closing the editor drops the session; the game on the Switch keeps running without the debugger.
- **Debug `.nro` on the SD.** After the tests, send the release again with `run.sh` so the debug one is not left as the folder's default.

## 7. What was verified on the Mac (without the console)

Isolated environment in `work/dbgtest/` (temporary HOME, minimal project; does not touch the owner's editor settings). Official Godot 4.7.2 (the installed Godot app), nothing installed.

- [FACT] Headless editor with `server_keep_open=true`: listens on `127.0.0.1:6007` (default); `nc -z 127.0.0.1 6007` accepts.
- [FACT] Game started with `godot --headless --path <proj> --remote-debug tcp://127.0.0.1:6007`: TCP connection `ESTABLISHED` between the two processes (lsof). I used the editor binary itself, which accepts `--remote-debug`; **there is no debug template for the Mac on this machine**, so the test exercises the protocol and the editor side, not the Switch code.
- [FACT] With `network/debug/remote_host = "<mac-ip>"` in `editor_settings-4.7.tres`, port 6007 listens on `<mac-ip>` and `nc -z <mac-ip> 6007` accepts; `127.0.0.1` starts refusing.
- Not tested: the file server (6010) on the Mac, the editor's graphical interface (the menus cited come from the 4.7.2 source code and the item names, not from a screenshot).

## 8. What only the console confirms

1. The Switch's session with the editor (connecting, showing the Remote tree, monitors and profiler with data).
2. That `Visual Profiler` returns GPU times on NVK.
3. `--remote-fs` end to end: sync, first-load time, writing the cache to the SD, and the priority of a neighboring `.pck`.
4. The behavior of `ioctl(FIONREAD)` and of DNS names in libnx.
5. Available memory with the debug build.
6. That the Mac's firewall lets the Switch's connection in without manual adjustment.

Minimal script for the owner: (a) section 3.1; (b) `run-debug.sh debug`; (c) check that the Debugger is connected; (d) only then `run-debug.sh remotefs`.

## 9. "Connection lost while reading packet payload" drop (round 2): cause, fix and test

> **Round 3 correction (section 10):** the analysis below gets the engine mechanism right, but got the side wrong. The message appears in the **editor's (Mac)** log, which is the one reading the stream sent by the Switch. debug-nro2's `NetSocketSwitch::recv` acts on the Switch's receive side and plays no part in this drop. That is why there was no `[SWNET]`.

### 9.1 Cause
- [FACT] `core/debugger/remote_debugger_peer.cpp` (4.7.2), `_read_in`, lines 133-159: after reading the 4-byte header (`get_partial_data(&size, 4)`), the code asks for the payload **in the same iteration**, without a new `wait(POLL_TYPE_IN)`. `StreamPeerSocket::read` (`core/io/stream_peer_socket.cpp`, ~130-190) with `p_block=false` returns `OK` with 0 bytes when `recv` gives `EWOULDBLOCK`, and line 156 (`err != OK || read == 0`) treats that as "Connection lost while reading packet payload" and calls `_disconnect_with_error`.
- [FACT] So it is enough for the payload to arrive in a TCP segment after the header for the engine to drop the connection. Nothing in the Switch's socket layer caused this through its own error: `NetSocketUnix::recv` maps `EAGAIN/EWOULDBLOCK` to `ERR_BUSY` correctly. The engine assumes header and payload arrive together.
- [FACT] Reproduced on the Mac with the real engine (official Godot 4.7.2 as the receiver, `work/debug-conn/mac_split_test.py`): whole packet OK; header, 300 ms pause, payload: **the same drop message**; header + 4 bytes and the rest in pieces: OK (a partial read in the middle of the payload is not the problem). Output in `work/debug-conn/mac-tests.log`.
- [HYPOTHESIS] On the Switch the plugin turns on the `servers` and `visual` profilers, which send large packets right at boot, and Horizon's Wi-Fi/`bsd` splits header and payload more often than loopback. I did not measure the real fragment on the console. I also did not confirm whether `ioctl(FIONREAD)` works (the fix covers both hypotheses; see 9.2).

### 9.2 Fix (platform only, without touching the engine)
`platform-overlay/net_socket_switch.{h,cpp}` and `switch_net_policy.h`, registered in `OS_Switch::initialize` (`NetSocketSwitch::make_default()`), plus one line in `SCsub`. Full diff: `work/debug-conn.diff`.
- `recv`: if it has just read exactly the 4 bytes requested (the header) and the next `recv` gives `EWOULDBLOCK`, it waits with `poll(POLLIN)` for up to 500 ms for the payload and tries again, instead of returning "0 bytes".
- `get_available_bytes`: if `FIONREAD` fails (-1) or gives 0, it queries `recv(MSG_PEEK)`. A peek of 0 stays 0 (`StreamPeerSocket::poll` uses 0 to detect FIN).
- Logs on stderr (nxlink), prefix `[SWNET #n]`, rate-limited (the first 64, then 1 in every 256): partial read (requested/read), EOF, `recv` error (errno), wait for the payload (ms, errno), `FIONREAD` failure (errno).
- Limit: if the payload takes more than 500 ms after the header, the drop comes back, but now with the log `payload ausente ... poll=... apos ... ms`.

### 9.3 Test on the Mac
- [FACT] `work/debug-conn/readin_harness.cpp` mirrors `_read_in` and the semantics of `StreamPeerSocket::read`/`NetSocketUnix::recv` over a non-blocking socket, using the same `switch_net_policy.h` as the fix. The `readin_test.py` server sends 4 packets of ~8 KiB: whole; header, 300 ms, payload; header, 20 ms, 1000 B, 200 ms, rest; header, 10 ms, payload.
  - `orig`: rebuilds packet 0 and drops on packet 1 ("Connection lost while reading packet payload").
  - `fixed`: rebuilds all 4, checksums equal to those sent, 3 waits for the payload.
- Limit: the harness is a **rewritten copy** of the logic, not the Switch binary; the Mac's local network does not fragment on its own, so the fragmentation was forced by the server.

### 9.4 Build
`dist/debug-nro2/PokemonBattleAdvanced.nro` (`./build.sh godot debug`, same target and flags; release NACP, icon and romfs, compared by sha256 of the three sections). `dist/debug-nro/` was not changed. The first compilation was interrupted by an environment restart; the 8 truncated objects in `scene/` were removed and recompiled (logs `work/build-debug-conn*.log`).

### 9.5 What only the console confirms
1. That the round 2 drop really was this case (look for `[SWNET]` in the nxlink log; with no `payload ausente` line, the cause is something else).
2. Whether `FIONREAD` works in libnx (line `FIONREAD falhou` or `MSG_PEEK achou`).
3. Whether 500 ms is enough on real Wi-Fi and whether the profiler starts producing the `profiler-<hora>` folder.
4. The cost of the logs and the extra peek in the game (the peek only runs when `FIONREAD` gives 0 or -1).
Run: `NRO=<repo>/dist/debug-nro2/PokemonBattleAdvanced.nro <tools-dir>/run-debug.sh debug` (the script was not changed; it writes the `.nro` to the SD through the NetLoader, as before).

## 10. Persistent drop on debug-nro2 (round 3): wrong side, relay and complete send

### 10.1 Why there was no `[SWNET]`
- [FACT] The error is in the editor's log (kept in a scratch folder; header "Metal 4.0 ... Apple M4"; line 78, `remote_debugger_peer.cpp:269`). What failed was the `_read_in` of the **editor on the Mac**, reading what the Switch sent. The game's log (`work/nxlink-debug-172331.log`) has no "Remote debugger" line, only one `profiler_enable` line at boot.
- [FACT] debug-nro2's `NetSocketSwitch::recv` runs on the Switch and only handles what the Switch **receives** (small messages from the editor). In that direction there was no anomaly, and the code only logs anomalies. The direction that dropped (Switch→editor) did not go through it.
- [FACT] The new code is in the binary: `dist/debug-nro2` has the strings `[SWNET #%u] %s` and `payload ausente apos cabecalho de 4 bytes` (`strings`); `debug-nro` (the first) has 0. I reproduced `dist/debug-nro2` byte for byte (sha256 `3b84960d0ecd343bead412f25cb197038c5f568fed303d6c0f46408b335d1f39`) with `elf2nro` over the volume's `build/debug` ELF + `work/nro/{control.nacp,icon.jpg,romfs}`.
- [FACT] It cannot be proven from the log alone which `.nro` nxlink sent: `debug-nro` and `debug-nro2` have the same size (87 702 808 B), the log only states the size, and `run-debug.sh` uses `dist/debug-nro` if `NRO=` is not passed. Check with `shasum -a 256` of the file sent. debug-nro3 prints `[SWNET] NetSocketSwitch instalado ...` at boot, so the next round removes the doubt.
- [FACT] Engine mechanism (4.7.2): `RemoteDebuggerPeerTCP::_read_in` (editor) reads the 4-byte header and asks for the payload in the same iteration; with no payload in the buffer, `StreamPeerSocket::read(p_block=false)` returns `OK` with 0 bytes and line 156 disconnects. Reproduced with the real Godot 4.7.2 as the receiver (section 9.1 and `work/debug-conn2/relay-tests.log`).
- [HYPOTHESIS] What makes the Mac's buffer end exactly after the header: (a) a partial `send` on the Switch cutting the message right after the 4 bytes (`_write_out` uses `put_partial_data`); (b) a TCP segment boundary with Nagle on (`StreamPeerTCP` does not turn on `TCP_NODELAY` by default; `grep set_no_delay` only finds the exposed method). There are tens of thousands of messages: the game's log has 48 667 lines `Tried capturing more timestamps than the configured maximum (256)`, and each one should also become an error message to the editor (I did not verify this in the code). Small chance per message, an almost certain drop at volume. I did not measure the real fragment on the console.

### 10.2 Fix
1. **Relay on the Mac (guaranteed against this drop): `tools/debug_relay.py`.** It reads each whole message from the Switch (4 + payload) and resends it to the editor with a single `sendall` over loopback, `TCP_NODELAY`. The editor never sees a header alone. Test with the real Godot 4.7.2 (`work/debug-conn2/relay_test.py`, `relay-tests.log`): direct, `split` (header, 300 ms, payload) **drops** ("Connection lost while reading packet payload"); through the relay, `split` and `chunks`: connection alive, no drop line.
   - Usage: editor with *Keep Debug Server Open* (6007). `python3 -I <repo>/tools/debug_relay.py` (listens on 6008, talks to 127.0.0.1:6007). Switch: `DEBUG_PORT=6008 <tools-dir>/run-debug.sh debug` (the IP is still the Mac's).
2. **Send from the Switch (reduces the chance, does not guarantee): `NetSocketSwitch::send`.** It turns on `TCP_NODELAY` on the first send and completes a partial `send` (poll `POLLOUT`, up to 500 ms) before returning, so the message is not cut in the middle. Diff: `work/debug-conn2.diff`.
3. **Logs that always appear**: at boot `[SWNET] NetSocketSwitch instalado como NetSocket padrao (build <data hora>)`; on the first `send` and every 2000 sends `[SWNET] primeiro send|send periodico: send_calls= send_bytes= send_parciais= recv_calls=`. Anomalies (partial, failure, EOF) still use `[SWNET #n]`, rate-limited.

### 10.3 Measuring without the network: `--perf-log`
- [FACT] `platform-overlay/perf_log_switch.{h,cpp}`, called in `OS_Switch::run` (one bool test per frame when off). No `if` in the game's code.
- It turns on with `--perf-log` or `--perf-log=N` (N frames per line, default 1). Accepted in the command-line arguments, after `--` (user args) or in the `args.txt` next to the `.nro` (one token per line or separated by spaces). Example through nxlink: `EXTRA_ARGS="--perf-log" ./run-debug.sh debug`. Works without `--remote-debug`.
- It writes `user://perf-NNN.csv`, that is `sdmc:/switch/PokemonBattleAdvanced/data/perf-001.csv` (NNN is the first free one; one round per file). Flush every ~1 s; the write runs on the main thread (one small `write` per second).
- Columns (all per line = a window of N frames): `frame` (engine frame), `t_ms` (since the start of recording), `frames`, `dt_ms` (wall clock since the previous line), `fps_engine`, `iter_avg_ms`/`iter_max_ms` (duration of `Main::iteration()`, includes physics, process, render and swap), `events_max_ms` (`process_events`), `mon_process_max_ms`/`mon_physics_max_ms`/`mon_nav_max_ms`, `rs_setup_cpu_ms`, `draw_calls`, `primitives`, `objects_in_frame`, `objects`, `nodes`, `orphan_nodes`, `resources`, `mem_static_b`, `mem_static_max_b`, `vram_b`, `tex_mem_b`, `buf_mem_b`, `p3d_active`, `p3d_pairs`, `p3d_islands`, `p2d_active`, `p2d_pairs`, `p2d_islands`, `audio_latency_ms`, `scene` (file of the current scene; tells overworld from battle).
- [FACT, reading the engine] The monitors `TIME_PROCESS`, `TIME_PHYSICS_PROCESS` and `TIME_NAVIGATION_PROCESS` only update every ~1 s and hold the **maximum** of the last second (`main.cpp`, block `frame > 1000000`). For per-frame time use `dt_ms` and `iter_*_ms`.
- **Limit:** the servers profiler (`servers:profile_frame`, time per function) only exists with the debugger connected (`ServersDebugger::initialize` requires `EngineDebugger::is_active()`), so it does not go into the CSV. The CSV has per-frame totals (process/physics/iteration), render and physics counters and memory. GPU: NVK returns zero (visual profiler), and `rs_setup_cpu_ms` is only the renderer's frame setup. If time per function is indispensable without the network, the alternative is a debug-template-only autoload in `tools/` calling `Performance.get_monitor` and `Time.get_ticks_usec` per phase; it was not done.
- Copying from the SD: turn off the Switch (or close the game and use the SD mount mode on the Mac) and copy `switch/PokemonBattleAdvanced/data/perf-*.csv`. The game must have closed (the last 1 s window is only written on flush). Open it with `python3 -c "import pandas as pd; d=pd.read_csv('perf-001.csv'); print(d.groupby('scene')[['dt_ms','iter_avg_ms','draw_calls']].describe())"` or in a spreadsheet.

### 10.4 Build and files
- `dist/debug-nro3/PokemonBattleAdvanced.nro`: 87 715 096 B, sha256 `c9bfbea9aee68f9784e72b725c98ec44273ce135654d2ea0168523ab46cde926`. Incremental compilation in the `pba-work` volume (only 3 `.o` changed): 52.8 s of SCons, 61 s end to end (log `work/build-debug-conn2.log`, `work/build-debug-conn2.progress`, script `work/build-debug-conn2.sh`). NACP, icon and romfs: sha256 equal to those of debug-nro2 and release.
- Changed in the clone (`/work/bav/platform-overlay`): `net_socket_switch.{h,cpp}`, `switch_net_policy.h`, `os_switch.cpp`, `SCsub`, new `perf_log_switch.{h,cpp}`. This round's diff: `work/debug-conn2.diff` (adds to `work/debug-conn.diff`).

### 10.5 What only the console confirms
1. Whether the drop disappears with the relay (and whether `NetSocketSwitch::send` alone already reduces it). Without the relay, look for `send_parciais=` in the `[SWNET]` logs: if it is 0, hypothesis (a) falls.
2. That `--perf-log` writes to the SD, the cost of the flush and the real format of the columns (the `snprintf` compiled, but never ran).
3. That the editor withstands 48 thousand error messages from the Visual Profiler (the `RenderingDevice` 256-timestamp limit overflows; it is visual profiler noise on NVK, turn it off if not needed).

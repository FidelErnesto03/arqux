$0
$0:format{cortex:1.0, encoding:UTF-8}
AXM:axm_contract{type:"cuerpo", weight:"M", desc:"AXM entry", open:true}
DESC:desc_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"DESC entry", open:true}
IDN:idn_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|description:text|purpose:text|version:text|license:text|status:text|blp:text", desc:"IDN entry", open:true}
LIM:lim_contract{type:"attrs", weight:"H", focus:"limit", fields:"limit:text|severity:text|scope:text|status:text", desc:"LIM entry", open:true}
WK:wk_contract{type:"cuerpo", weight:"M", desc:"WK entry", open:true}

# Skill: arqux.voice — harness-agnostic voice participation
## §1: IDENTITY
## §2: WHAT IT IS
## §3: MOUNT
## §4: TOOLS
## §4c: INPUT DEVICE SELECTION
## §4b: VOICES, CADENCE & FLUIDITY (as-built)
## §5: OPERATING PROTOCOL
## §5b: VOICE COMMANDS (contract for any harness)
## §6: ECHO & FEEDBACK SAFETY
## §7: TROUBLESHOOTING
## §8: GOVERNANCE

$1: ACTIVATION

IDN:voice{name:"voice", description:"ArqUX Voice extension: local audio pipeline for listening, speaking and governed meeting notes through MCP (experimental). Use only when the Architect asks for voice or meeting participation and arqux[voice] is installed.", purpose:"Give any MCP-capable agent ears, a voice, and governed meeting notes over a fully local audio pipeline (experimental — not a supported capability)", version:"1.3.0", license:"Apache-2.0", status:"experimental", blp:"BLP-015"}

$2: PURPOSE

DESC:prose_1{body:"---\nskill_id: arqux-voice\nname: arqux.voice\nversion: \"1.3.0\"\nstatus: experimental\nkind: extension\nusage: skill\nlayer: 3\nblp_ref: BLP-015\n---"}

DESC:prose_2{body:"`arqux-voice` is an MCP stdio server shipping 10 tools. Any harness that\nspeaks MCP can listen to the room, speak when addressed, and persist a\nper-meeting Markdown transcript — with zero cloud dependencies:\n\ncapture (pw-cat) -> Silero VAD v5 (onnx) -> smart-turn v3 EOT\n-> faster-whisper (CPU int8) -> echo guard / voice commands / gate\n-> [the agent, via MCP] -> Kokoro/Piper TTS -> pw-play\n\nTwo modes: solo (mic only, gate always, speakers) and meet (mic +\nsink monitor, gate mention, VirtualMic injection — no meeting bot).\n\nListening states: `on` · `silent` (passive: notes only, never replies) ·\n`wake` (soft-suspended: nothing stored, wake phrase only) · `off`\n(capture killed; reactivate with meeting_stop + meeting_start)."}

$3: PROCEDURE

WK:one_to_one{
(a) loop voice_listen -> reason -> voice_say; (b) meeting_stop on farewell or inactivity.
}

WK:meet{
(a) meeting_start(mode=meet) — announce defaults ON; (b) loop meeting_listen -> reason -> meeting_say, meeting_note for decisions/actions; (c) meeting_stop when the call ends.
}

WK:transcript{
The .md lives in $ARQUX_VOICE_MEETINGS, else ~/workspace/meetings/ when ~/workspace exists, else ~/.local/share/arqux/voice/meetings/ — YYYY-MM-DD_<slug>.md.
}

DESC:prose_7{body:"Pipeline-level commands run BEFORE the gate and queueing — they work even\nwhile the agent is speaking. Matching is accent-insensitive, lowercase-\nnormalized and stem-tolerant (STT garbles like \"Renuda\" are accepted).\n\n| said (es)                              | action                                        |\n|----------------------------------------|-----------------------------------------------|\n| \"Alfred, para\" / \"silencio\" / \"detente\" | kill TTS playback now (barge-in)             |\n| \"suspende la escucha\" / \"pausa la escucha\" | SOFT suspend: wake-phrase listening only — no transcription, no storage; voice-reactivable |\n| \"reanuda\" / \"continúa\" / \"sigue\" (+\"la escucha\") | voice-reactivate from soft suspension |\n| \"escucha en silencio\" / \"modo silencio\" / \"solo escucha\" | PASSIVE: transcribe + notes, never reply |\n| \"ya puedes responder\" / \"responde otra vez\" / \"sal del silencio\" | leave passive mode |\n| \"apaga el micrófono\"                   | HARD off: capture killed; reactivate via meeting_stop + meeting_start |\n| \"borra lo último\"                      | redact last 2 non-system entries ([redactado])|\n| \"cancela lo pendiente\"                 | drop queued utterances                        |\n| \"Alfred, sube/baja el volumen\"         | wpctl sink volume ±10%                        |\n| \"Alfred, más despacio / más rápido\"    | TTS length_scale ×1.25 / ×0.8 (clamp 0.6-2.0)|\n\nHarness-interpreted: \"repite\", \"estado\", \"resumen\", \"anota/decisión/tarea: X\",\n\"¿me escuchas?\", \"¿sigues ahí?\", \"termina\" / \"cierra la sesión\".\n\nPrivacy: soft suspension processes audio in RAM only for the wake phrase;\nhard off processes nothing; passive mode stores the transcript but never\nspeaks."}

$4: RULES

AXM:silence_default{In meet mode the agent MUST NOT speak unless an utterance was returned by meeting_listen (i.e. explicitly addressed).}

AXM:gate_integrity{Never widen the gate (voice_configure mode=always) inside a live meeting without the Architect's explicit instruction.}

$5: LIMITS

LIM:prototype_limits{limit:"Experimental prototype: not a supported capability; never enable voice or widen the gate without explicit Architect instruction", severity:"blocking", scope:"voice", status:"current"}

$6: VALIDATION

AXM:validation_required{
Verify with `arqux voice-doctor` and the voice tests before declaring voice work done; report mic health honestly.
}

$7: ROUTING

DESC:routing{body:"Load voice only when arqux[voice] is installed and the Architect asks for voice or meeting participation; handler recipes live in guides.cortex via handler.how_to; voice is experimental, not a supported capability."}

$8: REFERENCE

DESC:prose_3{body:"```json\n{\"mcpServers\": {\"arqux-voice\":\n  {\"command\": \"arqux\", \"args\": [\"voice-serve\"]}}}\n```\n\nRequires `pip install \"arqux[voice]\"` on Linux with PipeWire (`pw-cat`/`pw-play` capture and playback) and models under\n`$ARQUX_VOICE_MODELS`, `<repo>/.voice/models`, or\n`~/.local/share/arqux/voice/models`. **Unfinished prototype — not a supported capability.** Verify with `arqux voice-doctor`.\n\nInput device: `$ARQUX_VOICE_MIC` selects the capture device (node.name,\nid, or a substring of its description). Unset → the WirePlumber default\nsource. A machine may expose several mics (internal, DMIC, jack,\nBluetooth) — list them with `voice_devices` or `arqux voice-doctor`."}

DESC:prose_4{body:"| tool               | purpose                                                        |\n|--------------------|----------------------------------------------------------------|\n| voice_listen       | 1:1 long-poll next utterance (auto-starts solo session)         |\n| voice_say          | 1:1 speak text aloud                                           |\n| meeting_start      | begin session {name, mode, agent, lang, announce, patterns, voice, mic} — prewarms models in background; agent selects its identity voice; `mic` overrides `$ARQUX_VOICE_MIC` for the session |\n| meeting_listen     | long-poll next *addressed* utterance {speaker,text,ts,match}   |\n| meeting_say        | speak into the call (VirtualMic) or speakers (solo); interrupt=true cuts current playback |\n| meeting_transcript | incremental transcript read {tail_n, since_ts}                 |\n| meeting_note       | append structured note [decision\\|action\\|note]                  |\n| meeting_status     | uptime, entries, pending queue, listening state, virtual-mic state, prewarm |\n| meeting_stop       | finalize transcript, release devices, destroy VirtualMic       |\n| voice_devices      | list input devices {id,name,description,default,level} + live probe |\n| voice_configure    | retune gate patterns / mode at runtime                          |\n\n`*_listen` long-polls up to `timeout_s` (default 20, cap 120).\nNon-addressed speech is still transcribed — it is simply never queued."}

DESC:prose_5{body:"Three levels, all simple to change (no code edits):\n\n1. Persistent — `$ARQUX_VOICE_MIC` (e.g. in the harness MCP config\n   `environment`). Accepts node.name, id, or description substring.\n2. Per session — `meeting_start(mic=\"<name|id|substring>\")` overrides 1.\n3. Discovery — `voice_devices` (or `arqux voice-doctor`) lists every\n   `Audio/Source` with a live level, so the choice is data-driven.\n\nResolution order: exact id → exact node.name → case-insensitive\nsubstring of name/description → pass-through as a raw pw-cat target.\nUnknown selectors pass through unchanged.\n\nDC-block: `PcmSource.read` removes the per-chunk mean, neutralising the\nconstant DC bias some DMIC/ALSA paths emit (e.g. ASUS ACP6x, +0.136).\nWithout it the DC suppresses Silero VAD (0 segments); with it, VAD+STT\nwork on any device. The fix is device-agnostic — switching mics keeps it.\n\nRuntime switch & health: `voice_configure(mic=...)` reopens the capture on\na new device mid-session (no restart). `meeting_status` and any `*_listen`\ntimeout report `mic_health` {device, alive, state(ok|recovering|dead),\nac_rms, dc, vad_fires, last_voice_ago_s, recoveries}. A watchdog reopens the\ncapture — advancing a device fallback chain — when the process dies or AC\nstays at digital silence. It NEVER restarts system services; it surfaces a\nhint instead (e.g. restart WirePlumber with authorization).\n\nEscalation ladder (no voice detected): (1) preventive reopen after 90 s;\n(2) opt-in system recovery — `$ARQUX_VOICE_AUTO_RECOVER=wireplumber`\nauthorizes the watchdog to restart the user WirePlumber service (the only\nknown cure for the intermittently stuck DMIC ACP6x) after 180 s, with a\n300 s cooldown. Default OFF: unset means the system only advises."}

DESC:prose_6{body:"- Identity voices (neutral latino, Kokoro-82M ONNX): alfred=em_blend_alfred\n  (72/28 alex+santa, length_scale 1.10), heimdall=em_santa@1.05,\n  jarvis=em_blend_jarvis (55/45, @0.92), seshat=ef_dora. `meeting_start(voice=...)`\n  overrides: \"kokoro:em_alex\" or a bare Piper voice name.\n- `meeting_start` prewarms STT+TTS in background — no cold start.\n- EOT is two-stage: VAD closes at 650 ms silence, smart-turn v3 decides\n  complete vs incomplete; incomplete segments merge (cap 30 s).\n- TTS cadence: replies <=150 chars are fully pre-synthesized before any\n  sound (ARMED mode — zero internal gaps/cuts); longer replies stream with\n  a 110-char armed lead + deep look-ahead. Sentences merge up to 110 chars\n  because Kokoro per-call overhead punishes short chunks (RTF 1.65 @18ch\n  vs 1.12 @69ch). Kokoro RTF on CPU ~1.02-1.5 (slower than real-time):\n  prefer SHORT voice replies for gap-free speech.\n- Echo guard: the mic hears the agent's own TTS tail; utterances\n  containing or >0.72-similar to the last 6 agent texts are dropped\n  before the command router (prevents self-interruption).\n- Barge-in requires the name (\"Alfred, para\") — prevents false cuts.\n- `meeting_say(interrupt=true)` kills active playback immediately."}

DESC:prose_8{body:"- Monitor channel is muted while TTS plays (tts_active guard).\n- The mic channel CAN capture the agent's own TTS tail — `_is_echo()`\ndrops it (containment or >0.72 similarity vs recent agent texts).\n- Barge-in requires the name to avoid false cuts.\n- The real mic is mixed into VirtualSpeaker so remote participants hear\n  BOTH the human and the agent over VirtualMic."}

DESC:prose_9{body:"| symptom                        | action                                        |\n|--------------------------------|-----------------------------------------------|\n| no utterances returned         | check mic_health in meeting_status: state/alive/ac_rms; if ac_rms≈0 or state=dead, switch device `voice_configure(mic=...)`; if the DMIC is DC-stuck, restart WirePlumber (with authorization) |\n| capture dead / silent           | watchdog auto-reopens & falls back; read recoveries|\n| remote can't hear the agent    | confirm \"VirtualMic\" selected in the call app |\n| agent hears itself / echo      | echo guard drops similar text; check §6       |\n| transcript missing             | check $ARQUX_VOICE_MEETINGS writability       |\n| duplicate VirtualMic nodes     | provision() self-cleans stale nodes           |\n| choppy STT / missing words     | capture must stream real-time (bufsize=0)     |\n| long pauses / cut audio        | keep replies <=150 chars (ARMED mode); check  |\n|                                | echo guard and barge-in name requirement      |\n| command not obeyed             | check listening state (silent/wake/off) and   |\n|                                | STT wording; stems are tolerated              |"}

DESC:prose_10{body:"Built under BLP-015 (CYCLE-12). Transcripts are evidence artifacts;\ndecisions/action items SHOULD be mirrored into governance via\n`meeting_note` + the host harness's own evidence handlers."}

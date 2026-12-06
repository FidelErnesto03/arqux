$0
$0:format{cortex:1.0, encoding:UTF-8}
AXM:axm_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"AXM entry", open:true}
DESC:desc_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"DESC entry", open:true}
HDL:hdl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"HDL entry", open:true}
IDN:idn_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"IDN entry", open:true}
LIM:lim_contract{type:"attrs", weight:"M", focus:"limit", fields:"limit:text|scope:text|status:text", desc:"Hard limit", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"body", fields:"body:text", desc:"SKL entry", open:true}
# -- IDN   | identity   | attrs      | B | Semantic       | Feature definition --

$1: IDN   | identity   | attrs      | B | Semantic       | Feature definition

DESC:section_1_body{body:"$0\n\n# AXM   | axiom      | cuerpo     | H | Prefrontal     | Non-negotiable rule\n# STP   | step       | attrs      | M | Working        | Procedure step\n# HDL   | handler    | attrs-pos  | M | Semantic       | Handler reference\n# LIM   | limit      | attrs      | M | Prefrontal     | Hard limit\n# LOOP  | loop       | attrs      | M | Working        | Autonomous work-cycle entry\n# WAKE  | wake       | attrs      | B | Semantic       | Resurrection signal file"}

$2: PURPOSE

IDN:autonomia{body:"name:\"AUTONOMOUS LOOPS\", scope:\"Declare, select and guarantee recurrent work cycles that survive interruption (BLP-023). An autonomous loop is a named cycle of phases registered in the project brain; a dispatcher surfaces it at every governed entry point; a watch daemon detects stalls and queues resurrection signals; commands let the Architect and the agents drive the cycle explicitly.\""}

$3: MODEL — THREE DOMAINS

AXM:three_domains{body:"The capability lives in three separate places, never mixed:\n1. REGISTRY — brain.cortex §18 (LOOPS): LOOP:<name>{phases[], index, state, recurrence, max_stall, expected_duration, next, checkpoint, owner, session, claimed_by, claim_ts, retries, last_run, last_activity}. Declarative state only.\n2. TRAIL — the session timelog (.arqux/timelog/SES*.cortex): every transition appends a LOOP event (activate, advance, stall, wake, deactivate, complete, remove). The timelog is the authoritative record of work.\n3. TRANSPORT — .arqux/loops/*.wake: client-agnostic resurrection signal. Any governed call by any agent drains it."}
SKL:states{body:"armed:\"registered, not signalling\", active:\"dispatchable — surfaced as pending_loop\", paused:\"silenced by deactivate\", stalled:\"retries exhausted — manual review\", done:\"completed\", removed:\"tombstone (never physically deleted)\""}
SKL:recurrence{body:"on_bootstrap:\"due whenever a governed entry runs\", every_bootstrap:\"re-fire every dispatch\", \"cooldown:<n>h\":\"re-fire only after n hours since last_run\", on_heartbeat:\"only watch ticks may fire it\""}

$4: COMMANDS (loop.*)

SKL:lifecycle{body:"Typical flow: register → activate → (dispatch surfaces pending_loop; agent advances per phase) → complete. Side paths: deactivate/pause, wake/manual push, suggest/recurrence hint, remove/tombstone."}
HDL:loop.register{body:"signature:\"loop.register(name, phases[], recurrence?, max_stall?, expected_duration?, next_?, checkpoint?, owner?, session?, path?)\", purpose:\"Declare the cycle (state=armed). Mutating.\", mutating:true"}
HDL:loop.list{body:"signature:\"loop.list(path?)\", purpose:\"List registry entries (tombstones excluded). Read-only.\", readonly:true"}
HDL:loop.activate{body:"signature:\"loop.activate(name, path?)\", purpose:\"armed|paused|stalled → active; resets retries, seals last_activity.\", mutating:true"}
HDL:loop.deactivate{body:"signature:\"loop.deactivate(name, path?)\", purpose:\"active → paused.\", mutating:true"}
HDL:loop.advance{body:"signature:\"loop.advance(name, checkpoint?, next_?, path?)\", purpose:\"index+1; checkpoint persisted in §18, progress event appended to timelog. Phases are never skipped.\", mutating:true"}
HDL:loop.complete{body:"signature:\"loop.complete(name, summary?, path?)\", purpose:\"active → done.\", mutating:true"}
HDL:loop.remove{body:"signature:\"loop.remove(name, path?)\", purpose:\"Tombstone the entry (requires deactivate first if active). Single-writer: an in-flight advance cannot resurrect it.\", mutating:true"}
HDL:loop.suggest{body:"signature:\"loop.suggest(name?, path?)\", purpose:\"Recurrence suggestion from the observed pattern. Read-only.\", readonly:true"}
HDL:loop.wake{body:"signature:\"loop.wake(name, checkpoint?, path?)\", purpose:\"Queue a WAKE manually — next governed call surfaces the loop.\", mutating:true"}
HDL:cli.loop_watch{body:"signature:\"arqux loop-watch --path <root> [--interval s] [--once]\", purpose:\"The watch daemon: own heartbeat (.arqux/loops/.watch), stall detection, atomic WAKE queueing, retries→stalled. Started by `arqux serve` or standalone; optional but recommended while autonomous loops run.\""}

$5: RESURRECTION CONTRACT

SKL:stall_cycle{body:"1_loop_dies:\"Loop stops mid-execution (compression, LLM error, dropped turn). last_activity ages.\",\n  2_watch_detects:\"tick computes budget = expected_duration(phase) else max_stall — elapsed beyond budget → stall.\",\n  3_wake_queued:\"Watch writes .arqux/loops/<name>.wake atomically (tmp+rename), retries+1, timelog event.\",\n  4_drain:\"Next governed call — any agent, any client, any session — drains the mailbox and returns pending_loop{loop,phase,next,reason:'stall',checkpoint}.\",\n  5_resume:\"The receiving agent resumes from checkpoint; it does not need the Architect's word.\",\n  6_exhausted:\"retries > max_retries (default 3, backoff retries*120s) → state=stalled + report. No infinite resurrection.\""}
AXM:client_agnostic{body:"The signal never targets a specific client: the mailbox is a governed file and the dispatcher is the delivery. Whoever shows up continues the loop. If no one ever calls, the WAKE waits — but any governed stimulus resurrects it."}

$6: HARD LIMITS

LIM:fail_silent{severity:"blocking", limit:"The dispatcher NEVER breaks the host handler: all internal errors return None and the main response is delivered intact (V-01).", scope:"workspace", status:"current"}
LIM:atomic_wake{severity:"blocking", limit:"WAKE writes are tmp+rename atomic. Corrupt entries are quarantined, reported, and draining continues (V-03).", scope:"workspace", status:"current"}
LIM:text_validation{severity:"blocking", limit:"checkpoint/next_ are instructions aimed at a future agent: schema-validated, ≤500 chars, control chars stripped (V-04).", scope:"workspace", status:"current"}
LIM:stall_budget{severity:"blocking", limit:"Stall detection respects phase budget (expected_duration wins); max_stall is the absolute ceiling — never flag a legitimately long phase (V-05).", scope:"workspace", status:"current"}
LIM:single_writer{severity:"blocking", limit:"Loop entries mutate only via loop.* commands (crud_update force); remove is a tombstone, not a delete (V-06).", scope:"workspace", status:"current"}
LIM:no_progress_in_brain{severity:"blocking", limit:"Progress events go to the session timelog, never into brain.cortex — §18 holds the registry only.", scope:"workspace", status:"current"}
LIM:exclusive_delivery{severity:"blocking", limit:"Same-project multi-execution: delivery is exclusive via lease — claimed_by/claim_ts stamped on dispatch (TTL 600s); a fresh claim by another execution defers the candidate and mutating commands return CLAIMED_BY_OTHER. A dead claimant never blocks: the lease expires and the next caller takes over. Wake drains are claimed atomically (O_EXCL marker, 120s stale self-heal). Outside the project, loops are fully isolated — separate brains, mailboxes, timelogs, watches.", scope:"workspace", status:"current"}

$7: LEGACY COMPATIBILITY

AXM:wrk_fallback{body:"When §LOOPS is empty, the dispatcher falls back to the legacy WRK:current{loop,phase,next} marker so existing recovery flows keep working. The compat helper _pending_autonomous_loop preserves its original {loop,phase,next} return shape."}

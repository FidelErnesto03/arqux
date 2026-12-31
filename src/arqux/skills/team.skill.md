$0
$0:format{cortex:1.0, encoding:UTF-8}
IDN:idn_contract{type:"attrs", weight:"B", focus:"name", fields:"name:text|description:text|version:text|license:text", desc:"Skill activation identity", open:true}
AXM:axm_contract{type:"attrs", weight:"H", focus:"rule", fields:"rule:text", desc:"Non-negotiable rule", open:true}
LIM:lim_contract{type:"attrs", weight:"H", focus:"limit", fields:"limit:text|severity:text|scope:text|status:text", desc:"Hard limit", open:true}
SKL:skl_contract{type:"attrs", weight:"M", focus:"action", fields:"action:text", desc:"Procedure step", open:true}

$1: ACTIVATION

IDN:team{name:"team", description:"Concurrent work policy and protocol between identities: assignments, RUN leases, ROOMs, shared sessions, multi-project session scope and timelog binding for governed ArqUX work.", version:"1.0.0", license:"Apache-2.0"}

$2: PURPOSE

AXM:purpose{rule:"Load this specialized SKILL when coordinating concurrent work between identities: assignment handoff, RUN lease lifecycle, ROOM collaboration, shared-session membership, multi-project session scope or timelog binding. Canon documents remain normative; this SKILL is the operational entry point."}

$3: PROCEDURE

SKL:when_to_load{action:"Load via skill.get('team') before assignment.create, assignment.accept, run.create, run.activate, run.heartbeat, room.message_send, session.participant or session.context_set operations, and before returning to a previously visited project."}

SKL:assignment_sequence{action:"assignment.create creates requested for an active participant owner; assignment.accept by the proposed owner moves requested to open; assignment.reject returns to rejected; assignment.transfer proposes a new active owner and returns to requested; assignment.complete requires evidence and moves to done; assignment.cancel closes requested or open. work_kind=mutate is denied to auditor."}

SKL:run_lease_sequence{action:"assignment.create then assignment.accept must be open before run.create references assignment_id; run.create creates requested for an active participant identity and requires an open assignment without owner_run, otherwise ASN_NOT_OPEN with missing_step=assignment.accept and next_command. run.activate moves requested to active, assigns lease and heartbeat and binds the owner open assignment; run.heartbeat renews an active lease; expired leases return RUN_LEASE_EXPIRED and mark stale; run.pause releases lease and returns active assignment to open; run.resume rebinds with a new lease; run.close does not mark participant left; run.release closes after checking RUN_HAS_ACTIVE_ASSIGNMENT and RUN_IDENTITY_BUSY and marks participant left; run.recover requires outcome active or lost and reason."}

SKL:room_sequence{action:"ROOMs coordinate shared sessions: room.create opens a room linked to a session, room.read and room.list inspect it, room.message_send appends transcript messages with client_msg_id idempotency, room.set_mode changes collaborative or mediated mode with reason, room.close preserves transcript and metadata. Participants derive from shared-session membership and RUN leases."}

SKL:shared_session{action:"A shared session uses session.participant.add and session.participant.remove for active membership (governor or Architect only) and session.participant.list to inspect participants and roles; assignment owners must be active participants; mutating work_kind denied to auditor remains read-only."}

SKL:multi_project_session{action:"For each project and execution keep one own SES via session.context_set(project, scope, intent='new'). Returning to project P1 in the same execution uses session.context_set(project=P1, scope=..., intent='resumed', session_ref='SESxxx') with no SESSION_EXECUTION_REBOUND; resumed across executions keeps the warning; opening another identity's session requires governor takeover; never bypass TIMELOG_UNBOUND."}

SKL:blueprint_order{action:"Blueprints follow blueprint.ready then blueprint.claim moves ready to in_progress (no claimed state exists) then blueprint.task. blueprint.task requires in_progress; otherwise it returns INVALID_STATE with missing_step=blueprint.claim and next_command. Claim one task at a time, complete it with evidence before the next task."}

SKL:session_handoff{action:"Use session.handoff to hand off work to another identity and session.close to finalize the session with summary, BLP and task evidence; do not mutate external systems or timelog bindings outside governed handlers."}

$4: RULES

AXM:role_boundaries{rule:"Governor coordinates, proposes and governs; executor claims and executes one task at a time inside scope; auditor is read-only and reports findings; Architect decides approvals. Never self-assign governance decisions across identities."}

AXM:auditor_read_only{rule:"Auditor never calls mutating assignments, RUN, ROOM, session or timelog handlers; work_kind=mutate is denied and dry-run previews remain read-only."}

AXM:explicit_preconditions{rule:"Honor handler preconditions and remediation hints: ASN_NOT_OPEN requires assignment.accept; INVALID_STATE requires blueprint.claim; lease errors require heartbeat, resume or governor recover; never skip a missing step."}

AXM:session_identity{rule:"Session ownership follows project and execution; never reuse another identity's session without governor takeover and never weaken TIMELOG_UNBOUND."}

AXM:canon_pointer{rule:"This SKILL is the operational entry point; docs/es and docs/en coordinacion-canon.md and sesion-canon.md remain normative; handler.how_to provides compact discovery for the three coordination GDE topics."}

$5: LIMITS

LIM:no_timelog_bypass{limit:"Never bypass TIMELOG_UNBOUND or mutate timelog records directly; use governed session and timelog handlers only.", severity:"blocking", scope:"team", status:"current"}

LIM:takeover_governor{limit:"Taking over another identity session requires governor or Architect authorization; executor and auditor cannot takeover.", severity:"blocking", scope:"team", status:"current"}

LIM:auditor_no_mutation{limit:"Auditor mutations are denied; only read handlers and dry-run previews are allowed.", severity:"blocking", scope:"team", status:"current"}

LIM:no_auto_commit{limit:"Never commit repository changes without explicit Architect approval; governed work remains in the working tree.", severity:"blocking", scope:"team", status:"current"}

LIM:single_task{limit:"Executor claims only one task at a time and never marks work complete without evidence.", severity:"blocking", scope:"team", status:"current"}

$6: VALIDATION

AXM:validation_gate{rule:"Run cortex.verify and SKILL-CORTEX conformance before claiming this SKILL is valid; verify skill.get('team'), skill.list discovery and canonical references before use."}

SKL:contract_check{action:"Confirm the loaded SKILL declares all used sigils, keeps all eight sections, stays within the SKILL-CORTEX budget and English language rules, and points to current canon documents."}

$7: ROUTING

AXM:routing{rule:"Load this SKILL on demand through skill.get('team'); use skill.list to discover installed skills; follow handler.how_to topics sesion_compartida, run_lease and ciclo_blueprint; consult coordinacion-canon.md and sesion-canon.md for normative rules."}

SKL:escalation{action:"When a coordination precondition is ambiguous or denied, halt and report to governor or Architect with the error code, missing_step and next_command."}

$8: REFERENCE

SKL:error_remediation{action:"ASN_NOT_OPEN -> accept the assignment (missing_step=assignment.accept, next_command). INVALID_STATE -> blueprint.claim first (missing_step=blueprint.claim, next_command). RUN_LEASE_EXPIRED -> run.heartbeat or run.resume; RUN_HAS_ACTIVE_ASSIGNMENT or RUN_IDENTITY_BUSY -> resolve assignment or wait; SESSION_EXECUTION_REBOUND -> use intent='resumed' with session_ref in the same execution."}

SKL:canon_refs{action:"Normative canons: docs/es|en/especificacion/coordinacion-canon.md section 6.1 and docs/es|en/especificacion/sesion-canon.md section 3.1; handler.how_to coordination topics; audit_ref SES048-E0160."}

SKL:terminology{action:"Use English technical terms for artifacts: SKILL, pointer, guide, canon, doctrine, packaged copy, deployed copy, quality gate, task and identity."}

---
doc_type: reference
status: normative
version: 1.4.0
verified: 2026-11-23
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Referencia · Normativo · ArqUX 1.4.0</sub></p>
<!-- /DOC-BRAND -->

# Matriz tier × rol de handlers

Generada de `handlers/handler.py` + `permissions.py`. Verificada por `tests/test_tier_matrix.py` — añadir un handler sin actualizar esta página rompe el test.

| Handler | Módulo | Tier mínimo | Acceso por rol |
|---|---|---|---|
| `assignment.accept` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall, hypatia, seshat) |
| `assignment.cancel` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `assignment.complete` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall, hypatia, seshat) |
| `assignment.create` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `assignment.list` | assignment | FULL | todos (lectura) |
| `assignment.read` | assignment | FULL | todos (lectura) |
| `assignment.reject` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall, hypatia, seshat) |
| `assignment.transfer` | assignment | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.activate` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.close` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.create` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.heartbeat` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.list` | run | FULL | todos (lectura) |
| `run.pause` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.read` | run | FULL | todos (lectura) |
| `run.recover` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.release` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `run.resume` | run | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `adapter.list` | adapter | FULL | todos (lectura) |
| `room.close` | room | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `room.create` | room | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `room.list` | room | FULL | todos (lectura) |
| `room.message_list` | room | FULL | todos (lectura) |
| `room.message_send` | room | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `room.read` | room | FULL | todos (lectura) |
| `room.set_mode` | room | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `indicators.coordination` | indicators | FULL | todos (lectura) |
| `session.retention` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `server.info` | server | NANO | todos (lectura) |
| `server.reload` | server | LITE | governor |
| `blueprint.ac` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.block_for_architect` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.cancel` | blueprint | FULL | governor |
| `blueprint.claim` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.complete` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.create` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.execute` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.fail` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.frontmatter.update` | blueprint | FULL | governor+executor (muta; auditor denegado) |
| `blueprint.list` | blueprint | NANO | todos (lectura) |
| `blueprint.re_delegate` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.read` | blueprint | NANO | todos (lectura) |
| `blueprint.ready` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.synthesize` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.task` | blueprint | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `blueprint.update` | blueprint | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `config.get` | config | FULL | todos (lectura) |
| `config.list` | config | FULL | todos (lectura) |
| `config.set` | config | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `config.validate` | config | FULL | todos (lectura) |
| `context.detect` | context | FULL | todos (lectura) |
| `context.full` | context | FULL | todos (lectura) |
| `cortex.archive` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.brain.stats` | cortex | FULL | todos (lectura) |
| `cortex.checkpoint` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cortex.corpus.list` | cortex | FULL | todos (lectura) |
| `cortex.corpus.query` | cortex | FULL | todos (lectura) |
| `cortex.entry.add` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: hypatia, seshat) |
| `cortex.entry.delete` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cortex.entry.get` | cortex | LITE | todos (lectura) |
| `cortex.entry.list` | cortex | FULL | todos (lectura) |
| `cortex.entry.move` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cortex.entry.update` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cortex.file.validate` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.format` | cortex | FULL | todos (lectura) |
| `cortex.gc` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.learn` | cortex | FULL | todos (lectura) |
| `cortex.learn.consolidate` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.learn.coverage` | cortex | FULL | todos (lectura) |
| `cortex.learn.elevate` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.learn.inventory` | cortex | FULL | todos (lectura) |
| `cortex.migrate` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.patch` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.read` | cortex | NANO | todos (lectura) |
| `cortex.ref` | cortex | FULL | todos (lectura) |
| `cortex.render` | cortex | FULL | todos (lectura) |
| `cortex.render.diagram` | cortex | FULL | todos (lectura) |
| `cortex.render.validate_file` | cortex | FULL | todos (lectura) |
| `cortex.restore_backup` | cortex | FULL | todos (mutación condicional por flag) |
| `cortex.verify` | cortex | FULL | todos (lectura) |
| `cortex.write` | cortex | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cycle.close` | cycle | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cycle.create` | cycle | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cycle.current` | cycle | NANO | todos (lectura) |
| `cycle.list` | cycle | LITE | todos (lectura) |
| `cycle.reopen` | cycle | FULL | governor+executor (muta; auditor denegado) |
| `cycle.synthesize` | cycle | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cycle.update` | cycle | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `cycle.read` | cycle | FULL | governor+executor (auditor: solo lectura) |
| `evidence.list` | evidence | LITE | todos (lectura) |
| `evidence.read` | evidence | FULL | todos (lectura) |
| `evidence.record` | evidence | LITE | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall, hypatia, seshat) |
| `governance.integrity.check` | governance | FULL | todos (mutación condicional por flag) |
| `governance.protocol` | governance | FULL | todos (mutación condicional por review) |
| `governance.preflight` | governance | FULL | todos (lectura) |
| `handler.how_to` | handler | NANO | todos (lectura) |
| `handler.list` | handler | NANO | todos (lectura) |
| `identity.elevate` | identity | FULL | todos (mutación condicional por flag) |
| `identity.edit` | identity | FULL | governor+executor (auditor: solo lectura vía identity.get) |
| `identity.get` | identity | FULL | todos (lectura) |
| `identity.record` | identity | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `identity.switch` | identity | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `indicators.workspace` | indicators | NANO | todos (lectura) |
| `indicators.project` | indicators | NANO | todos (lectura) |
| `indicators.cycle` | indicators | NANO | todos (lectura) |
| `indicators.blueprint` | indicators | NANO | todos (lectura) |
| `indicators.task` | indicators | NANO | todos (lectura) |
| `issue.create` | issue | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall) |
| `issue.list` | issue | FULL | todos (lectura) |
| `issue.read` | issue | FULL | todos (lectura) |
| `issue.update` | issue | FULL | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall) |
| `loop.activate` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.advance` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.complete` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.deactivate` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.list` | loop | NANO | todos (lectura) |
| `loop.register` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.remove` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `loop.suggest` | loop | LITE | todos (lectura) |
| `loop.wake` | loop | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `project.bind` | project | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `project.hygiene` | project | FULL | todos (mutación condicional por flag) |
| `project.init` | project | FULL | governor |
| `project.lessons` | project | FULL | todos (lectura) |
| `project.status` | project | NANO | todos (lectura) |
| `project.unbind` | project | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `protocol.adopt` | protocol | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `protocol.onboard` | protocol | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `protocol.pause` | protocol | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `protocol.release` | protocol | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `protocol.resume` | protocol | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `secret.exec_env` | secret | FULL | todos (lectura) |
| `secret.grant.list` | secret | FULL | todos (lectura) |
| `secret.kinds` | secret | FULL | todos (lectura) |
| `secret.list` | secret | FULL | todos (lectura) |
| `secret.policy` | secret | FULL | todos (lectura) |
| `secret.policy.get` | secret | FULL | todos (lectura) |
| `secret.policy.list` | secret | FULL | todos (lectura) |
| `secret.use_plan` | secret | FULL | todos (lectura) |
| `secret.verify` | secret | FULL | todos (lectura) |
| `session.bootstrap` | session | NANO | governor+executor (auditor: solo lectura/dry-run) |
| `session.close` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `session.compact` | session | FULL | todos (mutación condicional por flag) |
| `session.context.get` | session | FULL | todos (lectura) |
| `session.context.set` | session | LITE | governor+executor (auditor: solo lectura/dry-run; allowlist por canon: heimdall, hypatia, seshat) |
| `session.handoff` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `session.participant.add` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `session.participant.list` | session | FULL | todos (lectura) |
| `session.participant.remove` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `session.pulse.compact` | session | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `session.pulse.gc` | session | FULL | todos (mutación condicional por flag) |
| `session.resume` | session | LITE | todos (lectura) |
| `session.status` | session | LITE | todos (lectura) |
| `setup.plantuml` | setup | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `skill.convert` | skill | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `skill.edit` | skill | FULL | todos (mutación condicional por flag) |
| `skill.evolve` | skill | FULL | todos (mutación condicional por flag) |
| `skill.get` | skill | FULL | todos (lectura) |
| `skill.import` | skill | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `skill.install` | skill | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `skill.list` | skill | FULL | todos (lectura) |
| `skill.record` | skill | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `sync.reconcile` | sync | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `sync.run` | sync | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `task.claim` | task | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `task.complete` | task | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `task.create` | task | LITE | governor+executor (auditor: solo lectura/dry-run) |
| `task.fail` | task | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `task.list` | task | FULL | todos (lectura) |
| `task.read` | task | FULL | todos (lectura) |
| `task.reopen` | task | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `task.run` | task | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `task.update` | task | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `template.get` | template | NANO | todos (lectura) |
| `template.list` | template | NANO | todos (lectura) |
| `template.refresh` | template | NANO | todos (mutación condicional por flag) |
| `timelog.project` | timelog | FULL | todos (mutación condicional por flag) |
| `timelog.purge` | timelog | FULL | todos (mutación condicional por flag) |
| `timelog.query` | timelog | LITE | todos (lectura) |
| `timelog.review` | timelog | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `timelog.summary` | timelog | FULL | todos (lectura) |
| `user.get` | user | FULL | todos (lectura) |
| `user.record` | user | FULL | governor+executor (auditor: solo lectura/dry-run) |
| `workspace.hygiene` | workspace | FULL | todos (mutación condicional por flag) |
| `workspace.init` | workspace | FULL | governor |
| `workspace.lessons` | workspace | FULL | todos (lectura) |
| `workspace.status` | workspace | NANO | todos (lectura) |

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2026-11-23 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->

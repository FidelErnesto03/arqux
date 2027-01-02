---
doc_type: reference
status: normative
version: 1.4.0
verified: 2027-01-01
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

# Mapa handler → guía GDE

Generado de `guides.cortex` (campo `handlers` de cada GDE). Verificado por `tests/test_guide_coverage.py`.

| Handler | Tier | Guías (topics) |
|---|---|---|
| `assignment.accept` | FULL | sesion_compartida |
| `assignment.cancel` | FULL | sesion_compartida |
| `assignment.complete` | FULL | sesion_compartida |
| `assignment.create` | FULL | sesion_compartida |
| `assignment.list` | FULL | sesion_compartida |
| `assignment.read` | FULL | sesion_compartida |
| `assignment.reject` | FULL | sesion_compartida |
| `assignment.transfer` | FULL | sesion_compartida |
| `run.activate` | FULL | run_lease |
| `run.close` | FULL | run_lease |
| `run.create` | FULL | run_lease |
| `run.heartbeat` | FULL | run_lease |
| `run.list` | FULL | run_lease |
| `run.pause` | FULL | run_lease |
| `run.read` | FULL | run_lease |
| `run.recover` | FULL | run_lease |
| `run.release` | FULL | run_lease |
| `run.resume` | FULL | run_lease |
| `adapter.list` | FULL | room_canal |
| `room.close` | FULL | room_canal |
| `room.create` | FULL | room_canal |
| `room.list` | FULL | room_canal |
| `room.message_list` | FULL | room_canal |
| `room.message_send` | FULL | room_canal |
| `room.read` | FULL | room_canal |
| `room.set_mode` | FULL | room_canal |
| `indicators.coordination` | FULL | coordinacion_ui |
| `session.retention` | FULL | coordinacion_ui |
| `blueprint.ac` | LITE | ciclo_blueprint, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.block_for_architect` | FULL | reanudar_blueprint, recuperar_blueprint, blueprint_lifecycle |
| `blueprint.cancel` | FULL | reanudar_blueprint, recuperar_blueprint, blueprint_lifecycle |
| `blueprint.claim` | LITE | ciclo_blueprint, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.complete` | LITE | ciclo_blueprint, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.create` | LITE | pares_handlers, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.execute` | FULL | ciclo_blueprint, pares_handlers, reanudar_blueprint, recuperar_blueprint, tarea_blueprint_checkbox, blueprint_lifecycle |
| `blueprint.fail` | FULL | reanudar_blueprint, recuperar_blueprint, blueprint_lifecycle |
| `blueprint.frontmatter.update` | FULL | ciclo_blueprint, pares_handlers, reanudar_blueprint, recuperar_blueprint, tarea_blueprint_checkbox, blueprint_lifecycle |
| `blueprint.list` | NANO | pares_handlers, reanudar_blueprint, recuperar_blueprint, blueprint_lifecycle |
| `blueprint.re_delegate` | FULL | reanudar_blueprint, recuperar_blueprint, blueprint_lifecycle |
| `blueprint.read` | NANO | pares_handlers, reanudar_blueprint, recuperar_blueprint, blueprint, blueprint_lifecycle |
| `blueprint.ready` | LITE | ciclo_blueprint, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.synthesize` | FULL | ciclo_blueprint, pares_handlers, reanudar_blueprint, blueprint_lifecycle |
| `blueprint.task` | LITE | ciclo_blueprint, reanudar_blueprint, tarea_blueprint_checkbox, blueprint_lifecycle |
| `blueprint.update` | FULL | ciclo_blueprint, reanudar_blueprint, blueprint_lifecycle |
| `config.get` | FULL | configuracion |
| `config.list` | FULL | configuracion |
| `config.set` | FULL | configuracion |
| `config.validate` | FULL | configuracion |
| `context.detect` | FULL | sesion_boot |
| `context.full` | FULL | sesion_boot |
| `cortex.archive` | FULL | respaldos |
| `cortex.brain.stats` | FULL | respaldos |
| `cortex.checkpoint` | FULL | checkpoint_wrk |
| `cortex.corpus.list` | FULL | buscar_corpus |
| `cortex.corpus.query` | FULL | buscar_corpus |
| `cortex.entry.add` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.entry.delete` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.entry.get` | LITE | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.entry.list` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.entry.move` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.entry.update` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.file.validate` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.format` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.gc` | FULL | respaldos |
| `cortex.learn` | FULL | lecciones |
| `cortex.learn.consolidate` | FULL | lecciones |
| `cortex.learn.coverage` | FULL | lecciones |
| `cortex.learn.elevate` | FULL | lecciones |
| `cortex.learn.inventory` | FULL | lecciones |
| `cortex.migrate` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.patch` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.read` | NANO | buscar_corpus, checkpoint_wrk, lecciones, respaldos, cortex |
| `cortex.ref` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.render` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cortex.render.diagram` | FULL | buscar_corpus |
| `cortex.render.validate_file` | FULL | buscar_corpus |
| `cortex.restore_backup` | FULL | respaldos |
| `cortex.verify` | FULL | respaldos |
| `cortex.write` | FULL | buscar_corpus, checkpoint_wrk, lecciones, respaldos |
| `cycle.close` | FULL | ciclo_blueprint |
| `cycle.create` | FULL | ciclo_blueprint |
| `cycle.current` | NANO | ciclo_blueprint |
| `cycle.list` | LITE | ciclo_blueprint |
| `cycle.reopen` | FULL | ciclo_blueprint |
| `cycle.synthesize` | FULL | ciclo_blueprint |
| `cycle.update` | FULL | ciclo_blueprint |
| `cycle.read` | FULL | ciclo_blueprint, ciclo |
| `evidence.list` | LITE | evidencia_pulse, leer_evidencia, pares_handlers, evidencia |
| `evidence.read` | FULL | leer_evidencia, pares_handlers |
| `evidence.record` | LITE | evidencia_pulse |
| `governance.integrity.check` | FULL | leer_evidencia |
| `governance.protocol` | FULL | arqux_operation_manual, leer_evidencia, blueprint_lifecycle, criterio |
| `governance.preflight` | FULL | arqux_operation_manual, leer_evidencia, blueprint_lifecycle, criterio |
| `handler.how_to` | NANO | sesion_boot, arqux_operation_manual, blueprint_lifecycle, que_es_arqux, primer_proyecto, what_is_arqux, first_project |
| `handler.list` | NANO | sesion_boot, arqux_operation_manual |
| `identity.elevate` | FULL | cambiar_identidad, lecciones, criterio |
| `identity.edit` | FULL | cambiar_identidad |
| `identity.get` | FULL | cambiar_identidad, identidad, criterio |
| `identity.record` | FULL | lecciones, criterio |
| `identity.switch` | FULL | cambiar_identidad |
| `indicators.workspace` | NANO | indicadores, coordinacion_ui |
| `indicators.project` | NANO | indicadores, coordinacion_ui |
| `indicators.cycle` | NANO | indicadores, coordinacion_ui |
| `indicators.blueprint` | NANO | indicadores, coordinacion_ui |
| `indicators.task` | NANO | indicadores, coordinacion_ui |
| `issue.create` | FULL | registrar_issue |
| `issue.list` | FULL | registrar_issue |
| `issue.read` | FULL | leer_evidencia, registrar_issue, issue |
| `issue.update` | FULL | registrar_issue |
| `loop.activate` | LITE | loops_autonomos |
| `loop.advance` | LITE | loops_autonomos |
| `loop.complete` | LITE | loops_autonomos |
| `loop.deactivate` | LITE | loops_autonomos |
| `loop.list` | NANO | loops_autonomos, loop |
| `loop.register` | LITE | loops_autonomos |
| `loop.remove` | LITE | loops_autonomos |
| `loop.suggest` | LITE | loops_autonomos |
| `loop.wake` | LITE | loops_autonomos |
| `project.bind` | FULL | lecciones, leer_evidencia, pares_handlers, pausa_reanudacion |
| `project.hygiene` | FULL | lecciones, leer_evidencia, pares_handlers, pausa_reanudacion |
| `project.init` | FULL | lecciones, leer_evidencia, pares_handlers, pausa_reanudacion |
| `project.lessons` | FULL | lecciones |
| `project.status` | NANO | leer_evidencia, pares_handlers, proyecto |
| `project.unbind` | FULL | pausa_reanudacion |
| `protocol.adopt` | FULL | pausa_reanudacion, pares_handlers |
| `protocol.onboard` | FULL | pares_handlers |
| `protocol.pause` | FULL | pausa_reanudacion |
| `protocol.release` | FULL | pausa_reanudacion |
| `protocol.resume` | FULL | pausa_reanudacion |
| `secret.exec_env` | FULL | credenciales_vault |
| `secret.grant.list` | FULL | credenciales_vault |
| `secret.kinds` | FULL | credenciales_vault |
| `secret.list` | FULL | credenciales_vault, vault |
| `secret.policy` | FULL | credenciales_vault |
| `secret.policy.get` | FULL | credenciales_vault |
| `secret.policy.list` | FULL | credenciales_vault |
| `secret.use_plan` | FULL | credenciales_vault |
| `secret.verify` | FULL | credenciales_vault |
| `session.bootstrap` | NANO | sesion_boot, lecciones, sesion_compartida, coordinacion_ui |
| `session.close` | FULL | cerrar_sesion, sesion_compartida, coordinacion_ui |
| `session.compact` | FULL | cerrar_sesion, sesion_compartida, coordinacion_ui |
| `session.context.get` | FULL | leer_evidencia, pares_handlers, sesion_compartida, coordinacion_ui |
| `session.context.set` | LITE | sesion_boot, sesion_compartida, coordinacion_ui |
| `session.handoff` | FULL | pausa_reanudacion, sesion_compartida, coordinacion_ui |
| `session.participant.add` | FULL | sesion_compartida, coordinacion_ui |
| `session.participant.list` | FULL | sesion_compartida, coordinacion_ui |
| `session.participant.remove` | FULL | sesion_compartida, coordinacion_ui |
| `session.pulse.compact` | FULL | cerrar_sesion, checkpoint_wrk, lecciones, leer_evidencia, pares_handlers, pausa_reanudacion, sesion_boot, sesion_compartida, coordinacion_ui |
| `session.pulse.gc` | FULL | cerrar_sesion, checkpoint_wrk, lecciones, leer_evidencia, pares_handlers, pausa_reanudacion, sesion_boot, sesion_compartida, coordinacion_ui |
| `session.resume` | LITE | checkpoint_wrk, cerrar_sesion, pausa_reanudacion, sesion_compartida, coordinacion_ui |
| `session.status` | LITE | cerrar_sesion, pares_handlers, sesion, sesion_compartida, coordinacion_ui |
| `server.info` | NANO | runtime_frescura |
| `server.reload` | LITE | runtime_frescura |
| `setup.plantuml` | FULL | buscar_corpus |
| `skill.convert` | FULL | ciclo_skill |
| `skill.edit` | FULL | editar_skill_local, ciclo_skill |
| `skill.evolve` | FULL | ciclo_skill |
| `skill.get` | FULL | editar_skill_local, skill |
| `skill.import` | FULL | ciclo_skill |
| `skill.install` | FULL | ciclo_skill |
| `skill.list` | FULL | editar_skill_local, ciclo_skill |
| `skill.record` | FULL | ciclo_skill |
| `sync.reconcile` | FULL | sincronizar |
| `sync.run` | FULL | sincronizar |
| `task.claim` | LITE | leer_evidencia, pares_handlers |
| `task.complete` | LITE | leer_evidencia, pares_handlers |
| `task.create` | LITE | leer_evidencia, pares_handlers |
| `task.fail` | FULL | leer_evidencia, pares_handlers |
| `task.list` | FULL | pares_handlers |
| `task.read` | FULL | leer_evidencia, pares_handlers, tarea |
| `task.reopen` | FULL | leer_evidencia, pares_handlers |
| `task.run` | FULL | leer_evidencia, pares_handlers |
| `task.update` | FULL | leer_evidencia, pares_handlers |
| `template.get` | NANO | plantillas |
| `template.list` | NANO | plantillas |
| `template.refresh` | NANO | plantillas |
| `timelog.project` | FULL | registro_tiempo |
| `timelog.purge` | FULL | registro_tiempo |
| `timelog.query` | LITE | registro_tiempo, timelog |
| `timelog.review` | FULL | registro_tiempo |
| `timelog.summary` | FULL | registro_tiempo |
| `user.get` | FULL | perfil_usuario |
| `user.record` | FULL | perfil_usuario |
| `workspace.hygiene` | FULL | lecciones, leer_evidencia, pares_handlers |
| `workspace.init` | FULL | lecciones, leer_evidencia, pares_handlers |
| `workspace.lessons` | FULL | lecciones |
| `workspace.status` | NANO | leer_evidencia, pares_handlers, workspace |

## `workspace.lessons` y presupuesto de `context.detect`

`workspace.lessons(project=..., limit=..., offset=...)` es de sólo lectura: devuelve `count` total (antes de paginar), `returned`, `entries` y metadatos por lección (`name`, `source="workspace"`, `source_project`, `type`, `date`, `status`, `scope`, `lesson`, `topic`, `cause`, `prevention`). Lee entradas `LNG` del `meta-brain` con fallback de bullets legacy; `project` filtra por `source_project` sin distinguir mayúsculas.

`context.detect` conserva su contrato (`found`, `kind`, `path`, `start`). El wrapper cachea los campos de contexto con invalidación por firma de archivos (meta-brain/contextos); presupuesto local: p95 en caliente ≤ 500 ms y arranque en frío ≤ 2 s.

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.4.0 · verificado 2027-01-01 · <a href="../../../docs/es/README.md">índice de documentación</a></sub></p>
<!-- /DOC-FOOT -->

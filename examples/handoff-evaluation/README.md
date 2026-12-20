# Evaluate a governed handoff · Evaluar un relevo gobernado

[English](#english) · [Español](#español)

## English

ArqUX defines how work is delegated and reviewed. The operator sets the
limits and makes the final decision. The agents perform the work. This
check uses the real ArqUX CLI with synthetic identities and a temporary
project. The operator's decision is to preserve an order CSV layout because
a legacy importer reads the amount from column 3.

From the repository root, using Python 3.10+:

```sh
python -m venv .venv-handoff
# Activate .venv-handoff for your shell, then:
python -m pip install arqux==1.0.0.post3
python examples/handoff-evaluation/run.py
```

The expected result is the pinned version and four PASS lines. Those lines
confirm recovery of the decision and its reason with a second identity,
preservation of the sender, retrieval of a handoff evidence event as auditor,
and refusal of a write through that role without replacing the handoff.
The script runs against the installed package, uses new CLI processes and
removes its temporary workspace on exit. It does not require a model or API
key. This checks the protocol path and roles configured for the exercise.
It does not measure model behavior, different MCP clients, CSV import
behavior, automation performance or the security of the operating system.

[Illustrated scenario](https://arqux.ai/walkthrough/) ·
[Pinned handoff tests](https://github.com/FidelErnesto03/arqux/blob/v1.0.0.post3/tests/test_session_handoff.py) ·
[Evidence model](https://github.com/FidelErnesto03/arqux/blob/v1.0.0.post3/docs/en/root/EVIDENCE.md)

## Español

ArqUX establece cómo se delega y revisa el trabajo. El operador fija los
límites y toma la decisión final. Los agentes ejecutan el trabajo. Esta
prueba usa la CLI real de ArqUX con identidades de ejemplo y un proyecto
temporal. La decisión del operador es conservar el formato del CSV de
pedidos porque un importador existente lee el importe en la tercera columna.

Desde la raíz del repositorio, con Python 3.10 o posterior, crea un entorno
virtual, actívalo en tu terminal y ejecuta los tres comandos de la sección
en inglés.

El resultado esperado es la versión fijada y cuatro líneas PASS. Estas
confirman que una segunda identidad recuperó la decisión y su motivo, que
se conservó la autoría, que el auditor pudo consultar el evento de relevo y
que el protocolo rechazó su intento de escritura sin reemplazar el relevo.
El script usa el paquete instalado, abre nuevos procesos de CLI y elimina
su espacio temporal al terminar. Funciona sin modelo ni clave de API.
Comprueba el protocolo y los roles del ejercicio. La evaluación de modelos,
clientes MCP, importadores CSV, rendimientos y aislamiento del sistema
operativo requiere pruebas propias.

[Caso ilustrativo](https://arqux.ai/es/caso/) ·
[Pruebas versionadas del relevo](https://github.com/FidelErnesto03/arqux/blob/v1.0.0.post3/tests/test_session_handoff.py) ·
[Modelo de evidencia](https://github.com/FidelErnesto03/arqux/blob/v1.0.0.post3/EVIDENCE.md)

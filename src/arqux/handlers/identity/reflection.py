"""Contextual recall, consent-bound hypotheses and evidence for deliberation.

These are signals for the active agent. Neither frequency nor similarity
authorizes a change. An approved criterion lives only in its identity.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import combinations

from ...cortex.atomic import atomic_write_text
from . import behavior as b

_EVENT = re.compile(r"[a-f0-9]{20}")
_STOP = {
    "the",
    "and",
    "for",
    "when",
    "with",
    "from",
    "this",
    "that",
    "una",
    "por",
    "las",
    "los",
    "con",
    "como",
    "del",
    "para",
    "que",
    "ante",
    "sin",
    "esta",
    "este",
    "al",
    "sobre",
    "cada",
}
_NEG = {"no", "never", "avoid", "not", "nunca", "evitar", "evita", "sin", "without"}


def words(text):
    norm = unicodedata.normalize("NFKD", text[:4096].casefold())
    return (
        set(re.findall(r"[^\W_]{2,}", "".join(c for c in norm if not unicodedata.combining(c))))
        - _STOP
    )


def score(name, row, tokens):
    return sum(
        weight * len(tokens & words(row.get(field, "")))
        for field, weight in (("when", 4), ("body", 2), ("exception", 2), ("cause", 1))
    ) + 3 * len(words(name) & tokens)


def ranked(rows, situation):
    tokens = words(situation or "")
    # Stable ties, never let the newest item crowd out a better match.
    return sorted(rows, key=lambda pair: -score(*pair, tokens))


def _now():
    return datetime.now(timezone.utc)


def _folder(root, kind, prefix="behavior"):
    directory = root / (prefix + "-" + kind)
    b._check(not directory.is_symlink(), "UNSAFE_PATH", "Linked learning directory")
    return directory


def _file(root, agent, event, prefix="behavior"):
    b._check(
        b._ID.fullmatch(agent) and isinstance(event, str) and _EVENT.fullmatch(event),
        "INVALID_ARGS",
        "Invalid reference",
    )
    path = _folder(root, "pending", prefix) / f"{agent}.{event}.json"
    b._check(not path.is_symlink(), "UNSAFE_PATH", "Linked hypothesis")
    return path


def _load(file):
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 32768:
        return {}
    data = json.loads(file.read_text(encoding="utf8"))
    return data if isinstance(data, dict) else {}


def pending(root, agent, *, cleanup=False, prefix="behavior", owner_key="agent"):
    """Only the named owner's reflection or an authorized review reads drafts.

    An applied receipt binds the exact temporary note. Expired data is never
    returned. Deletion is lazy to work with a stdio server that may be offline.
    ``prefix`` selects the ``<prefix>-pending``/``<prefix>-audit`` namespace
    (``behavior`` for identities, ``user`` for user profiles) and
    ``owner_key`` the receipt field that names the guidance owner
    (``agent`` for identities, ``subject`` for user profiles).
    """
    directory = _folder(root, "pending", prefix)
    result = {}
    paths = list(directory.glob(f"{agent}.*.json"))
    if not paths:
        return result
    # A committed adoption or discard consumes the reference, even after
    # a crash between publishing the receipt and unlinking the note.
    consumed = set()
    for receipt in _folder(root, "audit", prefix).glob("*.json"):
        if not _EVENT.fullmatch(receipt.stem):
            continue
        row = _load(receipt)
        if (
            row.get(owner_key) == agent
            and row.get("state") == "applied"
            and row.get("event") == receipt.stem
        ):
            consumed.update(item["pending"] for item in row.get("changes", []) if "pending" in item)
    for path in paths:
        event = path.stem.rsplit(".", 1)[-1]
        if not _EVENT.fullmatch(event) or _file(root, agent, event, prefix) != path:
            continue
        stamp = _load(_folder(root, "audit", prefix) / (event + ".json"))
        if (
            stamp.get("event") != event
            or stamp.get("state") not in ("approved", "applied")
            or stamp.get(owner_key) != agent
            or stamp.get("action") != "defer"
        ):
            continue
        if event in consumed or datetime.fromisoformat(stamp["expires"]) <= _now():
            if cleanup:
                path.unlink(missing_ok=True)
            continue
        if stamp.get("state") == "applied" and path.is_file() and path.stat().st_size < 16384:
            raw = path.read_text(encoding="utf8")
            b._check(
                b._digest(raw) == stamp.get("note_digest"),
                "INVALID_INTEGRITY",
                "Hypothesis changed",
            )
            result[event] = json.loads(raw)
    return result


def save_pending(plan, *, prefix="behavior", owner=None):
    path = _file(
        plan.path.parent.parent, owner or plan.agent, plan.event, prefix
    )
    b._check(not path.with_name(path.name + ".lock").is_symlink(), "UNSAFE_PATH", "Unexpected link")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    b._check(not path.exists(), "REPLAY", "Duplicate hypothesis")
    atomic_write_text(plan.note, str(path), keep_backup=False)
    if path.read_text(encoding="utf8") != plan.note:
        raise OSError("Pending verification failed")


def remove_pending(plan, event, *, prefix="behavior", owner=None):
    _file(plan.path.parent.parent, owner or plan.agent, event, prefix).unlink(missing_ok=True)


def evidence(root, agent, rows, *, prefix="behavior", owner_key="agent"):
    history = []
    counts = {name: Counter() for name in rows}
    skipped = 0
    for path in _folder(root, "audit", prefix).glob("*.json"):
        if not _EVENT.fullmatch(path.stem):
            continue
        try:
            record = _load(path)
            if (
                record.get(owner_key) != agent
                or record.get("state") != "applied"
                or record.get("event") != path.stem
            ):
                continue
            if record["action"] in ("defer", "discard"):
                continue
            for change in record.get(
                "changes", [{"name": record["name"], "action": record["action"]}]
            ):
                name = change["name"]
                action = change["action"]
                if (
                    action == "assess"
                    and name in rows
                    and change.get("revision") == rows[name]["event"]
                ):
                    counts[name][change["outcome"]] += 1
                history.append(dict(utc=record["utc"], event=path.stem, **change))
        except (OSError, ValueError, TypeError, KeyError):
            skipped += 1
    history.sort(key=lambda h: h["utc"], reverse=True)
    return {
        "outcomes": {k: dict(v) for k, v in counts.items() if v},
        "reconsider": [k for k, v in counts.items() if v["contradicted"] or v["mixed"]],
        "history": history[:12],
        "history_total": len(history),
        "unreadable_receipts": skipped,
    }


def reflect(target, agent, content, situation, interpretation, *, prefix="behavior", owner_key="agent", path=None):
    rows = b.entries(content)
    root = target.parent.parent
    draft = b._text(interpretation, 320, "interpretation", False)
    scene = b._text(situation, 360, "situation", False)
    drafts = pending(root, agent, cleanup=True, prefix=prefix, owner_key=owner_key)
    signals = evidence(root, agent, rows, prefix=prefix, owner_key=owner_key)
    query = words(scene + " " + draft)
    matches = []
    for name, row in ranked(rows.items(), scene + " " + draft):
        if query and not score(name, row, query):
            continue
        matches.append(
            {
                "name": name,
                "event": row["event"],
                "lesson": row["body"],
                "when": row.get("when", ""),
                "exception": row.get("exception", ""),
                "reason": row.get("cause", ""),
                "check_exception": bool(query & words(row.get("exception", ""))),
                "possible_tension": bool(
                    draft and bool(words(draft) & _NEG) != bool(words(row["body"]) & _NEG)
                ),
            }
        )
    pairs = []
    for (a, x), (c, y) in combinations(rows.items(), 2):
        xw = words(x["body"])
        yw = words(y["body"])
        shared = words(x.get("when", "")) & words(y.get("when", ""))
        if shared or len(xw & yw) >= 2:
            pairs.append(
                {
                    "sources": {a: x["event"], c: y["event"]},
                    "check": "possible_tension"
                    if bool(xw & _NEG) != bool(yw & _NEG)
                    else "possible_overlap",
                }
            )
    space = b.capacity(content, path=path or str(target))
    return {
        "agent_id": agent,
        "written": False,
        "observed": scene,
        "hypothesis": draft,
        "active_matches": matches[:5],
        "active_index": list(rows),
        "pending_not_guidance": [dict(reference=k, **v) for k, v in sorted(drafts.items())],
        "compare": pairs[:6],
        **space,
        **signals,
        "next_step": (
            "Contrast counterexamples before revising"
            if signals["reconsider"]
            else "Check consolidation before adding"
            if space["capacity_warning"]
            else "Test this interpretation against another explanation. A new rule is optional."
        ),
        "recall": "Lexical hints only. Check meaning, scope, exceptions and contrary evidence with the user.",
    }


def transition(args, old, event, root, agent, issued, *, prefix="behavior", owner_key="agent"):
    """Plan the entire review in memory against one source revision.

    ``agent`` is the guidance owner used to resolve pending/audit references;
    ``prefix``/``owner_key`` select the learning namespace (``behavior`` for
    identities, ``user`` for user profiles).
    """
    extra = args.get("changes") or []
    b._check(
        isinstance(extra, list) and len(extra) <= 3,
        "INVALID_ARGS",
        "At most four related decisions",
    )
    updated = dict(old)
    used = set()
    messages = []
    changes = []
    note = ""
    resolved = ""
    fields = {
        "action",
        "name",
        "revision",
        "lesson",
        "cause",
        "when",
        "exception",
        "sources",
        "outcome",
        "retain_days",
        "pending",
    }
    for i, op in enumerate([args, *extra]):
        b._check(
            isinstance(op, dict) and (not i or not set(op) - fields),
            "INVALID_ARGS",
            "Use one identity per review",
        )
        key = op.get("name") or ""
        action = op.get("action", "add")
        b._check(
            isinstance(key, str)
            and b._KEY.fullmatch(key)
            and action in ("add", "replace", "retire", "consolidate", "defer", "discard", "assess"),
            "INVALID_ARGS",
            "Unknown action or key",
        )
        prior = old.get(key)
        msg = [f"{i + 1}. {action} · {key}"]
        meta = {"action": action, "name": key}
        lesson = b._text(op.get("lesson"), 320, "lesson", action not in ("assess", "discard"))
        reason = b._text(op.get("cause"), 180, "cause")
        when = b._text(op.get("when"), 160, "when", False)
        exception = b._text(op.get("exception"), 160, "exception", False)
        reference = op.get("pending")
        if reference is not None:
            b._check(
                not extra
                and action in ("add", "replace", "consolidate", "discard")
                and isinstance(reference, str),
                "INVALID_ARGS",
                "Resolve one hypothesis per review",
            )
            previous = pending(root, agent, prefix=prefix, owner_key=owner_key).get(reference)
            b._check(
                previous and previous["name"] == key,
                "STALE_HYPOTHESIS",
                "Missing, expired or unrelated hypothesis",
            )
            resolved = reference
            msg.append(
                "Se eliminará la hipótesis temporal "
                + reference
                + " · "
                + json.dumps(previous, ensure_ascii=False)
            )
            meta["pending"] = reference
        b._check(
            op.get("retain_days") is None or action == "defer",
            "INVALID_ARGS",
            "Unexpected retention",
        )
        b._check(
            op.get("outcome") is None or action == "assess", "INVALID_ARGS", "Unexpected outcome"
        )
        b._check(
            op.get("sources") is None or action == "consolidate",
            "INVALID_ARGS",
            "Unexpected sources",
        )
        if action in ("add", "defer", "discard", "consolidate"):
            b._check(not op.get("revision"), "INVALID_ARGS", "Unexpected revision")
        else:
            b._check(
                prior and prior["event"] == op.get("revision"),
                "STALE_REVISION",
                "Read the current event first",
            )
            meta["revision"] = prior["event"]
        sources = {}
        if action == "consolidate":
            sources = op.get("sources")
            b._check(
                isinstance(sources, dict)
                and 2 <= len(sources) <= 6
                and (not prior or key in sources),
                "INVALID_ARGS",
                "Choose 2–6 sources and a free or included target",
            )
            b._check(
                all(k in old and old[k]["event"] == v for k, v in sources.items()),
                "STALE_REVISION",
                "Recheck all source revisions",
            )
            meta["sources"] = sources
        elif prior and action not in ("defer", "discard", "add"):
            sources = {key: prior["event"]}
        b._check(
            not used.intersection({key, *sources}), "OVERLAPPING_CHANGES", "Choose disjoint changes"
        )
        used.update({key, *sources})
        for src in sources:
            prev = old[src]
            msg.extend(
                [
                    f"Anterior: {prev['body']}",
                    f"Clave: {src} · {prev['event']}",
                    f"Situación anterior: {prev.get('when', '')}",
                    f"Excepción anterior: {prev.get('exception', '')}",
                    f"Motivo anterior: {prev.get('cause', '')}",
                ]
            )
            if action != "assess":
                updated.pop(src)
        if action in ("add", "replace", "consolidate"):
            data = {
                "name": "behavior_" + key,
                "body": lesson,
                "cause": reason,
                "when": when,
                "exception": exception,
                "status": "current",
                "event": event,
            }
            if prior and action == "add":
                if {**prior, "event": event} == data:
                    raise b.Invalid("ALREADY_CURRENT", "Identical guidance already active")
                raise b.Invalid("NAME_CONFLICT", "Review the existing item before replacing it")
            updated[key] = data
            if action == "consolidate":
                msg.append("Sustituir todas las anteriores por una sola pauta.")
            msg.extend([f"Pauta: {lesson}", f"Cuándo: {when}", f"Excepción: {exception}"])
        elif action == "defer":
            days = op.get("retain_days")
            b._check(
                not extra and type(days) is int and 1 <= days <= 30,
                "INVALID_ARGS",
                "One hypothesis for 1–30 days",
            )
            existing = pending(root, agent, prefix=prefix, owner_key=owner_key)
            b._check(
                len(existing) < 8 and not any(x["name"] == key for x in existing.values()),
                "PENDING_CONFLICT",
                "Review existing hypotheses first",
            )
            expires = (datetime.fromisoformat(issued) + timedelta(days=days)).isoformat()
            note = json.dumps(
                {
                    "name": key,
                    "interpretation": lesson,
                    "observation": reason,
                    "when": when,
                    "exception": exception,
                    "expires": expires,
                },
                ensure_ascii=False,
            )
            msg.extend(
                [
                    "Guardar solo como hipótesis provisional, sin efecto conductual.",
                    "Archivo local de texto en " + prefix + "-pending, lectura por esta identidad. Caduca en UTC y se elimina al volver a consultar. Recibo técnico persistente.",
                    note,
                ]
            )
        else:
            b._check(not when and not exception, "INVALID_ARGS", "Unexpected conditions")
            if action == "retire":
                b._check(lesson == prior["body"], "INVALID_ARGS", "Use exact lesson to retire")
                msg.append("Retirar la pauta vigente.")
            elif action == "discard":
                b._check(
                    reference and not lesson,
                    "INVALID_ARGS",
                    "Provide pending reference and reason only",
                )
            else:
                outcome = op.get("outcome")
                b._check(
                    not lesson and outcome in ("helped", "mixed", "contradicted"),
                    "INVALID_ARGS",
                    "Choose helped, mixed or contradicted",
                )
                meta["outcome"] = outcome
                msg.append(
                    "Registrar solo el resultado "
                    + outcome
                    + " para esta revisión. La pauta sigue vigente. El motivo no se archiva."
                )
        msg.append("Motivo: " + reason)
        messages.extend(msg)
        changes.append(meta)
    b._check(
        len("\n".join(messages)) <= 7000,
        "REVIEW_TOO_LONG",
        "Split the review into smaller related groups",
    )
    return updated, messages, json.dumps(changes, sort_keys=True), note, resolved

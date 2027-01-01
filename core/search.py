"""The search of the page: messages, tasks, topics, milestones, questions, deliveries and seats. Drops are not in it."""
from __future__ import annotations

from typing import Any, Iterator

from .state import State

Row = dict[str, Any]


def rows(state: State) -> Iterator[Row]:
    def row(kind: str, name: str, title: str, text: str, by: str | None, at: str | None, place: str | None) -> Row:
        return {"kind": kind, "id": name, "title": title, "text": text, "by": by, "at": at, "place": place}
    for e in state.entries:
        if e.name not in state.questions:
            yield row("message", e.name or e.ids[0], state.title_of(e.place), e.text, e.by, e.at, e.place)
    for t in (t for t in state.tasks.values() if not t.gone):
        yield row("task", t.task, t.title, f"{t.goal} {' '.join(t.files)}", None, t.made, t.task)
        for m in t.milestones:
            yield row("milestone", f"{t.task}/{m.n}", m.text, m.sentence or "", m.by, m.at or t.made, t.task)
    for topic in (t for t in state.topics.values() if t["state"] != "removed"):
        yield row("topic", topic["topic"], topic["title"], topic.get("about", ""), None, None, topic["topic"])
    for q in state.questions.values():
        yield row("question", q.question, q.text, f"Pick: {q.pick}", q.by, q.at, "questions")
    for d in state.deliveries.values():
        yield row("delivery", d.delivery, state.tasks[d.task].title, f"{d.state} {d.reason} {' '.join(str(f['file']) for f in d.files)}", d.by, d.at, d.task)
    for seat, word in state.seats.items():
        yield row("seat", seat, seat, word, seat, max((w["at"] for w in state.writers.values() if w["seat"] == seat), default=None), None)


def search(state: State, words: str, by: str | None, limit: int) -> Row:
    asked, found = words.casefold().split(), []
    for r in rows(state):
        whole = f"{r['id']} {r['title']} {r['text']}".casefold()
        if by and r["by"] != by or not (asked or by) or not all(w in whole for w in asked):
            continue
        first = min((p for p in (r["text"].casefold().find(w) for w in asked) if p >= 0), default=0)
        begin = max(0, first - 60)
        found.append({**r, "text": r["text"][begin:begin + 200]})
    return {"ok": True, "found": sorted(found, key=lambda r: r["at"] or "", reverse=True)[:limit]}

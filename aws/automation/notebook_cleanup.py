"""
Keeps the PCS notebook from filling up (runs inside the download task).

NotebookLM allows about 500 sources per notebook and greys out "Add source" at
the limit, which stops every new video and podcast. So before new work starts,
a notebook with CLEAN_AT or more sources gets its oldest finished ones removed,
at most CLEAN_BATCH per run (a run adds fewer than that).

A source is removed only when ALL of these are true:
  - the bot added it ("U<unit>C<chapter> - <course> [hash].pdf" / ".txt");
  - its chapter video or its unit's podcast is finished in the notebook;
  - its unit is not in progress for a chapter video, podcast or study guide.
Finished videos and podcasts stay: NotebookLM keeps them when a source goes.
"""
from __future__ import annotations

import logging
import os
import re
import time

from boto3.dynamodb.conditions import Key
from playwright.sync_api import Error as BrowserError

import creator
import extras_rules as er
from creator import CreatorError, NotebookFull

log = logging.getLogger("cleanup")

CLEAN_AT = int(os.environ.get("NOTEBOOK_CLEAN_AT", "400"))
CLEAN_BATCH = int(os.environ.get("NOTEBOOK_CLEAN_BATCH", "40"))
CLEAN_SECONDS = 240
WARN_AT = 450                 # still this many after a clean-up: tell the team
FULL_PAUSE_SECONDS = 3600
CREATOR_ACTIVE = "C"          # 'active' index value of chapter-video units

_BOT_SOURCE_RE = re.compile(r"^(U(\d+)C\d+ - (.+)) \[[0-9a-f]{8}\]\.(?:pdf|txt)$")


def in_use(table) -> tuple[set, set]:
    """({(unit, course)}, {exact source names}) of everything still in progress."""
    units, names = set(), set()
    for active in [CREATOR_ACTIVE] + [k.active for k in er.KINDS]:
        kwargs = {}
        while True:
            resp = table.query(IndexName="active", KeyConditionExpression=Key("active").eq(active), **kwargs)
            for found in resp.get("Items", []):
                it = table.get_item(Key={"pk": found["pk"]}, ConsistentRead=True).get("Item")
                if not it:
                    continue
                course = it["course_name"] if active == CREATOR_ACTIVE else er.course_title(it["course_raw"])
                units.add((int(it["unit"]), creator.safe_name(course)))
                names.update(it.get("sources") or [])
                names.update(c["source"] for c in it.get("chapters", []) if c.get("source"))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
    return units, names


def removable(sources: list[str], items: list, busy_units: set, busy_names: set) -> list[str]:
    """Finished bot sources that nothing in progress needs, oldest first."""
    videos, podcasts = {}, {}
    for age, a in enumerate(items):          # Studio lists the newest first
        if a.ready_video:
            videos.setdefault(creator.safe_name(a.title), age)
        elif a.ready_audio:
            podcasts.setdefault(creator.safe_name(a.title), age)
    out = []
    for name in sources:
        m = _BOT_SOURCE_RE.match(name)
        if not m or name in busy_names:
            continue
        unit, course = int(m[2]), m[3]
        # (a very long course name is cut short in the source name)
        if any(unit == u and (c == course or c.startswith(course)) for u, c in busy_units):
            continue
        ages = [x for x in (videos.get(m[1]), podcasts.get(f"Podcast U{unit} - {course}")) if x is not None]
        if ages:
            out.append((min(ages), name))
    return [n for _, n in sorted(out, key=lambda x: -x[0])]


def tidy(page, table, deadline: float, alert=None) -> int:
    """Remove finished sources when the notebook is filling up; returns how many.
    A problem here never stops the videos."""
    removed = 0
    try:
        sources = creator.source_names(page)
        if len(sources) < CLEAN_AT:
            return 0
        todo = removable(sources, creator.studio_items(page), *in_use(table))[:CLEAN_BATCH]
        stop, failures = min(deadline, time.time() + CLEAN_SECONDS), 0
        for name in todo:
            if time.time() > stop or failures >= 3:
                break
            try:
                creator.remove_source(page, name)
                removed, failures = removed + 1, 0
            except (CreatorError, BrowserError) as e:
                failures += 1
                log.warning("Could not remove finished source %s: %s", name, str(e)[:200])
                creator.close_popups(page)
        left = len(sources) - removed
        log.info("Notebook clean-up: %d source(s), %d finished one(s) removed, %d left", len(sources), removed, left)
        if left >= WARN_AT and alert:
            alert("notebook_filling", "SLC automation: the NotebookLM notebook is nearly full",
                  f"The PCS notebook has {left} sources (it stops working at about 500), and the automatic "
                  f"clean-up removed {removed} this time. If this email keeps coming, please remove sources "
                  "that are no longer needed by hand.")
    except Exception:
        log.exception("Notebook clean-up failed")
    return removed


def pause_for_limit(store, e: Exception, alert=None) -> None:
    """NotebookLM can't take more right now: wait, and tell the team why (once)."""
    if isinstance(e, NotebookFull):
        store.pause("The NotebookLM notebook is full.", FULL_PAUSE_SECONDS)
        if alert:
            alert("notebook_full", "SLC automation: the NotebookLM notebook is full",
                  f"No new chapter videos or podcasts can be started: {e}\n\n"
                  "The automatic clean-up could not make room. Please remove sources that are no longer needed "
                  "from the PCS notebook. The bot tries again every hour. Nothing is lost.")
        return
    store.pause(f"NotebookLM limit: {e}")
    if alert:
        alert("creator_quota", "SLC automation: NotebookLM limit reached",
              f"NotebookLM won't make more right now:\n\n{e}\n\n"
              "The bot waits 3 hours and tries again. Nothing is lost.")

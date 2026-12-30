"""Automatic notebook clean-up: what may be removed, when, and what happens when it's full."""
import time
import unittest
from decimal import Decimal
from unittest import mock

import test_creator_runner as base  # sets the fake AWS environment and the path
from test_creator_runner import COURSE, Ctx, mock_aws

import creator  # noqa: E402
import creator_runner as R  # noqa: E402
import notebook_cleanup as N  # noqa: E402

DONE = "Level 3 Diploma in Playwork (NVQ)"


def src(u, c, course=DONE, ext="pdf"):
    return f"U{u}C{c} - {course} [0123abcd].{ext}"


def video(u, c, course=DONE, title=None):
    return creator.Artifact(f"v{u}-{c}", title or f"U{u}C{c} - {course}", "8:04 · Explainer · 1 source", "videocam",
                            "Video Overview")


def podcast(u, course=DONE):
    return creator.Artifact(f"p{u}", f"Podcast U{u} - {course}", "12:40 · Deep dive · 4 sources", "audio_spark",
                            "Audio Overview")


class Removable(unittest.TestCase):
    def test_only_finished_bot_sources_oldest_first(self):
        making = creator.Artifact("g", "Generating explainer Video Overview…", "", "progress_activity", "Video Overview")
        sources = ["Chapter-1 by hand.pdf", src(1, 1), src(1, 2), src(2, 1, ext="txt"), src(9, 1)]
        items = [making, video(1, 2), video(1, 1), podcast(2)]          # newest first; U9 has nothing finished
        self.assertEqual(N.removable(sources, items, set(), set()), [src(2, 1, ext="txt"), src(1, 1), src(1, 2)])

    def test_units_in_progress_are_kept(self):
        sources = [src(1, 1), src(2, 1), src(11, 1)]
        items = [video(1, 1), video(2, 1), video(11, 1)]
        self.assertEqual(N.removable(sources, items, {(1, DONE)}, {src(2, 1)}), [src(11, 1)])

    def test_unfinished_or_failed_items_do_not_count(self):
        failed = creator.Artifact("f", f"U1C1 - {DONE}", "Generation failed", "error", "Video Overview")
        self.assertEqual(N.removable([src(1, 1)], [failed], set(), set()), [])


@unittest.skipIf(mock_aws is None, "moto not installed")
class InTheRun(base.Runner):
    # only this class's own tests, with the parent's fake notebook and table
    def setUp(self):
        super().setUp()
        self.sources, self.removed = [], []
        def remove(page, name):
            self.sources.remove(name)
            self.removed.append(name)
        for name, fn in {"source_names": lambda page: list(self.sources), "remove_source": remove}.items():
            p = mock.patch.object(creator, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def fill(self, n):
        for i in range(1, n + 1):
            self.sources.append(src(7, i))
            self.nb.items[f"old{i}"] = video(7, i)

    def test_below_400_nothing_is_removed(self):
        self.unit()
        self.fill(399)
        self.run_once()
        self.assertEqual(self.removed, [])

    def test_at_400_makes_room_and_still_starts_videos(self):
        self.unit()
        self.fill(400)
        self.assertEqual(self.run_once()["started"], 3)
        self.assertEqual(len(self.removed), N.CLEAN_BATCH)
        self.assertEqual(self.removed[0], src(7, 400))                 # oldest first
        self.assertEqual(self.alerts, [])

    def test_unit_in_progress_is_never_touched(self):
        self.unit()
        mine = [src(1, n, COURSE) for n in (1, 2, 3)]
        self.sources += mine
        for n in (1, 2, 3):                                            # even with finished videos of the same name
            self.nb.items[f"x{n}"] = video(1, n, COURSE)
            self.nb.sources[f"v1-{n}"] = "another version of the PDF.pdf"
        pod = src(5, 1, "Level 2 Diploma in Care")                     # a podcast being made
        self.sources.append(pod)
        self.nb.items["y"] = video(5, 1, "Level 2 Diploma in Care")
        self.table.put_item(Item={"pk": "PUNIT#1", "active": "P", "created_at": Decimal("1"), "state": "audio",
                                  "unit": 5, "course_raw": "Qualifi Level 2 Diploma in Care", "sources": [pod]})
        with mock.patch.object(N, "CLEAN_BATCH", 1000):
            self.fill(400)
            self.run_once()
        self.assertEqual(len(self.removed), 400)
        self.assertEqual(sorted(self.sources), sorted(mine + [pod]))

    def test_cannot_tell_what_is_in_use_removes_nothing(self):
        self.unit()
        self.fill(400)
        with mock.patch.object(N, "in_use", side_effect=KeyError("course_name")):
            self.assertEqual(self.run_once()["started"], 3)
        self.assertEqual(self.removed, [])

    def test_removal_problem_stops_after_three_and_videos_go_on(self):
        self.unit()
        self.fill(400)
        with mock.patch.object(creator, "remove_source", side_effect=creator.CreatorError("menu")) as m:
            self.assertEqual(self.run_once()["started"], 3)
        self.assertEqual(m.call_count, 3)

    def test_full_notebook_pauses_and_emails_once_without_using_attempts(self):
        self.unit()
        with mock.patch.object(creator, "upload_source", side_effect=creator.NotebookFull("full")) as m:
            self.assertTrue(self.run_once()["paused"])
            self.run_once()
            self.assertEqual(m.call_count, 1)                          # not one try per chapter
        self.assertEqual(self.alerts, ["notebook_full"])
        self.assertEqual([(c["state"], int(c["attempts"])) for c in self.get()["chapters"]], [("queued", 0)] * 3)
        until = float(self.table.get_item(Key={"pk": "AUTOCFG#creator_pause"})["Item"]["until"])
        self.assertLess(until - time.time(), 3700)


for _n in [n for n in dir(base.Runner) if n.startswith("test_")]:
    setattr(InTheRun, _n, None)                                       # don't run the parent's tests twice


PAGE = """<button aria-label="Add source" %s>Add source</button><p>%s</p>
<div id=l></div><script>
const names=%s;
for(const n of names){const r=document.createElement('div');
 const c=document.createElement('input');c.type='checkbox';c.setAttribute('aria-label','Select '+n);
 const b=document.createElement('button');b.className='source-item-more-button';b.setAttribute('aria-description',n);b.textContent='more';
 b.onclick=()=>{const m=document.createElement('div');m.setAttribute('role','menuitem');m.textContent='Remove source';
  m.onclick=()=>{m.remove();const d=document.createElement('mat-dialog-container');d.innerHTML='<p></p><button>Cancel</button><button>Delete</button>';
   d.querySelector('p').textContent='Delete '+(window.wrong||n)+'?';d.lastChild.onclick=()=>{d.remove();r.remove()};document.body.append(d)};
  document.body.append(m)};
 r.append(c,b);document.getElementById('l').append(r)}</script>"""


class RealBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.p = sync_playwright().start()
        cls.b = cls.p.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.b.close()
        cls.p.stop()

    def page(self, names, disabled="", text=""):
        import json
        page = self.b.new_page()
        page.set_content(PAGE % (disabled, text, json.dumps(names)))
        return page

    def test_removes_exactly_the_named_source(self):
        names = [src(1, 1), src(1, 11), src(1, 1, 'A "quoted" course – RQF')]
        page = self.page(names)
        creator.remove_source(page, names[2])
        creator.remove_source(page, names[0])
        self.assertEqual(creator.source_names(page), [names[1]])

    def test_wrong_confirmation_or_duplicate_names_remove_nothing(self):
        page = self.page([src(1, 1)])
        page.evaluate("window.wrong = 'something else.pdf'")
        with self.assertRaises(creator.CreatorError):
            creator.remove_source(page, src(1, 1))
        twice = self.page([src(1, 1)] * 2)
        with self.assertRaises(creator.CreatorError):
            creator.remove_source(twice, src(1, 1))
        self.assertEqual((len(creator.source_names(page)), len(creator.source_names(twice))), (1, 2))

    def test_greyed_out_button_means_full(self):
        real = creator.PWTimeout
        page = self.page([src(1, 1)], "disabled", "This notebook has reached its source limit")
        page.set_default_timeout(500)
        btn = type(page.get_by_role("button"))
        click = btn.click
        with mock.patch.object(btn, "click", lambda self, **k: click(self, timeout=500)):
            with self.assertRaises(creator.NotebookFull):
                creator._click_add_source(page)
            with self.assertRaises(real):                              # greyed out for another reason
                creator._click_add_source(self.page([src(1, 1)], "disabled"))


if __name__ == "__main__":
    unittest.main()

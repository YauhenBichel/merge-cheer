"""Merge Cheer must pick a GIF for every group and never shell the title."""

from __future__ import annotations

import re
import importlib.util
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = ROOT / "action.yml"
SCRIPT = ROOT / "src" / "celebrate.py"
GIFS = ROOT / "gifs"
STILLS = ROOT / "stills"


def _load():
    spec = importlib.util.spec_from_file_location("celebrate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CelebrateTest(unittest.TestCase):
    def test_every_group_has_a_gif(self) -> None:
        celebrate = _load()
        for group in celebrate.GROUPS:
            names = list((GIFS / group).glob("*.gif"))
            self.assertTrue(names, f"{group} has no GIF")

    def test_a_group_can_hold_several_gifs(self) -> None:
        celebrate = _load()
        counts = [len(list((GIFS / group).glob("*.gif"))) for group in celebrate.GROUPS]
        self.assertGreaterEqual(max(counts), 2)

    def test_mood_groups_have_two_owned_gifs(self) -> None:
        for group in (
            "party",
            "space",
            "magic",
            "coffee",
            "robot",
            "comic",
            "sunny",
            "game",
            "sticker",
            "yeah",
            "devops",
            "sre",
            "qa",
            "design",
            "architecture",
            "engineering",
            "backend",
            "frontend",
            "java",
            "python",
            "cpp",
            "golang",
        ):
            names = list((GIFS / group).glob("*.gif"))
            self.assertGreaterEqual(len(names), 2, group)

    def test_seasonal_groups_are_drawn_and_pinned_by_name(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate.SEASONAL_GROUPS,
            ("christmas", "newyear", "halloween", "hacktoberfest", "birthday"),
        )
        for group in celebrate.SEASONAL_GROUPS:
            self.assertEqual(len(celebrate.BUNDLED_GIFS[group]), 2, group)
            self.assertEqual(celebrate.resolve_group("chore: bump", group), group)
        names = {path.name for path in (GIFS / "christmas").glob("*.gif")}
        self.assertEqual(names, {"tree.gif", "gift.gif"})
        names = {path.name for path in (GIFS / "newyear").glob("*.gif")}
        self.assertEqual(names, {"fireworks.gif", "clock.gif"})
        self.assertEqual(celebrate.resolve_group("chore: bump", "christmas"), "christmas")
        self.assertEqual(celebrate.resolve_group("chore: bump", "xmas"), "christmas")
        self.assertEqual(celebrate.resolve_group("chore: bump", "newyear"), "newyear")
        self.assertEqual(celebrate.resolve_group("chore: bump", "new_year"), "newyear")
        self.assertEqual(celebrate.resolve_group("chore: bump", "nye"), "newyear")

    def test_seasonal_title_keywords_win_first(self) -> None:
        celebrate = _load()
        # "new " alone is a ship keyword; "new year" must not land there.
        self.assertEqual(celebrate.pick_from_title("chore: happy new year"), "newyear")
        self.assertEqual(celebrate.pick_from_title("feat: add Christmas banner"), "christmas")
        self.assertEqual(celebrate.pick_from_title("fix: xmas sale total"), "christmas")
        self.assertEqual(celebrate.pick_from_title("feat: new login"), "ship")

    def test_auto_never_picks_a_seasonal_group(self) -> None:
        celebrate = _load()
        picked = {celebrate.pick_random_group(str(number)) for number in range(1, 2000)}
        self.assertEqual(picked & set(celebrate.SEASONAL_GROUPS), set())
        everyday = set(celebrate.GROUPS) - set(celebrate.SEASONAL_GROUPS)
        self.assertEqual(picked, everyday)

    def test_seasonal_loops_have_real_motion(self) -> None:
        # Stdlib only (CI has no Pillow): every GIF frame starts with a
        # graphic control extension, 0x21 0xF9 0x04.
        for group in _load().SEASONAL_GROUPS:
            for path in (GIFS / group).glob("*.gif"):
                frames = path.read_bytes().count(b"\x21\xf9\x04")
                self.assertGreaterEqual(frames, 10, path.name)

    def test_seasonal_group_follows_the_calendar(self) -> None:
        import datetime

        celebrate = _load()
        day = datetime.date
        pick = celebrate.seasonal_group
        self.assertEqual(pick(day(2026, 12, 23)), "")
        self.assertEqual(pick(day(2026, 12, 24)), "christmas")
        self.assertEqual(pick(day(2026, 12, 26)), "christmas")
        self.assertEqual(pick(day(2026, 12, 27)), "")
        self.assertEqual(pick(day(2026, 12, 31)), "newyear")
        self.assertEqual(pick(day(2027, 1, 1)), "newyear")
        self.assertEqual(pick(day(2027, 1, 2)), "")
        self.assertEqual(pick(day(2026, 10, 31)), "halloween")
        self.assertEqual(pick(day(2026, 7, 14)), "")

    def test_seasonal_birthday_is_the_repository_anniversary(self) -> None:
        import datetime

        celebrate = _load()
        born = datetime.date(2024, 3, 9)
        pick = celebrate.seasonal_group
        self.assertEqual(pick(datetime.date(2026, 3, 9), "", born), "birthday")
        self.assertEqual(pick(datetime.date(2024, 3, 9), "", born), "")  # day one
        self.assertEqual(pick(datetime.date(2026, 3, 10), "", born), "")
        self.assertEqual(pick(datetime.date(2026, 3, 9)), "")
        # A fixed holiday wins over a birthday on the same day.
        xmas = datetime.date(2020, 12, 25)
        self.assertEqual(pick(datetime.date(2026, 12, 25), "", xmas), "christmas")

    def test_seasonal_hacktoberfest_needs_october_and_the_label(self) -> None:
        import datetime

        celebrate = _load()
        pick = celebrate.seasonal_group
        self.assertEqual(pick(datetime.date(2026, 10, 12), "bug, Hacktoberfest"), "hacktoberfest")
        self.assertEqual(pick(datetime.date(2026, 10, 12), "hacktoberfest-accepted"), "hacktoberfest")
        self.assertEqual(pick(datetime.date(2026, 10, 12), "bug"), "")
        self.assertEqual(pick(datetime.date(2026, 11, 2), "hacktoberfest"), "")
        self.assertEqual(pick(datetime.date(2026, 10, 31), "hacktoberfest"), "halloween")

    def test_seasonal_input_parsing(self) -> None:
        import datetime

        celebrate = _load()
        self.assertTrue(celebrate.seasonal_enabled("true"))
        self.assertTrue(celebrate.seasonal_enabled(" TRUE "))
        self.assertFalse(celebrate.seasonal_enabled(""))
        self.assertFalse(celebrate.seasonal_enabled("false"))
        self.assertEqual(
            celebrate.parse_day("2026-12-25T10:11:12Z"), datetime.date(2026, 12, 25)
        )
        self.assertIsNone(celebrate.parse_day(""))
        self.assertIsNone(celebrate.parse_day("soon"))

    def test_action_passes_the_seasonal_inputs(self) -> None:
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("SEASONAL: ${{ inputs.seasonal }}", text)
        self.assertIn("PR_MERGED_AT: ${{ github.event.pull_request.merged_at }}", text)
        self.assertIn("REPO_CREATED_AT: ${{ github.event.repository.created_at }}", text)

    def test_comic_has_a_third_gif(self) -> None:
        names = {path.name for path in (GIFS / "comic").glob("*.gif")}
        self.assertEqual(names, {"burst.gif", "pop.gif", "alt.gif"})

    def test_no_gif_is_unused(self) -> None:
        celebrate = _load()
        allowed = set(celebrate.GROUPS)
        leftovers = [path.name for path in GIFS.glob("*.gif")]
        leftovers.extend(
            str(path.relative_to(GIFS))
            for path in GIFS.rglob("*.gif")
            if path.parent != GIFS and path.parent.name not in allowed
        )
        self.assertEqual(leftovers, [])

    def test_gifs_are_small_enough_for_a_comment(self) -> None:
        oversized = [
            f"{path.relative_to(GIFS)} {path.stat().st_size // 1024} KB"
            for path in GIFS.rglob("*.gif")
            if path.stat().st_size > 180 * 1024
        ]
        self.assertEqual(oversized, [])

    def test_rebuild_stills_exist(self) -> None:
        for name in (
            "celebration",
            "celebration-burst",
            "ship-it",
            "ship-boost",
            "nailed-it",
            "fix-spark",
            "nice-work",
            "docs-glow",
            "high-five",
            "cleanup",
            "cleanup-sweep",
            "party-confetti",
            "party-toast",
            "space-planet",
            "space-comet",
            "magic-wand",
            "magic-sparkles",
            "coffee-mug",
            "coffee-night",
            "robot-wave",
            "robot-dance",
            "comic-burst",
            "comic-pop",
            "sunny-sun",
            "sunny-rainbow",
            "game-levelup",
            "game-combo",
            "sticker-star",
            "sticker-thumb",
            "yeah-pump",
            "yeah-jump",
            "devops-loop",
            "devops-pipeline",
            "sre-lighthouse",
            "sre-pager",
            "qa-lens",
            "qa-pass",
            "design-palette",
            "design-frames",
            "architecture-blocks",
            "architecture-blueprint",
            "engineering-wrench",
            "engineering-build",
            "backend-db",
            "backend-server",
            "frontend-browser",
            "frontend-cursor",
            "java-mug",
            "python-snake",
            "python-coil",
            "cpp-plus",
            "cpp-gear",
            "golang-gopher",
            "golang-wave",
        ):
            self.assertTrue((STILLS / f"{name}.png").is_file(), name)

    def test_title_picks_the_group(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.pick_from_title("fix: leak"), "fix")
        self.assertEqual(celebrate.pick_from_title("feat: add login"), "ship")
        self.assertEqual(celebrate.pick_from_title("docs: readme"), "docs")
        self.assertEqual(celebrate.pick_from_title("test: cover ci"), "tests")
        self.assertEqual(celebrate.pick_from_title("build: webpack"), "tests")
        self.assertEqual(celebrate.pick_from_title("build lockfile"), "tests")
        self.assertEqual(celebrate.pick_from_title("refactor: clean path"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore: bump"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("welcome first contrib"), "welcome")
        self.assertEqual(celebrate.pick_from_title("party time"), "party")
        self.assertEqual(celebrate.pick_from_title("congrats team"), "party")
        self.assertEqual(celebrate.pick_from_title("woo hooray"), "party")
        self.assertEqual(celebrate.pick_from_title("chore: orbit cosmos"), "space")
        self.assertEqual(celebrate.pick_from_title("chore: magic wand"), "magic")
        self.assertEqual(celebrate.pick_from_title("chore: coffee"), "coffee")
        self.assertEqual(celebrate.pick_from_title("chore: robot helper"), "robot")
        self.assertEqual(celebrate.pick_from_title("chore: comic kapow"), "comic")
        self.assertEqual(celebrate.pick_from_title("chore: sunny day"), "sunny")
        self.assertEqual(celebrate.pick_from_title("chore: level-up combo"), "game")
        self.assertEqual(celebrate.pick_from_title("chore: sticker pack"), "sticker")
        self.assertEqual(celebrate.pick_from_title("chore: yeah let's go"), "yeah")
        self.assertEqual(celebrate.pick_from_title("chore: kubernetes helm"), "devops")
        self.assertEqual(celebrate.pick_from_title("chore: on-call slo"), "sre")
        self.assertEqual(celebrate.pick_from_title("chore: qa sdet"), "qa")
        self.assertEqual(celebrate.pick_from_title("chore: figma mockup"), "design")
        self.assertEqual(celebrate.pick_from_title("chore: architecture adr"), "architecture")
        self.assertEqual(celebrate.pick_from_title("chore: swe: helper"), "engineering")
        self.assertEqual(celebrate.pick_from_title("chore: backend graphql"), "backend")
        self.assertEqual(celebrate.pick_from_title("chore: javascript react"), "frontend")
        self.assertEqual(celebrate.pick_from_title("chore: python django"), "python")
        self.assertEqual(celebrate.pick_from_title("chore: cpp: move"), "cpp")
        self.assertEqual(celebrate.pick_from_title("chore: golang gopher"), "golang")
        self.assertEqual(celebrate.pick_from_title("chore: java: streams"), "java")
        self.assertEqual(celebrate.pick_from_title("perf: speed up query"), "ship")
        self.assertEqual(celebrate.pick_from_title("revert: bad merge"), "fix")
        self.assertEqual(celebrate.pick_from_title("deps: bump requests"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("docs: perfect the wording"), "docs")

    def test_mood_keywords_do_not_steal_conventional_types(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.pick_from_title("feat: add party mode"), "ship")
        self.assertEqual(celebrate.pick_from_title("fix: magic number"), "fix")
        self.assertEqual(celebrate.pick_from_title("docs: coffee guide"), "docs")
        self.assertEqual(celebrate.pick_from_title("namespace cleanup"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("feat: add comic mode"), "ship")
        self.assertEqual(celebrate.pick_from_title("fix: combo overflow"), "fix")
        self.assertEqual(celebrate.pick_from_title("docs: sticker pack"), "docs")
        self.assertEqual(celebrate.pick_from_title("test: sunny path"), "tests")
        self.assertEqual(celebrate.pick_from_title("refactor: yeah helper"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore: power"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore: game night"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("feat: add chore mode"), "ship")
        self.assertEqual(celebrate.pick_from_title("choreography notes"), "celebration")
        self.assertEqual(celebrate.pick_from_title("feat: add python client"), "ship")
        self.assertEqual(celebrate.pick_from_title("fix: java null"), "fix")
        self.assertEqual(celebrate.pick_from_title("test: frontend grid"), "tests")
        self.assertEqual(celebrate.pick_from_title("docs: devops runbook"), "docs")
        self.assertEqual(celebrate.pick_from_title("feat: add build mode"), "ship")
        self.assertEqual(celebrate.pick_from_title("rebuild the cache"), "celebration")
        self.assertEqual(celebrate.pick_from_title("chore: build image"), "cleanup")

    def test_first_timer_generic_title_is_welcome(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate.pick_from_title("chore: bump", "FIRST_TIME_CONTRIBUTOR"),
            "cleanup",
        )
        self.assertEqual(
            celebrate.pick_from_title("misc tweaks", "FIRST_TIME_CONTRIBUTOR"),
            "welcome",
        )
        self.assertEqual(celebrate.pick_from_title("fix: leak", "FIRST_TIMER"), "fix")

    def test_auto_topic_picks_a_shipped_group(self) -> None:
        celebrate = _load()
        group = celebrate.resolve_group("feat: add login", "auto", seed="12")
        self.assertIn(group, celebrate.GROUPS)

    def test_unset_topic_picks_from_the_title(self) -> None:
        celebrate = _load()
        for topic in ("", "   ", "title", "Title"):
            with self.subTest(topic=topic):
                self.assertEqual(celebrate.normalize_topic(topic), "title")
        for number in range(1, 40):
            self.assertEqual(
                celebrate.resolve_group("fix: leak", "", seed=str(number)),
                celebrate.resolve_group("fix: leak", "title", seed=str(number)),
            )
        self.assertEqual(celebrate.moment_topic("merge", "", "", ""), "title")

    def test_auto_and_pinned_topics_still_win_over_the_title(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.normalize_topic("auto"), "auto")
        self.assertEqual(
            celebrate.resolve_group("docs: readme pass", "ship", seed="7"), "ship"
        )
        groups = {
            celebrate.resolve_group("docs: readme pass", "auto", seed=str(number))
            for number in range(1, 80)
        }
        self.assertGreater(len(groups), 1)

    def test_auto_topic_ignores_title_keywords(self) -> None:
        celebrate = _load()
        from_feat = celebrate.resolve_group("feat: add login", "auto", seed="12")
        from_fix = celebrate.resolve_group("fix: leak", "auto", seed="12")
        from_chore = celebrate.resolve_group("chore: bump", "auto", seed="12")
        self.assertEqual(from_feat, from_fix)
        self.assertEqual(from_fix, from_chore)
        self.assertIn(from_feat, celebrate.GROUPS)

    def test_auto_topic_can_vary_by_pr_number(self) -> None:
        celebrate = _load()
        groups = {
            celebrate.resolve_group("chore: bump", "auto", seed=str(number))
            for number in range(1, 80)
        }
        self.assertGreater(len(groups), 1)
        self.assertTrue(groups <= set(celebrate.GROUPS))

    def test_title_topic_uses_the_title(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.resolve_group("feat: add login", "title"), "ship")
        self.assertEqual(celebrate.resolve_group("fix: leak", "title"), "fix")

    def test_explicit_topic_selects_that_group(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.resolve_group("fix: leak", "ship"), "ship")
        self.assertEqual(celebrate.resolve_group("fix: leak", "launch"), "ship")
        self.assertEqual(celebrate.resolve_group("chore: bump", "welcome"), "welcome")
        self.assertEqual(celebrate.resolve_group("chore: bump", "nailed-it"), "fix")
        self.assertEqual(celebrate.resolve_group("chore: bump", "party"), "party")
        self.assertEqual(celebrate.resolve_group("chore: bump", "congrats"), "party")
        self.assertEqual(celebrate.resolve_group("chore: bump", "space"), "space")
        self.assertEqual(celebrate.resolve_group("chore: bump", "magic"), "magic")
        self.assertEqual(celebrate.resolve_group("chore: bump", "coffee"), "coffee")
        self.assertEqual(celebrate.resolve_group("chore: bump", "bot"), "robot")
        self.assertEqual(celebrate.resolve_group("chore: bump", "comic"), "comic")
        self.assertEqual(celebrate.resolve_group("chore: bump", "kapow"), "comic")
        self.assertEqual(celebrate.resolve_group("chore: bump", "sunny"), "sunny")
        self.assertEqual(celebrate.resolve_group("chore: bump", "level-up"), "game")
        self.assertEqual(celebrate.resolve_group("chore: bump", "sticker"), "sticker")
        self.assertEqual(celebrate.resolve_group("chore: bump", "yeah"), "yeah")
        self.assertEqual(celebrate.resolve_group("chore: bump", "lets-go"), "yeah")
        self.assertEqual(celebrate.resolve_group("chore: bump", "devops"), "devops")
        self.assertEqual(celebrate.resolve_group("chore: bump", "k8s"), "devops")
        self.assertEqual(celebrate.resolve_group("chore: bump", "testing"), "qa")
        self.assertEqual(celebrate.resolve_group("chore: bump", "python"), "python")
        self.assertEqual(celebrate.resolve_group("chore: bump", "go"), "golang")
        self.assertEqual(celebrate.resolve_group("chore: bump", "c++"), "cpp")
        self.assertEqual(celebrate.resolve_group("chore: bump", "javascript"), "frontend")

    def test_unknown_topic_falls_back_to_celebration(self) -> None:
        celebrate = _load()
        buf = io.StringIO()
        with redirect_stderr(buf):
            group = celebrate.resolve_group("fix: leak", "party-mode")
        self.assertEqual(group, "celebration")
        self.assertIn("party-mode", buf.getvalue())
        self.assertIn("ship", buf.getvalue())
        self.assertIn("welcome", buf.getvalue())

    def test_gif_pick_is_stable_for_a_seed(self) -> None:
        celebrate = _load()
        names = ["a.gif", "b.gif", "c.gif"]
        first = celebrate.pick_gif_name(names, "12:ship")
        second = celebrate.pick_gif_name(names, "12:ship")
        self.assertEqual(first, second)
        self.assertIn(first, names)

    def test_bundled_url_strips_ref_prefixes(self) -> None:
        celebrate = _load()
        url = celebrate.bundled_url(
            "YauhenBichel/merge-cheer", "refs/tags/v1", "ship", "ship-it.gif"
        )
        self.assertEqual(
            url,
            "https://raw.githubusercontent.com/YauhenBichel/merge-cheer/v1/gifs/ship/ship-it.gif",
        )

    def test_bundled_url_falls_back_when_action_repo_is_empty(self) -> None:
        celebrate = _load()
        url = celebrate.bundled_url("", "v1.5.0", "ship", "ship-it.gif")
        self.assertEqual(
            url,
            "https://raw.githubusercontent.com/YauhenBichel/merge-cheer/v1.5.0/gifs/ship/ship-it.gif",
        )
        blank = celebrate.bundled_url("   ", "main", "comic", "burst.gif")
        self.assertEqual(
            blank,
            "https://raw.githubusercontent.com/YauhenBichel/merge-cheer/main/gifs/comic/burst.gif",
        )

    def test_comment_mentions_the_author(self) -> None:
        celebrate = _load()
        body = celebrate.comment_body(
            "Merged — thank you @{author}.",
            "alice",
            "ship it",
            "https://example.test/ship/ship-it.gif",
        )
        self.assertIn("@alice", body)
        self.assertIn("ship-it.gif", body)
        self.assertIn('width="280"', body)
        self.assertIn("<img ", body)
        self.assertIn("<!-- merge-cheer:merge -->", body)
        self.assertNotIn("<!-- merge-cheer -->\n", body)
        self.assertNotIn("First contribution — welcome.", body)

    def test_comment_appends_a_safe_note(self) -> None:
        celebrate = _load()
        body = celebrate.comment_body(
            "Merged — thank you @{author}.",
            "alice",
            "ship it",
            "https://example.test/ship/ship-it.gif",
            note="Come hang out on Discord — https://discord.gg/your-invite",
        )
        self.assertIn("Merged — thank you @alice.", body)
        self.assertIn("Come hang out on Discord — https://discord.gg/your-invite", body)
        self.assertLess(
            body.index("Merged — thank you @alice."),
            body.index("Come hang out on Discord"),
        )
        self.assertLess(
            body.index("Come hang out on Discord"),
            body.index("<img "),
        )
        unsafe = celebrate.comment_body(
            "Merged — thank you @{author}.",
            "alice",
            "ship it",
            "https://example.test/ship/ship-it.gif",
            note="nsfw party in Discord",
        )
        self.assertNotIn("nsfw", unsafe)
        self.assertEqual(celebrate.clean_note(""), "")
        self.assertEqual(
            celebrate.clean_note("Join us\n\non Discord."),
            "Join us on Discord.",
        )

    def test_custom_gifs_are_https_images(self) -> None:
        celebrate = _load()
        urls = celebrate.parse_custom_gifs(
            "https://example.test/a.gif, http://insecure.test/b.gif\n"
            "https://example.test/c.webp javascript:alert(1)\n"
            "https://example.test/nsfw.gif"
        )
        self.assertEqual(urls, ["https://example.test/a.gif", "https://example.test/c.webp"])
        self.assertEqual(
            celebrate.pick_custom_gif(
                ["https://example.test/a.gif", "https://example.test/c.webp"],
                "12",
            ),
            celebrate.pick_custom_gif(
                ["https://example.test/a.gif", "https://example.test/c.webp"],
                "12",
            ),
        )
        self.assertTrue(celebrate.gifs_path_ok(".github/merge-cheer"))
        self.assertFalse(celebrate.gifs_path_ok("../secrets"))
        self.assertEqual(celebrate.list_repo_gif_urls("", "org/repo", ".github/merge-cheer"), [])
        celebrate._http_json = lambda *_a, **_k: [  # type: ignore[method-assign]
            {
                "type": "file",
                "name": "ship.gif",
                "download_url": "https://raw.githubusercontent.com/org/repo/main/.github/merge-cheer/ship.gif",
            },
            {"type": "file", "name": "readme.md", "download_url": "https://example.test/readme.md"},
            {"type": "dir", "name": "nested"},
        ]
        self.assertEqual(
            celebrate.list_repo_gif_urls("token", "org/repo", ".github/merge-cheer", "main"),
            [
                "https://raw.githubusercontent.com/org/repo/main/.github/merge-cheer/ship.gif"
            ],
        )

    def test_comment_tags_the_author_for_a_notification(self) -> None:
        celebrate = _load()
        from_placeholder = celebrate.comment_body(
            "Login help still needs a pass — thanks {author}.",
            "alice",
            "ship it",
            "https://example.test/ship/ship-it.gif",
        )
        self.assertIn("thanks @alice.", from_placeholder)
        self.assertNotIn("thanks alice.", from_placeholder)
        from_name = celebrate.comment_body(
            "Cheers to YauhenBichel for keeping model cheers.",
            "YauhenBichel",
            "celebration",
            "https://example.test/celebration.gif",
        )
        self.assertIn("@YauhenBichel", from_name)
        self.assertNotIn("to YauhenBichel ", from_name)
        missing = celebrate.comment_body(
            "Shipped the login help.",
            "alice",
            "ship it",
            "https://example.test/ship/ship-it.gif",
        )
        self.assertIn("@alice", missing)

    def test_comment_welcomes_a_first_timer(self) -> None:
        celebrate = _load()
        body = celebrate.comment_body(
            "Merged — thank you @{author}.",
            "alice",
            "welcome",
            "https://example.test/welcome/high-five.gif",
            association="FIRST_TIME_CONTRIBUTOR",
        )
        self.assertIn("@alice", body)
        self.assertIn("First contribution — welcome.", body)
        again = celebrate.comment_body(
            "First contribution — welcome.\nMerged — thank you @{author}.",
            "alice",
            "welcome",
            "https://example.test/welcome/high-five.gif",
            association="FIRST_TIMER",
        )
        self.assertEqual(again.count("First contribution — welcome."), 1)
        ja = celebrate.comment_body(
            "マージしました — ありがとう @{author}。",
            "alice",
            "welcome",
            "https://example.test/welcome/high-five.gif",
            association="FIRST_TIME_CONTRIBUTOR",
            locale="ja",
        )
        self.assertIn("初めてのコントリビューション — ようこそ。", ja)
        self.assertNotIn("First contribution — welcome.", ja)
        self.assertEqual(
            celebrate.first_timer_line("zz"),
            "First contribution — welcome.",
        )
        for code in celebrate.LOCALES:
            self.assertIn(code, celebrate.FIRST_TIMER_LINES)
        self.assertEqual(
            celebrate.first_timer_line("es"),
            "Primera contribución — te damos la bienvenida.",
        )
        self.assertEqual(
            celebrate.first_timer_line("pt"),
            "Primeira contribuição — damos as boas-vindas.",
        )
        self.assertEqual(
            celebrate.first_timer_line("it"),
            "Prima contribuzione — ti diamo il benvenuto.",
        )
        self.assertNotIn("bienvenido", celebrate.first_timer_line("es"))
        self.assertNotIn("bem-vindo", celebrate.first_timer_line("pt"))
        self.assertNotIn("— benvenuto.", celebrate.first_timer_line("it"))

    def test_action_never_checkouts_the_pull_request(self) -> None:
        text = ACTION.read_text(encoding="utf-8")
        script = (ROOT / "src" / "celebrate.py").read_text(encoding="utf-8")
        security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertNotIn("actions/checkout", text)
        self.assertIn("PR_TITLE: ${{ github.event.pull_request.title }}", text)
        self.assertIn("PR_BODY: ${{ github.event.pull_request.body }}", text)
        self.assertIn("PR_LABELS:", text)
        self.assertIn("TOPIC: ${{ inputs.topic }}", text)
        self.assertIn("LOCALE: ${{ inputs.locale }}", text)
        self.assertIn("CUSTOM_GIFS: ${{ inputs.gifs }}", text)
        self.assertIn("GIFS_PATH: ${{ inputs.gifs-path }}", text)
        self.assertIn("NOTE: ${{ inputs.note }}", text)
        self.assertNotIn(
            "${{ github.event.pull_request.title }}\n      run:",
            text,
        )
        self.assertNotIn("subprocess", script)
        self.assertNotIn("checkout", script)
        self.assertNotIn("git clone", script)
        self.assertIn("security/advisories/new", security)
        self.assertIn("private", security.lower())
        self.assertNotIn(
            "Open a **public** GitHub issue on this repo.",
            security,
        )

    def test_action_documents_every_group(self) -> None:
        celebrate = _load()
        text = ACTION.read_text(encoding="utf-8")
        self.assertIn("topic:", text)
        self.assertIn("random theme", text)
        self.assertIn("title (default) picks from the PR title", text)
        self.assertIn('default: "title"', text)
        for group in celebrate.GROUPS:
            self.assertIn(group, text)

    def test_contributing_lists_every_group(self) -> None:
        celebrate = _load()
        text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertNotIn("issues/1", text)
        self.assertNotIn("issues/4", text)
        self.assertIn("open an issue", text)
        self.assertIn("private vulnerability reporting", text)
        for group in celebrate.GROUPS:
            self.assertIn(f"`{group}`", text)

    def test_action_uses_the_stdlib_script(self) -> None:
        text = ACTION.read_text(encoding="utf-8")
        self.assertIn("src/celebrate.py", text)
        self.assertNotIn("github-script", text)

    def test_readme_is_the_live_demo(self) -> None:
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("## Live demo", text)
        self.assertIn("gifs/ship/ship-it.gif", text)
        self.assertIn("gifs/party/confetti.gif", text)
        self.assertIn("gifs/space/planet.gif", text)
        self.assertIn("gifs/magic/wand.gif", text)
        self.assertIn("gifs/coffee/mug.gif", text)
        self.assertIn("gifs/robot/wave.gif", text)
        self.assertIn("gifs/comic/burst.gif", text)
        self.assertIn("gifs/sunny/sun.gif", text)
        self.assertIn("gifs/game/levelup.gif", text)
        self.assertIn("gifs/sticker/star.gif", text)
        self.assertIn("gifs/yeah/pump.gif", text)
        self.assertIn("gifs/devops/loop.gif", text)
        self.assertIn("gifs/python/snake.gif", text)
        self.assertIn("gifs/golang/gopher.gif", text)
        # A still linked to the site demo, not an MP4 in an image position:
        # markdown turns ![...]() into <img>, which never plays a video, and
        # GitHub strips <video> outright. See tests/test_readme_images.py.
        self.assertIn(
            "[![Merge Cheer demo](docs/merge-cheer-demo-poster.png)]"
            "(https://yauhenbichel.github.io/merge-cheer/#demo)",
            text,
        )
        self.assertIn("**What.**", text)
        self.assertIn("**Why.**", text)
        self.assertIn("**Where.**", text)
        self.assertIn("**How.**", text)
        self.assertIn("`locale`", text)
        self.assertIn("reviewers", text)
        self.assertIn("closed or change-requested MR", text)
        self.assertIn("declined or change-requested PR", text)
        self.assertIn("Catalog row is not live", text)
        self.assertIn("Docker Hub pipe is not public", text)
        self.assertNotIn("No merge comment exists yet", text)
        self.assertIn("MoleCare and this account", text)
        self.assertIn(".github/workflows/celebrate.yml", text)
        dogfood = (ROOT / ".github" / "workflows" / "celebrate.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("uses: ./", dogfood)
        self.assertIn("First-time authors get a welcome line.", dogfood)
        self.assertIn("model: gpt-4o-mini", dogfood)
        self.assertIn("secrets.OPENAI_API_KEY", dogfood)
        self.assertIn("github.event.repository.default_branch", dogfood)
        self.assertNotIn("pull_request.head", dogfood)

    def test_pages_site_is_public_and_searchable(self) -> None:
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("<title>Merge Cheer", html)
        self.assertIn("GIF on merge", html)
        self.assertIn("What happens on merge", html)
        self.assertIn("Merged — thank you @alice", html)
        self.assertIn("Landed the README", html)
        self.assertIn("Landed the README", readme)
        self.assertIn("random theme", html)
        self.assertIn("random theme", readme)
        self.assertIn("topic: title", readme)
        self.assertIn("First contribution — welcome.", html)
        self.assertIn("First contribution — welcome.", readme)
        self.assertIn("topic: auto", html)
        self.assertIn("topic: comic", html)
        self.assertIn("YauhenBichel/merge-cheer@v1.10.0", html)
        self.assertIn("releases/tag/v1.10.0", html)
        self.assertIn("no-cheer", html)
        self.assertIn("Reviewers are thanked on merge", html)
        self.assertIn("closed without merge, or changes requested when the job can see that request", html)
        self.assertIn("closed or change-requested MR", html)
        self.assertIn("declined or change-requested PR", html)
        self.assertIn("Catalog row is not live", html)
        self.assertIn("Docker Hub pipe is not public", html)
        self.assertIn("MoleCare and this account", html)
        self.assertIn("build:</code> maps to tests", html)
        self.assertNotIn("pinned to <code>@v1.6.0</code>.", html)
        self.assertIn("locale", html)
        self.assertIn("model-api-key", html)
        self.assertIn("merge-cheer-demo.mp4", html)
        self.assertIn("merge-cheer-demo-poster.png", html)
        self.assertIn("id=\"demo\"", html)
        self.assertIn("<strong>What.</strong>", html)
        self.assertIn("<strong>Why.</strong>", html)
        self.assertIn("<strong>Where.</strong>", html)
        self.assertIn("<strong>How.</strong>", html)
        self.assertIn("<video", html)
        self.assertIn("gifs/comic/pop.gif", html)
        self.assertIn("gifs/sunny/sun.gif", html)
        self.assertIn("gifs/game/levelup.gif", html)
        self.assertIn("gifs/sticker/star.gif", html)
        self.assertIn("gifs/devops/loop.gif", html)
        self.assertIn("gifs/python/snake.gif", html)
        self.assertIn("gifs/frontend/browser.gif", html)
        self.assertIn("gifs/golang/gopher.gif", html)
        self.assertIn("min(560px, 100%)", html)
        self.assertIn("minmax(21rem, 1fr)", html)
        self.assertIn("topic: python", html)
        self.assertIn("cp docs/merge-cheer-demo.mp4 _site/merge-cheer-demo.mp4", pages)
        self.assertTrue((ROOT / "docs" / "merge-cheer-demo.mp4").is_file())
        self.assertTrue((ROOT / "docs" / "merge-cheer-demo-poster.png").is_file())
        self.assertIn("MoleCare/molecare-mcp", html)
        self.assertIn("YauhenBichel/py-harness", html)
        self.assertIn("YauhenBichel/readme-contributors", html)
        self.assertNotIn("/Users/", html)
        self.assertNotIn("DevBox/", html)
        self.assertIn("marketplace/actions/merge-cheer", html)
        self.assertIn("marketplace/actions/merge-cheer", readme)
        self.assertNotIn("<script", html)
        self.assertIn("https://yauhenbichel.github.io/merge-cheer/", readme)
        self.assertIn("GitLab", html)
        self.assertIn("Bitbucket", html)
        self.assertIn("MARKETPLACES.md", html)
        self.assertIn("examples/gitlab-ci.yml", readme)
        self.assertIn("examples/bitbucket-pipelines.yml", readme)
        self.assertIn("### GitHub", readme)
        self.assertIn("### GitLab", readme)
        self.assertIn("### Bitbucket", readme)
        self.assertIn("GITLAB_TOKEN", html)
        self.assertIn("BITBUCKET_ACCESS_TOKEN", html)
        self.assertIn("id=\"gitlab\"", html)
        self.assertIn("id=\"bitbucket\"", html)
        self.assertIn("id=\"model\"", html)
        self.assertIn("id=\"ai\"", html)
        self.assertIn("id=\"cases\"", html)
        self.assertIn("does not post another GIF", html)
        self.assertIn("does not block the merge cheer", html)
        self.assertIn("does not block the merge cheer", readme)
        self.assertNotIn("A second pipeline can post again", html)
        self.assertIn("8 public repositories", html)
        self.assertIn("8 public repositories", readme)
        self.assertIn("is a random theme", html)
        self.assertIn("is a random theme", readme)
        self.assertIn("Zero-config is still", html)
        self.assertIn("Zero-config is still", readme)
        self.assertIn("merge-cheer-ai-demo.mp4", html)
        self.assertIn("merge-cheer-ai-demo.mp4", pages)
        self.assertIn("merge-cheer-ai-real.png", html)
        self.assertIn("merge-cheer-ai-real.png", pages)
        self.assertIn("The model writes one short line", html)
        self.assertIn("The model writes one short line", readme)
        self.assertTrue((ROOT / "docs" / "merge-cheer-ai-demo.mp4").is_file())
        self.assertTrue((ROOT / "docs" / "merge-cheer-ai-demo-poster.png").is_file())
        self.assertTrue((ROOT / "docs" / "merge-cheer-ai-demo.gif").is_file())
        self.assertTrue((ROOT / "docs" / "merge-cheer-ai-real.png").is_file())
        self.assertIn("id=\"credits\"", html)
        self.assertIn("Keep credits low", html)
        self.assertIn("Keep credits low", readme)
        self.assertIn("examples/celebrate-openai.yml", html)
        self.assertIn("examples/celebrate-openai.yml", readme)
        self.assertIn("examples/celebrate-custom.yml", html)
        self.assertIn("examples/celebrate-custom.yml", readme)
        self.assertIn("gifs-path", html)
        self.assertIn("gifs-path", readme)
        self.assertIn("Come hang out on Discord", html)
        self.assertIn("Come hang out on Discord", readme)
        self.assertIn("examples/celebrate-more-openai.yml", html)
        self.assertIn("examples/celebrate-more-openai.yml", readme)
        self.assertIn("OPENAI_API_KEY", html)
        self.assertNotIn("e183fbc7b8e395506e627ff60600577dfb5f8f45", html)
        self.assertNotIn("e183fbc7b8e395506e627ff60600577dfb5f8f45", readme)
        self.assertIn("model: message=", html)
        self.assertIn("actions/deploy-pages", pages)
        self.assertIn("cp -R gifs _site/gifs", pages)
        medium = (ROOT / "docs" / "medium-merge-cheer.md").read_text(encoding="utf-8")
        self.assertIn("https://yauhenbichel.github.io/merge-cheer/", medium)
        self.assertIn(
            "https://yauhenbichel.github.io/merge-cheer/merge-cheer-demo.mp4",
            medium,
        )
        self.assertIn(
            "https://yauhenbichel.github.io/merge-cheer/merge-cheer-demo-poster.png",
            medium,
        )
        self.assertIn(
            "https://yauhenbichel.github.io/merge-cheer/gifs/comic/pop.gif",
            medium,
        )
        self.assertIn("YauhenBichel/merge-cheer@v1.10.0", medium)
        self.assertIn("random theme", medium)
        self.assertIn("marketplace/actions/merge-cheer", medium)
        self.assertNotIn("/Users/", medium)
        self.assertNotIn("DevBox/", medium)

    def test_release_workflow_is_reviewed_not_automatic(self) -> None:
        text = (ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("environment: marketplace", text)
        self.assertIn("needs: test", text)
        self.assertIn("contents: write", text)
        self.assertIn("python3 -m unittest discover -s tests -q", text)
        self.assertIn("gh release create", text)
        self.assertIn("ref: ${{ inputs.version }}", text)
        self.assertNotIn("pull_request_target", text)
        self.assertNotIn("pull_request.head", text)
        self.assertNotIn("git tag -f", text)
        self.assertNotIn("--force", text)
        on_block = text.split("permissions:", 1)[0]
        self.assertNotIn("\n  push:", on_block)
        self.assertNotIn("tags:", on_block)
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped.startswith("uses:"):
                continue
            pin = stripped.split("@", 1)[-1].split()[0]
            self.assertRegex(pin, r"^[0-9a-f]{40}$", stripped)
        notes = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("environment: marketplace", notes)
        self.assertIn("Required reviewers", notes)
        self.assertIn("releases/edit/", notes)
        self.assertIn("RELEASE.md", readme)
        self.assertNotIn("/Users/", notes)
        self.assertNotIn("DevBox/", notes)
        self.assertIn("marketplace/actions/merge-cheer", notes)
        self.assertIn("marketplace=true", notes)
        self.assertIn("docs/marketplace.png", notes)
        self.assertIn("Settings → Actions", notes)
        self.assertIn("Publish this Action to the GitHub Marketplace", notes)
        shot = ROOT / "docs" / "marketplace.png"
        self.assertTrue(shot.is_file())
        self.assertLess(shot.stat().st_size, 500 * 1024)

    def test_contributors_wall_writes_straight_to_main(self) -> None:
        """The wall is readme-contributors' reusable workflow, landing on main.

        It used to be a copied job that opened a docs/contributors pull request
        and merged it: a bot PR in the history for every refresh, and a
        dependency on Actions being allowed to create pull requests. The reusable
        wall commits straight to main after each merge, through the write deploy
        key stored as CONTRIBUTORS_DEPLOY_KEY, and handles the missing-path
        `git add` the old copy had to guard against itself.
        """
        text = (ROOT / ".github" / "workflows" / "contributors.yml").read_text(
            encoding="utf-8"
        )
        self.assertRegex(
            text,
            r"uses: YauhenBichel/readme-contributors/\.github/workflows/wall\.yml@[0-9a-f]{40}",
            "pin the reusable wall by commit",
        )
        self.assertIn("secrets: inherit", text)  # OPENAI_API_KEY and the deploy key
        self.assertIn("format: html", text)
        self.assertIn("caption: auto", text)
        self.assertIn("model: gpt-4o-mini", text)
        self.assertIn("branches: [main]", text)
        # A wall drawn on a pull request branch is stale by the time it merges.
        self.assertIsNone(re.search(r"^\s*pull_request(_target)?:", text, re.M))
        # The header comment tells the history, so only commands are checked.
        commands = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertNotIn("gh pr create", commands)
        self.assertNotIn("docs/contributors", commands)

    def test_bundled_gif_names_match_the_repo(self) -> None:
        celebrate = _load()
        for group, names in celebrate.BUNDLED_GIFS.items():
            on_disk = {path.name for path in (GIFS / group).glob("*.gif")}
            self.assertEqual(set(names), on_disk, group)
        self.assertEqual(set(celebrate.BUNDLED_GIFS), set(celebrate.GROUPS))

    def test_gif_names_work_without_a_local_tree(self) -> None:
        celebrate = _load()
        names = celebrate.group_gif_names(ROOT / "does-not-exist", "python")
        self.assertIn("snake.gif", names)

    def test_detect_host(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "BITBUCKET_REPO_FULL_NAME",
            )
        }
        try:
            os.environ["GITHUB_ACTIONS"] = "true"
            self.assertEqual(celebrate.detect_host(), "github")
            del os.environ["GITHUB_ACTIONS"]
            os.environ["GITLAB_CI"] = "true"
            self.assertEqual(celebrate.detect_host(), "gitlab")
            del os.environ["GITLAB_CI"]
            os.environ["BITBUCKET_COMMIT"] = "abc"
            self.assertEqual(celebrate.detect_host(), "bitbucket")
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.assertTrue(celebrate.is_bot_author("dependabot[bot]"))
        self.assertFalse(celebrate.is_bot_author("alice"))

    def test_gitlab_and_bitbucket_adapters_are_shipped(self) -> None:
        component = (ROOT / "templates" / "merge-cheer.yml").read_text(encoding="utf-8")
        gitlab_ci = (ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8")
        pipe = (ROOT / "pipe.yml").read_text(encoding="utf-8")
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        markets = (ROOT / "MARKETPLACES.md").read_text(encoding="utf-8")
        example_gl = (ROOT / "examples" / "gitlab-ci.yml").read_text(encoding="utf-8")
        example_bb = (ROOT / "examples" / "bitbucket-pipelines.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("spec:", component)
        self.assertIn("inputs:", component)
        self.assertIn("celebrate.py", component)
        self.assertIn("release:", gitlab_ci)
        self.assertIn("python3 -m unittest discover -s tests -q", gitlab_ci)
        self.assertIn("eugenebichel/merge-cheer:1.10.0", pipe)
        self.assertIn("ACTION_REF: v1.10.0", example_gl)
        self.assertIn("ACTION_REF=v1.10.0", example_bb)
        more = (ROOT / "examples" / "celebrate-more.yml").read_text(encoding="utf-8")
        merge = (ROOT / "examples" / "celebrate-merge.yml").read_text(encoding="utf-8")
        custom = (ROOT / "examples" / "celebrate-custom.yml").read_text(encoding="utf-8")
        self.assertIn("YauhenBichel/merge-cheer@v1.10.0", more)
        self.assertIn("YauhenBichel/merge-cheer@v1.10.0", merge)
        self.assertIn("gifs-path: .github/merge-cheer", custom)
        self.assertIn("note:", custom)
        self.assertIn("discord.gg", custom)
        self.assertNotIn("@v1.5.0", more)
        self.assertNotIn("@v1\n", merge)
        self.assertIn("BITBUCKET_ACCESS_TOKEN", pipe)
        self.assertIn("src/celebrate.py", dockerfile)
        self.assertIn("CI/CD Catalog", markets)
        self.assertIn("official-pipes", markets)
        self.assertNotIn("/Users/", markets)
        self.assertNotIn("DevBox/", markets)
        self.assertIn("celebrate.py", example_gl)
        self.assertIn("BITBUCKET_ACCESS_TOKEN", example_bb)
        self.assertIn("GITLAB_TOKEN", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_should_skip_detects_skip_markers(self) -> None:
        celebrate = _load()
        self.assertTrue(celebrate.should_skip("no-cheer: bump lockfile"))
        self.assertTrue(celebrate.should_skip("[skip cheer] fix login"))
        self.assertTrue(celebrate.should_skip("[SKIP CHEER] fix login"))
        self.assertTrue(celebrate.should_skip("chore: bump deps (no-cheer)"))
        self.assertFalse(celebrate.should_skip("fix: login"))
        self.assertFalse(celebrate.should_skip("feat: add login"))
        self.assertFalse(celebrate.should_skip(""))
        self.assertTrue(celebrate.should_skip("fix: login", "no-cheer"))
        self.assertTrue(celebrate.should_skip("fix: login", "docs, skip-cheer"))
        self.assertFalse(celebrate.should_skip("fix: login", "docs, ready"))

    def test_title_maps_typo_style_lint_without_stealing_feat(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.pick_from_title("typo: comment"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("style: imports"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("lint: unused"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("format: black"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore: bump lockfile"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore bump lockfile"), "cleanup")
        self.assertEqual(celebrate.pick_from_title("chore: coffee"), "coffee")
        self.assertEqual(celebrate.pick_from_title("feat: typo in copy"), "ship")
        self.assertEqual(
            celebrate.pick_from_title("chore: bump", "", "Please lint the extras."),
            "cleanup",
        )
        self.assertEqual(
            celebrate.resolve_group(
                "chore: bump", "title", body="Please format the extras."
            ),
            "cleanup",
        )
        self.assertEqual(celebrate.resolve_group("chore: bump lockfile", "title"), "cleanup")
        self.assertEqual(celebrate.resolve_group("choreography notes", "title"), "celebration")

    def test_coauthors_and_authors_placeholder(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate.parse_coauthors(
                "Thanks\n\nCo-authored-by: Bob <123+bob@users.noreply.github.com>\n"
                "Co-authored-by: dependabot[bot] <bot@users.noreply.github.com>\n"
            ),
            ["bob"],
        )
        self.assertEqual(
            celebrate.format_authors(["alice", "bob", "cara"]),
            "@alice, @bob, and @cara",
        )
        self.assertEqual(
            celebrate.collect_authors(
                "alice",
                "Co-authored-by: Bob <bob@users.noreply.github.com>",
            ),
            ["alice", "bob"],
        )
        body = celebrate.comment_body(
            "Merged — thank you @{author}.",
            "alice",
            "ship it",
            "https://example.test/ship.gif",
            "@alice and @bob",
        )
        self.assertIn("@alice and @bob", body)
        self.assertIn("<!-- merge-cheer:merge -->", body)

    def test_reviewers_join_the_author_list(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate.collect_authors(
                "alice",
                extras=["bob", "alice", "dependabot[bot]"],
            ),
            ["alice", "bob"],
        )
        celebrate._http_json = lambda *_a, **_k: [  # type: ignore[method-assign]
            {"user": {"login": "cara", "type": "User"}},
            {"user": {"login": "github-actions[bot]", "type": "Bot"}},
            {"user": {"login": "cara", "type": "User"}},
            {"user": {"login": "dan", "type": "User"}},
        ]
        self.assertEqual(
            celebrate.list_pr_reviewers("token", "org/repo", "12"),
            ["cara", "dan"],
        )
        self.assertEqual(celebrate.list_pr_reviewers("", "org/repo", "12"), [])

    def test_list_pr_files_keeps_names_and_skips_errors(self) -> None:
        celebrate = _load()
        seen: list[str] = []

        def fake_files(url, _token, method="GET", payload=None, headers=None):
            seen.append(url)
            return [
                {"filename": "README.md", "patch": "@@ stolen"},
                {"filename": "src/client.py"},
                {"patch": "no name"},
                {"filename": "README.md"},
            ]

        celebrate._http_json = fake_files  # type: ignore[method-assign]
        self.assertEqual(
            celebrate.list_pr_files("token", "org/repo", "12"),
            ["README.md", "src/client.py"],
        )
        self.assertTrue(any("/pulls/12/files" in url for url in seen))
        self.assertEqual(celebrate.list_pr_files("", "org/repo", "12"), [])

        def boom(*_a, **_k):
            raise OSError("fixture")

        celebrate._http_json = boom  # type: ignore[method-assign]
        self.assertEqual(celebrate.list_pr_files("token", "org/repo", "12"), [])

    def test_main_thanks_reviewers_only_on_merge(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "REVIEW_AUTHOR",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login"
            os.environ["GITHUB_REPOSITORY"] = "org/repo"
            os.environ["GITHUB_TOKEN"] = "token"
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_reviewers = lambda *_a, **_k: ["bob"]  # type: ignore[method-assign]

            os.environ["REVIEW_STATE"] = "changes_requested"
            os.environ["REVIEW_AUTHOR"] = "bob"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("A bit more on the login — you've got this @alice.", buf.getvalue())
            self.assertNotIn("@bob", buf.getvalue())

            os.environ.pop("REVIEW_STATE", None)
            os.environ.pop("REVIEW_AUTHOR", None)
            os.environ["PR_MERGED"] = "true"
            os.environ["EVENT_NAME"] = "pull_request_target"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("Landed the login — thank you @alice and @bob.", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_event_facts_use_only_what_github_sent(self) -> None:
        celebrate = _load()
        long_review = "Please   cover\nthe empty password case. " * 20
        facts = celebrate.event_facts(
            "changes", long_review, "40", "12", "3", "carol", "alice"
        )
        self.assertEqual(set(facts), {"review"})
        self.assertLessEqual(len(facts["review"]), celebrate.REVIEW_MAX)
        self.assertTrue(facts["review"].startswith("Please cover the empty"))
        self.assertEqual(celebrate.event_facts("changes", "   "), {})

        facts = celebrate.event_facts(
            "merge", "ignored on merge", "40", "", "3", "carol", "alice"
        )
        self.assertEqual(
            facts,
            {"size": {"additions": 40, "changed_files": 3}, "merged_by": "carol"},
        )
        self.assertEqual(
            celebrate.event_facts("merge", additions="lots", merged_by="ALICE", author="alice"),
            {},
        )
        self.assertEqual(
            celebrate.event_facts("merge", merged_by="dependabot[bot]", author="alice"),
            {},
        )
        self.assertEqual(celebrate.event_facts("closed", "x", "1", "1", "1", "carol"), {})
        self.assertEqual(celebrate.size_hint({"size": {"changed_files": 3}}), "3 files")
        self.assertEqual(celebrate.size_hint({"size": {"changed_files": 1}}), "")
        self.assertEqual(celebrate.size_hint({}), "")
        self.assertEqual(celebrate.size_hint(None), "")
        self.assertEqual(
            celebrate.people_to_credit("merge", "alice", "", "", ["bob"], "carol"),
            ["alice", "bob", "carol"],
        )
        self.assertEqual(
            celebrate.people_to_credit("changes", "alice", "", "", ["bob"], "carol"),
            ["alice"],
        )

    def test_main_uses_github_event_facts_without_a_model(self) -> None:
        celebrate = _load()
        keys = (
            "PR_TITLE", "PR_BODY", "PR_LABELS", "DRY_RUN", "PR_AUTHOR",
            "PR_NUMBER", "EVENT_NAME", "PR_MERGED", "REVIEW_STATE",
            "REVIEW_AUTHOR", "REVIEW_BODY", "PR_ADDITIONS", "PR_DELETIONS",
            "PR_CHANGED_FILES", "PR_MERGED_BY", "GITHUB_OUTPUT",
            "GITHUB_REPOSITORY", "GITHUB_TOKEN", "MODEL", "MODEL_API_KEY",
            "MODEL_BASE_URL", "LOCALE",
        )
        saved = {key: os.environ.pop(key, None) for key in keys}
        try:
            os.environ.update(
                {
                    "DRY_RUN": "1",
                    "PR_AUTHOR": "alice",
                    "PR_NUMBER": "7",
                    "PR_TITLE": "fix: login form",
                    "GITHUB_REPOSITORY": "org/repo",
                    "GITHUB_TOKEN": "fixture",
                    "PR_MERGED": "true",
                    "EVENT_NAME": "pull_request_target",
                    "PR_ADDITIONS": "40",
                    "PR_DELETIONS": "12",
                    "PR_CHANGED_FILES": "3",
                    "PR_MERGED_BY": "carol",
                }
            )
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_reviewers = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_files = lambda *_a, **_k: []  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(io.StringIO()):
                self.assertEqual(celebrate.main(), 0)
            self.assertIn(
                "Landed the login form (3 files) — thank you @alice and @carol.",
                buf.getvalue(),
            )

            # The author merging their own pull request is not thanked twice.
            os.environ["PR_MERGED_BY"] = "Alice"
            os.environ["PR_CHANGED_FILES"] = "1"
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(io.StringIO()):
                celebrate.main()
            self.assertIn("Landed the login form — thank you @alice.", buf.getvalue())

            # A changes request never mentions the person who merged.
            for key in ("PR_MERGED", "EVENT_NAME"):
                os.environ.pop(key)
            os.environ.update(
                {
                    "REVIEW_STATE": "changes_requested",
                    "REVIEW_AUTHOR": "bob",
                    "REVIEW_BODY": "Please cover the empty password case.",
                    "PR_MERGED_BY": "carol",
                }
            )
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(io.StringIO()):
                celebrate.main()
            out = buf.getvalue()
            self.assertIn("A bit more on the login form — you've got this @alice.", out)
            self.assertNotIn("@carol", out)
            self.assertNotIn("@bob", out)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_model_prompt_carries_github_event_facts(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in ("MODEL", "MODEL_API_KEY", "MODEL_BASE_URL", "GITHUB_TOKEN")
        }
        try:
            os.environ["MODEL_API_KEY"] = "sk-test"
            os.environ["MODEL"] = "gpt-4o-mini"
            seen: list[dict] = []
            reply = {"text": ""}

            def fake(_url, _token, method="GET", payload=None, headers=None):
                seen.append(payload or {})
                return {
                    "choices": [
                        {"message": {"content": json.dumps({"message": reply["text"]})}}
                    ]
                }

            celebrate._http_json = fake  # type: ignore[method-assign]
            facts = celebrate.event_facts(
                "changes", review_body="Please cover the empty password case."
            )
            reply["text"] = "One more pass on the empty password case — you have this @{author}."
            with redirect_stderr(io.StringIO()):
                got = celebrate.ask_model(
                    "changes", "fix: login form", "", "alice", "@alice", [], facts
                )
            # The review names the work, so a line about it is specific.
            self.assertEqual(got, reply["text"])
            user = json.loads(seen[-1]["messages"][1]["content"])
            self.assertEqual(user["review"], "Please cover the empty password case.")
            self.assertNotIn("merged_by", user)
            self.assertIn("do not quote it", seen[-1]["messages"][0]["content"])

            facts = celebrate.event_facts(
                "merge", additions="40", deletions="12", changed_files="3",
                merged_by="carol", author="alice",
            )
            reply["text"] = "The login form landed in 3 files — thank you {authors}."
            with redirect_stderr(io.StringIO()):
                got = celebrate.ask_model(
                    "merge", "fix: login form", "", "alice", "@alice and @carol",
                    [], facts,
                )
            self.assertEqual(got, reply["text"])
            user = json.loads(seen[-1]["messages"][1]["content"])
            self.assertEqual(
                user["size"], {"additions": 40, "deletions": 12, "changed_files": 3}
            )
            self.assertEqual(user["merged_by"], "carol")
            self.assertNotIn("review", user)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_already_cheered_finds_the_marker(self) -> None:
        celebrate = _load()
        legacy = [{"body": "<!-- merge-cheer -->\nMerged — thank you @alice.\n"}]
        changes = [{"body": "<!-- merge-cheer:changes -->\nA bit more work — you have this @alice.\n"}]
        closed = [{"body": "<!-- merge-cheer:closed -->\nClosed — thank you for the work @alice.\n"}]
        merge = [{"body": "<!-- merge-cheer:merge -->\nMerged — thank you @alice.\n"}]
        self.assertTrue(celebrate.already_cheered(legacy))
        self.assertTrue(celebrate.already_cheered(legacy, "merge"))
        self.assertFalse(celebrate.already_cheered(legacy, "changes"))
        self.assertFalse(celebrate.already_cheered(legacy, "closed"))
        self.assertTrue(celebrate.already_cheered(merge, "merge"))
        self.assertFalse(celebrate.already_cheered(merge, "changes"))
        self.assertTrue(celebrate.already_cheered(changes, "changes"))
        self.assertFalse(celebrate.already_cheered(changes, "merge"))
        self.assertTrue(celebrate.already_cheered(closed, "closed"))
        self.assertFalse(celebrate.already_cheered(closed, "merge"))
        self.assertFalse(celebrate.already_cheered([{"body": "nice work"}]))
        self.assertFalse(celebrate.already_cheered([]))
        self.assertEqual(
            celebrate.cheer_marker("changes"),
            "<!-- merge-cheer:changes -->",
        )
        self.assertIn(
            "<!-- merge-cheer:changes -->",
            celebrate.comment_body(
                "A bit more work — you have this @{author}.",
                "alice",
                "yeah",
                "https://example.test/yeah/pump.gif",
                moment="changes",
            ),
        )

    def test_model_accepts_allowed_group_and_rejects_junk(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate._parse_model_payload(
                '{"group": "ship", "message": "Thanks {author}."}'
            ),
            "Thanks {author}.",
        )
        self.assertEqual(
            celebrate._parse_model_payload(
                '{"message": "README now names the people — thanks {authors}."}'
            ),
            "README now names the people — thanks {authors}.",
        )
        self.assertTrue(celebrate.is_grated("Thanks {author}."))
        self.assertFalse(celebrate.is_grated("nsfw party"))
        saved = {
            key: os.environ.pop(key, None)
            for key in ("MODEL", "MODEL_API_KEY", "MODEL_BASE_URL", "GITHUB_TOKEN")
        }
        try:
            os.environ["MODEL_API_KEY"] = "sk-test"
            os.environ["MODEL"] = "gpt-4o-mini"
            seen: list[dict] = []

            def fake_ok(_url, _token, method="GET", payload=None, headers=None):
                seen.append(payload or {})
                return {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"message": '
                                    '"README now names the people — thanks {authors}."}'
                                )
                            }
                        }
                    ]
                }

            celebrate._http_json = fake_ok  # type: ignore[method-assign]
            self.assertEqual(
                celebrate.ask_model(
                    "merge",
                    "docs: readme",
                    "x" * 400,
                    "alice",
                    "@alice",
                ),
                "README now names the people — thanks {authors}.",
            )
            self.assertEqual(seen[0]["max_tokens"], 60)
            self.assertNotIn("Allowed groups", seen[0]["messages"][0]["content"])
            user = json.loads(seen[0]["messages"][1]["content"])
            self.assertEqual(len(user["body"]), 200)
            self.assertEqual(user["files"], [])
            self.assertIn("file names we sent", seen[0]["messages"][0]["content"])
            self.assertEqual(
                celebrate.ask_model(
                    "merge",
                    "Improve setup",
                    "",
                    "alice",
                    "@alice",
                    ["README.md"],
                ),
                "README now names the people — thanks {authors}.",
            )
            self.assertEqual(
                json.loads(seen[1]["messages"][1]["content"])["files"],
                ["README.md"],
            )

            def fake_generic(_url, _token, method="GET", payload=None, headers=None):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": '{"group": "docs", "message": "Thanks {authors}."}'
                            }
                        }
                    ]
                }

            celebrate._http_json = fake_generic  # type: ignore[method-assign]
            self.assertIsNone(
                celebrate.ask_model("merge", "docs: readme", "", "alice", "@alice")
            )
            self.assertFalse(
                celebrate.cheer_is_specific("docs: readme", "Thanks {author}.")
            )
            self.assertTrue(
                celebrate.cheer_is_specific(
                    "docs: readme", "README now names the people — thanks {authors}."
                )
            )

            def fake_bad(_url, _token, method="GET", payload=None, headers=None):
                return {
                    "choices": [
                        {"message": {"content": '{"group": "docs", "message": "nsfw"}'}}
                    ]
                }

            celebrate._http_json = fake_bad  # type: ignore[method-assign]
            self.assertIsNone(
                celebrate.ask_model("merge", "docs: readme", "", "alice", "@alice")
            )

            def fake_unknown(_url, _token, method="GET", payload=None, headers=None):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": '{"group": "nope", "message": "Thanks."}'
                            }
                        }
                    ]
                }

            celebrate._http_json = fake_unknown  # type: ignore[method-assign]
            self.assertIsNone(
                celebrate.ask_model("merge", "docs: readme", "", "alice", "@alice")
            )
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_explicit_topic_is_not_overridden_by_defaults(self) -> None:
        celebrate = _load()
        self.assertTrue(celebrate.topic_is_default("merge", "title"))
        self.assertTrue(celebrate.topic_is_default("merge", ""))
        self.assertTrue(celebrate.topic_is_default("closed", "coffee"))
        self.assertFalse(celebrate.topic_is_default("merge", "ship"))
        self.assertFalse(celebrate.topic_is_default("merge", "auto"))
        self.assertTrue(
            celebrate.message_is_default("merge", "Merged — thank you @{author}.")
        )
        self.assertFalse(celebrate.message_is_default("merge", "Custom thanks"))

    def test_locale_picks_a_catalog_line_and_falls_back(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.normalize_locale("es-ES"), "es")
        self.assertEqual(celebrate.normalize_locale("it-IT"), "it")
        self.assertEqual(celebrate.normalize_locale("be-BY"), "be")
        self.assertEqual(celebrate.normalize_locale("uk-UA"), "uk")
        self.assertEqual(celebrate.normalize_locale("ja-JP"), "ja")
        self.assertEqual(celebrate.normalize_locale(""), "en")
        self.assertEqual(
            celebrate.localize_message(
                "merge", "Merged — thank you @{author}.", "es"
            ),
            "Fusionado — gracias @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "closed", "Closed — thank you for the work @{author}.", "uk"
            ),
            "Закрито — дякую за роботу @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "merge", "Merged — thank you @{author}.", "it"
            ),
            "Unito — grazie @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "changes",
                "A bit more work — you have this @{author}.",
                "it",
            ),
            "Ancora un po' di lavoro — ce la fai @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "merge", "Merged — thank you @{author}.", "be"
            ),
            "Змерджана — дзякуй @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "closed", "Closed — thank you for the work @{author}.", "be"
            ),
            "Закрыта — дзякуй за працу @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message(
                "merge", "Merged — thank you @{author}.", "ja"
            ),
            "マージしました — ありがとう @{author}。",
        )
        self.assertEqual(
            celebrate.localize_message(
                "changes",
                "A bit more work — you have this @{author}.",
                "ja",
            ),
            "もう少し作業を — いける @{author}。",
        )
        self.assertEqual(
            celebrate.localize_message(
                "merge", "Merged — thank you @{author}.", "zz"
            ),
            "Merged — thank you @{author}.",
        )
        self.assertEqual(
            celebrate.localize_message("merge", "Shipped. Thank you @{author}.", "es"),
            "Shipped. Thank you @{author}.",
        )

    def test_stdlib_line_names_a_title_word(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.title_hint("docs: readme pass"), "readme")
        self.assertEqual(celebrate.title_hint("fix: ci"), "")
        self.assertEqual(celebrate.title_hint("fix: nsfw"), "")
        self.assertEqual(
            celebrate.with_title_hint(
                "Merged — thank you @{author}.",
                "docs: readme",
                "en",
                "merge",
            ),
            "Landed the README — thank you @{author}.",
        )
        self.assertEqual(
            celebrate.with_title_hint(
                "A bit more work — you have this @{author}.",
                "fix: login",
                "en",
                "changes",
            ),
            "A bit more on the login — you've got this @{author}.",
        )
        self.assertEqual(
            celebrate.with_title_hint(
                "Fusionado — gracias @{author}.",
                "docs: readme",
                "es",
                "merge",
            ),
            "Fusionado README — gracias @{author}.",
        )
        self.assertEqual(
            celebrate.with_title_hint(
                "Shipped. Thank you @{author}.",
                "docs: readme",
                "en",
                "merge",
            ),
            "Shipped. Thank you @{author}.",
        )
        self.assertEqual(celebrate.file_hint(["README.md"]), "readme")
        self.assertEqual(
            celebrate.title_phrase("feat: add python client"),
            "python client",
        )
        self.assertEqual(
            celebrate.title_phrase("chore: pin readme-contributors to v1.9.2"),
            "pin readme-contributors",
        )
        self.assertEqual(
            celebrate.work_hint("feat: add python client", ["README.md"]),
            "README",
        )
        self.assertEqual(
            celebrate.with_title_hint(
                "Merged — thank you @{author}.",
                "feat: add python client",
                "en",
                "merge",
                ["README.md"],
            ),
            "Landed the README — thank you @{author}.",
        )
        self.assertTrue(
            celebrate.cheer_is_specific(
                "Improve setup",
                "README updates are looking good — thanks @alice.",
                ["README.md"],
            )
        )
        self.assertFalse(
            celebrate.cheer_is_specific(
                "Improve setup",
                "Great work everyone!",
                ["README.md"],
            )
        )
        self.assertEqual(celebrate.LOCALES["en"], celebrate.DEFAULT_MESSAGES)
        for code, pack in celebrate.LOCALES.items():
            self.assertEqual(set(pack), set(celebrate.DEFAULT_MESSAGES), code)

    def test_work_hint_prefers_a_clean_title_phrase(self) -> None:
        celebrate = _load()
        fixture = Path(__file__).parent / "fixtures" / "work_hints.json"
        for case in json.loads(fixture.read_text(encoding="utf-8")):
            with self.subTest(title=case["title"], files=case["files"]):
                self.assertEqual(
                    celebrate.work_hint(case["title"], case["files"]),
                    case["hint"],
                )
                self.assertEqual(
                    celebrate.with_title_hint(
                        "Merged — thank you @{author}.",
                        case["title"],
                        "en",
                        "merge",
                        case["files"],
                    ),
                    case["line"],
                )

    def test_work_hint_is_one_or_two_words(self) -> None:
        celebrate = _load()
        self.assertEqual(
            celebrate.title_phrase("feat: login form error copy and spacing"),
            "login form",
        )
        self.assertTrue(celebrate.is_weak_hint("python client"))
        self.assertFalse(celebrate.is_weak_hint("login form"))
        self.assertEqual(celebrate.display_hint("readme"), "README")
        self.assertEqual(
            celebrate.display_hint("readme-contributors"), "readme-contributors"
        )

    def test_english_stock_lines_sound_like_a_person(self) -> None:
        celebrate = _load()
        stock = celebrate.DEFAULT_MESSAGES
        cases = [
            ("merge", "fix: login form", [], "Landed the login form — thank you @{author}."),
            (
                "changes",
                "fix: login form",
                [],
                "A bit more on the login form — you've got this @{author}.",
            ),
            (
                "closed",
                "fix: login pass",
                [],
                "Closed the login pass — thank you for the work @{author}.",
            ),
            ("merge", "chore: bump", ["README.md"], "Landed the README — thank you @{author}."),
            ("merge", "feat: add python client", [], "Landed python client — thank you @{author}."),
        ]
        for moment, title, files, want in cases:
            with self.subTest(moment=moment, title=title):
                self.assertEqual(
                    celebrate.with_title_hint(stock[moment], title, "en", moment, files),
                    want,
                )
        for moment in ("merge", "changes", "closed"):
            with self.subTest(moment=moment, hint="none"):
                self.assertEqual(
                    celebrate.with_title_hint(stock[moment], "fix: ci", "en", moment),
                    stock[moment],
                )
        keys = (
            "PR_TITLE", "PR_BODY", "PR_LABELS", "DRY_RUN", "PR_AUTHOR", "PR_NUMBER",
            "GITHUB_OUTPUT", "GITHUB_REPOSITORY", "GITHUB_TOKEN", "MODEL",
            "MODEL_API_KEY", "MODEL_BASE_URL", "MESSAGE", "LOCALE",
        )
        saved = {key: os.environ.pop(key, None) for key in keys}
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login form"
            os.environ["GITHUB_TOKEN"] = "token"
            os.environ["GITHUB_REPOSITORY"] = "org/repo"
            os.environ["MESSAGE"] = "Shipped it — high five @{author}."
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_files = lambda *_a, **_k: ["src/login.py"]  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(celebrate.main(), 0)
            self.assertIn("\nShipped it — high five @alice.\n", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.assertEqual(
            celebrate.with_title_hint(
                celebrate.LOCALES["es"]["merge"], "fix: login form", "es", "merge"
            ),
            "Fusionado login form — gracias @{author}.",
        )

    def test_model_voice_changes_with_the_moment(self) -> None:
        celebrate = _load()
        merge = celebrate.model_system("merge")
        changes = celebrate.model_system("changes")
        closed = celebrate.model_system("closed")
        self.assertEqual(len({merge, changes, closed}), 3)
        self.assertIn("glad", merge)
        self.assertIn("Name what landed", merge)
        self.assertIn("supportive", changes)
        self.assertIn("Do not quote the review", changes)
        self.assertIn("ping the reviewer", changes)
        self.assertIn("kind", closed)
        self.assertIn("No joke", closed)
        self.assertEqual(celebrate.model_system("other"), merge)
        for text in (merge, changes, closed):
            self.assertIn("JSON only", text)
            self.assertIn("Never name a person other than @{author}", text)
        saved = {
            key: os.environ.pop(key, None)
            for key in ("MODEL", "MODEL_API_KEY", "MODEL_BASE_URL", "GITHUB_TOKEN")
        }
        try:
            os.environ["MODEL_API_KEY"] = "sk-test"
            os.environ["MODEL"] = "gpt-4o-mini"
            seen: list[dict] = []
            replies = iter(
                [
                    "The login form fix is close — you have this @{author}.",
                    "Thanks @{author}!",
                    "Great job on the dashboard rewrite — thanks @{author}.",
                ]
            )

            def fake(_url, _token, method="GET", payload=None, headers=None):
                seen.append(payload or {})
                line = next(replies)
                return {"choices": [{"message": {"content": json.dumps({"message": line})}}]}

            celebrate._http_json = fake  # type: ignore[method-assign]
            self.assertEqual(
                celebrate.ask_model(
                    "changes", "fix: login form", "", "alice", "@alice", ["src/login.py"]
                ),
                "The login form fix is close — you have this @{author}.",
            )
            self.assertEqual(seen[0]["messages"][0]["content"], changes)
            self.assertEqual(seen[0]["max_tokens"], 60)
            self.assertIsNone(
                celebrate.ask_model("closed", "fix: login form", "", "alice", "@alice")
            )
            self.assertEqual(seen[1]["messages"][0]["content"], closed)
            self.assertIsNone(
                celebrate.ask_model(
                    "merge", "fix: login form", "", "alice", "@alice", ["src/login.py"]
                )
            )
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_model_line_with_an_invented_login_is_dropped(self) -> None:
        celebrate = _load()
        title = "fix: login form"
        self.assertTrue(
            celebrate.model_line_ok(title, "Login form landed — thank you @{author}.")
        )
        for line in (
            "Login form landed — thank you @not-in-the-pr.",
            "Login form landed — thanks @{author} and @someone-else.",
        ):
            self.assertFalse(celebrate.model_line_ok(title, line), line)

    def test_model_line_with_an_invented_file_is_dropped(self) -> None:
        celebrate = _load()
        title = "fix: login form"
        files = ["src/login.py", "docs/LOGIN.md"]
        for line in (
            "Login form fixed in src/login.py — thank you @{author}.",
            "Login form fixed in login.py — thank you @{author}.",
            "Login form notes in LOGIN.md — thank you @{author}.",
        ):
            self.assertTrue(celebrate.model_line_ok(title, line, files), line)
        for line in (
            "Login form fixed in src/auth.py — thank you @{author}.",
            "Login form and settings.yml landed — thank you @{author}.",
        ):
            self.assertFalse(celebrate.model_line_ok(title, line, files), line)
        # A file named in the title or body we sent is a fact too.
        self.assertTrue(
            celebrate.model_line_ok(
                "docs: tidy CONTRIBUTING.md",
                "CONTRIBUTING.md is tidy — thank you @{author}.",
            )
        )
        self.assertTrue(
            celebrate.model_line_ok(
                "fix: login form",
                "Login form and form.css landed — thank you @{author}.",
                [],
                "Moves the styles to form.css.",
            )
        )
        # Version numbers and plain words are not files.
        self.assertTrue(
            celebrate.model_line_ok(
                "feat: login v2.0", "Login v2.0 is in — thank you @{author}."
            )
        )

    def test_model_line_with_advice_is_dropped(self) -> None:
        celebrate = _load()
        title = "fix: login form"
        for line in (
            "Login form landed — next step: add tests, @{author}.",
            "Login form landed; you should add docs @{author}.",
            "Login form is in — consider a follow-up @{author}.",
            "Login form is in — make sure to update the README @{author}.",
        ):
            self.assertFalse(celebrate.model_line_ok(title, line), line)
        # Advice words are fine when the title itself says them.
        self.assertTrue(
            celebrate.model_line_ok(
                "docs: next steps page",
                "The next steps page is in — thank you @{author}.",
            )
        )

    def test_model_line_generic_thanks_still_dropped(self) -> None:
        celebrate = _load()
        for line in (
            "Thanks @{author}!",
            "Merged — thank you @{author}.",
            "Thank you for the work {authors}.",
        ):
            self.assertFalse(celebrate.model_line_ok("fix: login form", line), line)

    def test_model_invented_reply_falls_back_to_the_stdlib_line(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in ("MODEL", "MODEL_API_KEY", "MODEL_BASE_URL", "GITHUB_TOKEN")
        }
        try:
            os.environ["MODEL_API_KEY"] = "sk-test"
            os.environ["MODEL"] = "gpt-4o-mini"
            seen: list[dict] = []
            reply = {"text": ""}

            def fake(_url, _token, method="GET", payload=None, headers=None):
                seen.append(payload or {})
                return {
                    "choices": [
                        {"message": {"content": json.dumps({"message": reply["text"]})}}
                    ]
                }

            celebrate._http_json = fake  # type: ignore[method-assign]
            for text in (
                "Login form landed — thanks @not-in-the-pr.",
                "Login form landed in src/auth.py — thanks @{author}.",
                "Login form landed — next step: add tests @{author}.",
            ):
                reply["text"] = text
                with redirect_stderr(io.StringIO()) as err:
                    got = celebrate.ask_model(
                        "merge", "fix: login form", "", "alice", "@alice",
                        ["src/login.py"],
                    )
                self.assertIsNone(got, text)
                self.assertIn("generic or unsafe", err.getvalue())
            system = seen[0]["messages"][0]["content"]
            self.assertIn("never name a file that is not in files", system)
            self.assertIn("never give advice", system)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_model_warns_when_the_api_key_is_missing(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in ("MODEL", "MODEL_API_KEY", "MODEL_BASE_URL", "GITHUB_TOKEN")
        }
        try:
            os.environ["MODEL"] = "gpt-4o-mini"
            buf = io.StringIO()
            with redirect_stderr(buf):
                self.assertIsNone(
                    celebrate.ask_model("merge", "docs: readme", "", "alice", "@alice")
                )
            err = buf.getvalue()
            self.assertIn("model skipped: no API key", err)
            self.assertIn("OPENAI_API_KEY", err)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_default_merge_topic_reads_the_title(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.DEFAULT_TOPICS["merge"], "title")
        self.assertEqual(celebrate.moment_topic("merge", ""), "title")
        self.assertEqual(
            celebrate.resolve_group("docs: readme", celebrate.moment_topic("merge")),
            "docs",
        )

    def test_main_uses_locale_when_the_message_is_default(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
                "MESSAGE",
                "LOCALE",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login"
            os.environ["LOCALE"] = "es"
            os.environ["MESSAGE"] = "Merged — thank you @{author}."
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("Fusionado login — gracias @alice.", buf.getvalue())
            self.assertNotIn("Merged — thank you @alice.", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_names_work_from_the_title_without_a_model(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
                "MESSAGE",
                "LOCALE",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login form"
            os.environ["GITHUB_TOKEN"] = "token"
            os.environ["GITHUB_REPOSITORY"] = "org/repo"
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_files = lambda *_a, **_k: ["src/celebrate.py"]  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            out = buf.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("Landed the login form — thank you @alice.", out)
            self.assertNotIn("celebrate", out.split("\n")[1])
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_skips_when_title_has_no_cheer(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
                "CUSTOM_GIFS",
                "NOTE",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"

            os.environ["PR_TITLE"] = "no-cheer: bump lockfile"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip cheer requested", buf.getvalue())
            self.assertNotIn("Merged — thank you", buf.getvalue())

            os.environ["PR_TITLE"] = "[skip cheer] fix login"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip cheer requested", buf.getvalue())
            self.assertNotIn("Merged — thank you", buf.getvalue())

            os.environ["PR_TITLE"] = "fix: login"
            os.environ["PR_LABELS"] = "no-cheer"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip cheer requested", buf.getvalue())

            os.environ.pop("PR_LABELS", None)
            celebrate.list_github_comments = lambda *_a, **_k: [  # type: ignore[method-assign]
                {"body": "<!-- merge-cheer -->\nalready\n"}
            ]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip: already cheered", buf.getvalue())

            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("Landed the login — thank you @alice.", buf.getvalue())
            self.assertIn(".gif", buf.getvalue())
            self.assertIn("<!-- merge-cheer:merge -->", buf.getvalue())

            os.environ["CUSTOM_GIFS"] = "https://example.test/team/ship.gif"
            os.environ["NOTE"] = "Come hang out on Discord — https://discord.gg/your-invite"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("https://example.test/team/ship.gif", buf.getvalue())
            self.assertIn("Come hang out on Discord — https://discord.gg/your-invite", buf.getvalue())
            self.assertIn("Landed the login — thank you @alice.", buf.getvalue())

            os.environ.pop("CUSTOM_GIFS", None)
            os.environ.pop("NOTE", None)
            celebrate.list_github_comments = lambda *_a, **_k: [  # type: ignore[method-assign]
                {"body": "<!-- merge-cheer:changes -->\nA bit more work — you have this @alice.\n"}
            ]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("Landed the login — thank you @alice.", buf.getvalue())
            self.assertNotIn("skip: already cheered", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_skips_already_cheered_on_gitlab_and_bitbucket(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "BITBUCKET_REPO_FULL_NAME",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "GITLAB_TOKEN",
                "CI_PROJECT_ID",
                "BITBUCKET_ACCESS_TOKEN",
                "BITBUCKET_WORKSPACE",
                "BITBUCKET_REPO_SLUG",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        marked = [{"body": "<!-- merge-cheer -->\nalready\n"}]
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login"

            os.environ["GITLAB_CI"] = "true"
            celebrate.list_gitlab_notes = lambda *_a, **_k: marked  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip: already cheered", buf.getvalue())

            os.environ.pop("GITLAB_CI", None)
            os.environ["BITBUCKET_COMMIT"] = "abc"
            celebrate.list_bitbucket_comments = lambda *_a, **_k: marked  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip: already cheered", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_gitlab_and_bitbucket_can_cheer_a_closed_request(self) -> None:
        celebrate = _load()
        self.assertEqual(celebrate.detect_moment("", "true"), "merge")
        self.assertEqual(celebrate.detect_moment("", "false"), "closed")
        self.assertEqual(celebrate.detect_moment("", ""), "merge")
        celebrate._http_json = lambda *_a, **_k: {  # type: ignore[method-assign]
            "iid": 9,
            "state": "closed",
            "title": "fix: login",
            "author": {"username": "alice"},
            "description": "",
        }
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "CI_PROJECT_ID",
                "CI_MERGE_REQUEST_IID",
                "CI_COMMIT_SHA",
                "BITBUCKET_WORKSPACE",
                "BITBUCKET_REPO_SLUG",
                "BITBUCKET_PR_ID",
                "BITBUCKET_COMMIT",
            )
        }
        try:
            os.environ["CI_PROJECT_ID"] = "1"
            os.environ["CI_MERGE_REQUEST_IID"] = "9"
            found = celebrate.lookup_gitlab_mr("token")
            self.assertEqual(found.get("merged"), "false")
            self.assertEqual(found.get("number"), "9")
            celebrate._http_json = lambda *_a, **_k: {  # type: ignore[method-assign]
                "iid": 9,
                "state": "opened",
                "title": "fix: login",
                "author": {"username": "alice"},
            }
            self.assertEqual(celebrate.lookup_gitlab_mr("token"), {})
            os.environ["BITBUCKET_WORKSPACE"] = "acme"
            os.environ["BITBUCKET_REPO_SLUG"] = "app"
            os.environ["BITBUCKET_PR_ID"] = "3"
            celebrate._http_json = lambda *_a, **_k: {  # type: ignore[method-assign]
                "id": 3,
                "state": "DECLINED",
                "title": "fix: login",
                "author": {"nickname": "alice"},
                "description": "",
            }
            declined = celebrate.lookup_bitbucket_pr("token")
            self.assertEqual(declined.get("merged"), "false")
            self.assertEqual(declined.get("number"), "3")
            celebrate._http_json = lambda *_a, **_k: {  # type: ignore[method-assign]
                "iid": 8,
                "state": "opened",
                "title": "fix: login",
                "author": {"username": "alice"},
                "reviewers": [{"username": "cara", "state": "requested_changes"}],
            }
            os.environ["CI_MERGE_REQUEST_IID"] = "8"
            changed = celebrate.lookup_gitlab_mr("token")
            self.assertEqual(changed.get("review"), "changes_requested")
            self.assertEqual(changed.get("number"), "8")
            celebrate._http_json = lambda *_a, **_k: {  # type: ignore[method-assign]
                "id": 4,
                "state": "OPEN",
                "title": "fix: login",
                "author": {"nickname": "alice"},
                "participants": [
                    {"nickname": "cara", "state": "changes_requested"},
                ],
            }
            os.environ["BITBUCKET_PR_ID"] = "4"
            bb_changes = celebrate.lookup_bitbucket_pr("token")
            self.assertEqual(bb_changes.get("review"), "changes_requested")
            self.assertEqual(bb_changes.get("number"), "4")
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        env = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "BITBUCKET_REPO_FULL_NAME",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "GITHUB_OUTPUT",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["GITLAB_CI"] = "true"
            os.environ["PR_TITLE"] = "fix: login"
            celebrate.lookup_gitlab_mr = lambda *_a, **_k: {  # type: ignore[method-assign]
                "number": "9",
                "title": "fix: login",
                "author": "alice",
                "body": "",
                "association": "",
                "merged": "false",
            }
            celebrate.list_gitlab_notes = lambda *_a, **_k: []  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("Closed the login — thank you for the work @alice.", buf.getvalue())
            self.assertIn("gifs/coffee/", buf.getvalue())
            self.assertNotIn("Merged — thank you", buf.getvalue())
        finally:
            for key, value in env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_uses_yeah_gif_when_gitlab_requests_changes(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "BITBUCKET_REPO_FULL_NAME",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "REVIEW_AUTHOR",
                "GITHUB_OUTPUT",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["GITLAB_CI"] = "true"
            os.environ["PR_TITLE"] = "fix: login"
            celebrate.lookup_gitlab_mr = lambda *_a, **_k: {  # type: ignore[method-assign]
                "number": "8",
                "title": "fix: login",
                "author": "alice",
                "body": "",
                "association": "",
                "merged": "",
                "review": "changes_requested",
            }
            celebrate.list_gitlab_notes = lambda *_a, **_k: []  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("A bit more on the login — you've got this @alice.", buf.getvalue())
            self.assertIn("gifs/yeah/", buf.getvalue())
            self.assertNotIn("Merged — thank you", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def _seasonal_main(self, **env: str) -> str:
        celebrate = _load()
        keys = (
            "GITHUB_ACTIONS", "GITLAB_CI", "BITBUCKET_COMMIT", "BITBUCKET_REPO_FULL_NAME",
            "PR_TITLE", "PR_BODY", "PR_LABELS", "DRY_RUN", "PR_AUTHOR", "PR_AUTHOR_TYPE",
            "PR_NUMBER", "EVENT_NAME", "PR_MERGED", "REVIEW_STATE", "REVIEW_AUTHOR",
            "GITHUB_OUTPUT", "GITHUB_TOKEN", "MODEL", "MODEL_API_KEY", "MODEL_BASE_URL",
            "TOPIC", "SEASONAL", "PR_MERGED_AT", "REPO_CREATED_AT", "MESSAGE",
        )
        saved = {key: os.environ.pop(key, None) for key in keys}
        try:
            os.environ.update(
                {
                    "DRY_RUN": "1",
                    "GITHUB_ACTIONS": "true",
                    "EVENT_NAME": "pull_request_target",
                    "PR_MERGED": "true",
                    "PR_TITLE": "fix: login",
                    "PR_AUTHOR": "alice",
                    "PR_NUMBER": "8",
                }
            )
            os.environ.update(env)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(celebrate.main(), 0)
            return buf.getvalue()
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_switches_to_the_season_only_when_asked(self) -> None:
        xmas = "2026-12-25T09:00:00Z"
        out = self._seasonal_main(SEASONAL="true", PR_MERGED_AT=xmas)
        self.assertIn("gifs/christmas/", out)
        self.assertIn("seasonal: christmas for 2026-12-25", out)
        # Off by default.
        out = self._seasonal_main(PR_MERGED_AT=xmas)
        self.assertIn("gifs/fix/", out)
        # A pinned topic wins.
        out = self._seasonal_main(SEASONAL="true", PR_MERGED_AT=xmas, TOPIC="python")
        self.assertIn("gifs/python/", out)
        # An ordinary day keeps the title pick.
        out = self._seasonal_main(SEASONAL="true", PR_MERGED_AT="2026-07-14T09:00:00Z")
        self.assertIn("gifs/fix/", out)
        # The repository's anniversary.
        out = self._seasonal_main(
            SEASONAL="true",
            PR_MERGED_AT="2026-07-14T09:00:00Z",
            REPO_CREATED_AT="2024-07-14T18:00:00Z",
        )
        self.assertIn("gifs/birthday/", out)

    def test_main_skip_logs_for_bot_and_non_cheer(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "BITBUCKET_REPO_FULL_NAME",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_AUTHOR_TYPE",
                "PR_NUMBER",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "REVIEW_AUTHOR",
                "REVIEW_AUTHOR_TYPE",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "fix: login"

            os.environ["PR_AUTHOR"] = "dependabot[bot]"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip bot author", buf.getvalue())

            os.environ["PR_AUTHOR"] = "alice"
            os.environ["REVIEW_STATE"] = "changes_requested"
            os.environ["REVIEW_AUTHOR"] = "renovate[bot]"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip bot reviewer", buf.getvalue())

            os.environ.pop("REVIEW_AUTHOR", None)
            os.environ["REVIEW_STATE"] = "approved"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            self.assertEqual(code, 0)
            self.assertIn("skip: not a cheer moment", buf.getvalue())
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_more_openai_example_is_closed_and_changes(self) -> None:
        text = (ROOT / "examples" / "celebrate-more-openai.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("pull_request_review", text)
        self.assertIn("changes_requested", text)
        self.assertIn("model: gpt-4o-mini", text)
        self.assertIn("secrets.OPENAI_API_KEY", text)
        self.assertIn("YauhenBichel/merge-cheer@v1.10.0", text)
        self.assertNotIn("e183fbc7b8e395506e627ff60600577dfb5f8f45", text)
        self.assertIn("closed-topic", text)
        self.assertIn("changes-topic", text)
        self.assertNotIn("github.event.pull_request.merged &&", text)

    def test_main_uses_model_on_closed_and_keeps_coffee_gif(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "REVIEW_AUTHOR",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["EVENT_NAME"] = "pull_request"
            os.environ["PR_MERGED"] = "false"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "docs: login help"
            os.environ["MODEL"] = "gpt-4o-mini"
            os.environ["MODEL_API_KEY"] = "sk-test"
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]

            def fake_ok(_url, _token, method="GET", payload=None, headers=None):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"message": '
                                    '"Login help still needs a pass — thanks {author}."}'
                                )
                            }
                        }
                    ]
                }

            celebrate._http_json = fake_ok  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            out = buf.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("Login help still needs a pass — thanks @alice.", out)
            self.assertIn("gifs/coffee/", out)
            self.assertNotIn("Closed — thank you for the work", out)
            self.assertNotIn("gifs/yeah/", out)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_main_uses_model_on_changes_and_keeps_yeah_gif(self) -> None:
        celebrate = _load()
        saved = {
            key: os.environ.pop(key, None)
            for key in (
                "GITHUB_ACTIONS",
                "GITLAB_CI",
                "BITBUCKET_COMMIT",
                "EVENT_NAME",
                "PR_MERGED",
                "REVIEW_STATE",
                "REVIEW_AUTHOR",
                "REVIEW_AUTHOR_TYPE",
                "PR_TITLE",
                "PR_BODY",
                "PR_LABELS",
                "DRY_RUN",
                "PR_AUTHOR",
                "PR_NUMBER",
                "GITHUB_OUTPUT",
                "GITHUB_REPOSITORY",
                "GITHUB_TOKEN",
                "MODEL",
                "MODEL_API_KEY",
                "MODEL_BASE_URL",
            )
        }
        try:
            os.environ["DRY_RUN"] = "1"
            os.environ["REVIEW_STATE"] = "changes_requested"
            os.environ["REVIEW_AUTHOR"] = "bob"
            os.environ["PR_AUTHOR"] = "alice"
            os.environ["PR_NUMBER"] = "1"
            os.environ["PR_TITLE"] = "docs: login help"
            os.environ["MODEL"] = "gpt-4o-mini"
            os.environ["MODEL_API_KEY"] = "sk-test"
            celebrate.list_github_comments = lambda *_a, **_k: []  # type: ignore[method-assign]
            celebrate.list_pr_commit_messages = lambda *_a, **_k: []  # type: ignore[method-assign]

            def fake_ok(_url, _token, method="GET", payload=None, headers=None):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"message": '
                                    '"Login help still needs a pass — thanks {author}."}'
                                )
                            }
                        }
                    ]
                }

            celebrate._http_json = fake_ok  # type: ignore[method-assign]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = celebrate.main()
            out = buf.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("Login help still needs a pass — thanks @alice.", out)
            self.assertIn("gifs/yeah/", out)
            self.assertNotIn("A bit more work — you have this", out)
            self.assertNotIn("gifs/coffee/", out)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


if __name__ == "__main__":
    unittest.main()

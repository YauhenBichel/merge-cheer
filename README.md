# Merge Cheer

Zero-config GitHub Action that comments a G-rated celebration GIF when a
pull request merges.

[![CI](https://github.com/YauhenBichel/merge-cheer/actions/workflows/ci.yml/badge.svg)](https://github.com/YauhenBichel/merge-cheer/actions/workflows/ci.yml)
[![Contributors](https://img.shields.io/github/contributors/YauhenBichel/merge-cheer)](https://github.com/YauhenBichel/merge-cheer/graphs/contributors)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-v1.10.0-6e5494)](https://github.com/marketplace/actions/merge-cheer)
[![Code of Conduct](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](CODE_OF_CONDUCT.md)

Site: [yauhenbichel.github.io/merge-cheer](https://yauhenbichel.github.io/merge-cheer/) · Marketplace: [merge-cheer](https://github.com/marketplace/actions/merge-cheer)

GIF on merge, no Giphy key, no checkout of the pull request. The action
ships its own GIF groups and, by default, picks from the **PR title**
(`topic: title`). Set `topic: auto` for a random theme (seeded by the
pull request number so the same PR stays stable). Pin a group with
`topic` when you want one mood every time. A `no-cheer` / `skip-cheer` label (or
the same words in the title) skips the comment. On merge, the Action thanks
co-authors (`{authors}`, up to five, from `Co-authored-by` lines with a GitHub
noreply address) and reviewers. It will not post a second GIF for the
same moment. A changes-requested cheer does not block the merge cheer. Set an OpenAI-compatible `model` and `model-api-key` for
one G-rated line about what merged; generic thanks fall back to the
stdlib path.

[![Merge Cheer demo](docs/merge-cheer-demo-poster.png)](https://yauhenbichel.github.io/merge-cheer/#demo)

Click for the 18-second walkthrough: what the Action comments, then four
shipped themes. GitHub cannot play video in a README, so the still opens
the [site demo](https://yauhenbichel.github.io/merge-cheer/#demo).

## Install

Pin `@v1.10.0` for an exact version, or `@v1` to follow the 1.x line.
The Action never checks out the pull request head.

### GitHub

1. Add [.github/workflows/celebrate-merge.yml](examples/celebrate-merge.yml)
   on the **default** branch (this file is enough).
2. `pull_request_target` + `pull-requests: write` is what lets a fork
   merge get a comment. Bots are skipped.
3. Merge a human pull request. github-actions comments one GIF.

```yaml
name: Celebrate merge
on:
  pull_request_target:
    types: [closed]
permissions:
  pull-requests: write
jobs:
  celebrate:
    if: github.event.pull_request.merged && github.event.pull_request.user.type != 'Bot'
    runs-on: ubuntu-latest
    steps:
      - uses: YauhenBichel/merge-cheer@v1.10.0
```

### From 2 December 2026: allow `pull_request_target`

GitHub blocks `pull_request_target` by default in public repositories
from 2 December 2026
([changelog](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)).
Without an opt-in, this workflow stops running and merges get no
comment. There is no flag for it in the workflow file.

To keep it: **Settings → Actions → Rules**, add an Actions event policy
that allows `pull_request_target`
([how to](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution)).
The list is an allowlist, so include every event your other workflows
use (`push`, `pull_request`, `schedule`, `release`, ...).

Why it is safe here: the Action never checks out or runs pull request
code, and the job only has `pull-requests: write`. Plain `pull_request`
is not a replacement: fork pull requests get a read-only token, so
outside contributors would get no comment.

### Use your own GIFs and a note

On merge, pin your GIFs. `note` is an extra line after the thank-you
(Discord, docs) so locale and the model line still run. Copy
[examples/celebrate-custom.yml](examples/celebrate-custom.yml). https
URLs, G-rated, GIFs under 180 KB. The Action does not read pull
request head.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    gifs-path: .github/merge-cheer
    note: "Come hang out on Discord — https://discord.gg/your-invite"
```

### Use a model

Zero-config stays `Merged — thank you @author`, or `Landed the login form
— thank you @author` when the title has a usable word. With a hint, changes
requested reads `A bit more on the login form — you've got this @author`
and a close reads `Closed the login form — thank you for the work @author`
(English only; other locales keep their line). The line names one or
two words from the title after `feat:` / `fix:` / `docs:`. It uses a changed
file name only when the title has no good phrase or only a language name
(`feat: add python client` + `README.md` gives `Landed the README`). Add repository secret
`OPENAI_API_KEY` and copy
[examples/celebrate-openai.yml](examples/celebrate-openai.yml). Live
demo: [merge-cheer #53](https://github.com/YauhenBichel/merge-cheer/pull/53#issuecomment-5574024316)
—*Cheers to YauhenBichel for keeping model cheers that are about the
pull request!*

[![AI demo](docs/merge-cheer-ai-demo.gif)](https://yauhenbichel.github.io/merge-cheer/#ai)

20 seconds. What the model writes, then the GIF.

This is the model path. Zero-config is still `Merged — thank you
@author`.

**What.** A human pull request merges. The model writes one short line
about what landed. The GIF group still comes from `topic`. Default
`title` reads the PR. Set `topic: auto` for a random theme.

**Why.** “Thanks” is empty. A line that names the work is the cheer
people actually read.

**How.** One secret. `model: gpt-4o-mini`. One call per merge. A 429
falls back to the stdlib line.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    model: gpt-4o-mini
    model-api-key: ${{ secrets.OPENAI_API_KEY }}
```

`@v1.10.0` drops generic thanks. A 429 or a junk reply falls back to
the stdlib line — it is not retried. The Action still does not check
out the pull request head.

The line also uses what GitHub already sends with the event, with no
extra API call: the review text on a changes request (so the line can
name the work, without quoting it), the size of a merge (`additions`,
`deletions`, `changed_files`), and `merged_by`. Whoever clicked Merge is
thanked with the authors when they are not the author and not a bot.
Without a model key the stdlib merge line says how many files landed,
for example `Landed the login form (3 files) — thank you @alice and @carol.`

The model gets a short mood for each moment. On merge it is glad and
names what landed. On changes requested it is supportive, names the
work, and does not quote the review or ping the reviewer. On a close
without merge it is kind and names the attempt, with no joke. The reply
is still JSON with one line, and a generic or off-topic line still falls
back to the stdlib copy.

The model may only reword facts it was sent: the title, a body excerpt,
the people we resolved, and the file names we fetched. A line that
mentions anyone but `@{author}` / `{authors}`, names a file we did not
send, or gives advice (“next step: add tests”) is dropped, and the
stdlib line is posted instead.

If the model cannot be reached — no reply within 20 seconds, a network
error, a strange reply, or a malformed key or base URL — the default
thank-you is posted anyway. The job logs `model skipped: <reason>` and a
warning, never the key.

### Use Hugging Face Inference

Add a repository secret `HF_TOKEN` with Inference Providers permission, then
copy [examples/celebrate-huggingface.yml](examples/celebrate-huggingface.yml)
onto the default branch. No OpenAI key is needed.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    model: meta-llama/Llama-3.1-8B-Instruct:cheapest
    model-base-url: https://router.huggingface.co/v1
    model-api-key: ${{ secrets.HF_TOKEN }}
```

This uses an 8B chat model and the router's `:cheapest` provider policy.
See [Hugging Face Inference Providers](https://huggingface.co/docs/inference-providers/en/index)
for routing and billing. Available providers and prices can change.
One request writes the line; errors, rate limits, and unsafe or generic
replies still fall back to the default thank-you. The job never checks out
the pull request head.

### Use Google Gemini

Add a repository secret `GEMINI_API_KEY` from Google AI Studio, then copy
[examples/celebrate-gemini.yml](examples/celebrate-gemini.yml) onto the default
branch. If your key is already stored as `GOOGLE_API_KEY`, change only the
secret reference in `model-api-key` to `${{ secrets.GOOGLE_API_KEY }}`.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    model: gemini-2.5-flash-lite
    model-base-url: https://generativelanguage.googleapis.com/v1beta/openai
    model-api-key: ${{ secrets.GEMINI_API_KEY }}
```

This uses Google's [OpenAI-compatible endpoint](https://ai.google.dev/gemini-api/docs/openai),
not an OpenAI key. The example uses 2.5 Flash-Lite because
[Gemini 2.0 Flash has been retired](https://ai.google.dev/gemini-api/docs/deprecations).
Errors, rate limits, and unsafe or generic replies fall back to the default
thank-you. The workflow never checks out the pull request head; tests need
no live API key.

### Use Groq

Add a repository secret `GROQ_API_KEY` from your Groq account, then copy
[examples/celebrate-groq.yml](examples/celebrate-groq.yml) onto the default
branch. No OpenAI key is needed.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    model: openai/gpt-oss-20b
    model-base-url: https://api.groq.com/openai/v1
    model-api-key: ${{ secrets.GROQ_API_KEY }}
```

The example uses Groq's low-cost GPT OSS 20B chat model. See the
[Groq model page](https://console.groq.com/docs/models)
for current pricing and limits. Errors, rate limits, and unsafe or generic
replies fall back to the default thank-you. No pull request head checkout
or live API key is needed for the tests.

### Use Anthropic Claude

Add a repository secret `ANTHROPIC_API_KEY` using a key scoped to a single
Anthropic workspace, then copy
[examples/celebrate-anthropic.yml](examples/celebrate-anthropic.yml) onto the
default branch. No OpenAI key is needed.

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    model: claude-haiku-4-5-20251001
    model-base-url: https://api.anthropic.com/v1
    model-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
```

This uses Anthropic's [OpenAI compatibility layer](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk),
which Anthropic positions for evaluation rather than most production use cases.
Keys with access to multiple workspaces require an `anthropic-workspace-id`
header that this Action does not expose; use a single-workspace key here.
The example pins Haiku 4.5. Errors, rate limits, and unsafe or malformed replies
fall back to the default thank-you. No pull request head checkout or live key
is needed for the tests.

### Keep credits low

The model writes only the thank-you line. The GIF group stays from
`topic` (`auto` is a random theme, `title` is the map). One call per merge,
then skip if that pull request already has a cheer. Use `gpt-4o-mini`.
A bigger model does not help one sentence. Pin `message` when you do
not want a model call.

Also comment when a pull request **closes without a merge**, or when a
reviewer asks for **more work**. Tone stays kind. Copy
[examples/celebrate-more.yml](examples/celebrate-more.yml). Close uses
the `coffee` group. A changes request uses `yeah`. Add
[examples/celebrate-more-openai.yml](examples/celebrate-more-openai.yml)
when you want the model to write those lines too — the GIF group still
comes from `closed-topic` / `changes-topic`. The Action never
checks out the pull request head. The full case list is on the
[site](https://yauhenbichel.github.io/merge-cheer/#cases).

### GitLab

The Catalog row is not live. Copy the curl job.

1. Copy [examples/gitlab-ci.yml](examples/gitlab-ci.yml) onto the default
   branch.
2. Add a project access token `GITLAB_TOKEN` with `api` scope.
   `CI_JOB_TOKEN` cannot post merge-request notes.
3. Merge to the default branch. The job finds that MR and comments the
   GIF. A job that can see a closed or change-requested MR uses those
   moments instead.

```yaml
celebrate:
  image: python:3.13-alpine
  variables:
    TOPIC: title
    ACTION_REF: v1.10.0
    ACTION_REPO: YauhenBichel/merge-cheer
    ACTION_SHA256: ""   # from the release notes; pins the script
  script:
    - apk add --no-cache curl
    - curl -fsSL "https://raw.githubusercontent.com/YauhenBichel/merge-cheer/${ACTION_REF}/src/celebrate.py" -o /tmp/celebrate.py
    - if [ -n "$ACTION_SHA256" ]; then echo "$ACTION_SHA256  /tmp/celebrate.py" | sha256sum -c -; fi
    - python3 /tmp/celebrate.py
```

The script runs with your token. Set `ACTION_SHA256` to the hash in the
release notes, and the job refuses any other file.

How to publish a Catalog row later: [MARKETPLACES.md](MARKETPLACES.md).

### Bitbucket

The Docker Hub pipe is not public. Copy the curl job.

1. Copy [examples/bitbucket-pipelines.yml](examples/bitbucket-pipelines.yml)
   onto `main` (or `master`).
2. Add a secured repository variable `BITBUCKET_ACCESS_TOKEN` with
   pullrequest write.
3. Merge a pull request into that branch. The step comments the GIF.
   A job that can see a declined or change-requested PR uses those
   moments instead.

```yaml
script:
  - export ACTION_REF=v1.10.0
  - export ACTION_REPO=YauhenBichel/merge-cheer
  - export TOPIC="${TOPIC:-title}"
  - export ACTION_SHA256="${ACTION_SHA256:-}"   # from the release notes
  - curl -fsSL "https://raw.githubusercontent.com/YauhenBichel/merge-cheer/${ACTION_REF}/src/celebrate.py" -o celebrate.py
  - if [ -n "$ACTION_SHA256" ]; then echo "$ACTION_SHA256  celebrate.py" | sha256sum -c -; fi
  - python3 celebrate.py
```

How to publish a Hub image and Pipes row later: [MARKETPLACES.md](MARKETPLACES.md).

Pin a group:

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    topic: ship   # or party, comic, sunny, game, sticker, yeah
```

`topic` is `title` when unset: the group comes from the PR title and
body, so a docs change gets a docs GIF. **This changes the GIF for every
repo that does not set `topic`.** To keep the old random mood, set
`topic: auto`: a random shipped theme, seeded by the pull request
number, then one GIF in that group. Different PR numbers can land on
different groups. Allowed
names: `auto`, `title`, `ship`, `fix`, `docs`, `tests`, `cleanup`,
`celebration`, `welcome`, `party`, `space`, `magic`, `coffee`, `robot`,
`comic`, `sunny`, `game`, `sticker`, `yeah`, `devops`, `sre`, `qa`,
`design`, `architecture`, `engineering`, `backend`, `frontend`, `java`,
`python`, `cpp`, `golang`, `christmas`, `newyear`, `halloween`,
`hacktoberfest`, `birthday`. An unknown name falls back to `celebration`
and prints the list.

### Seasons

`christmas`, `newyear`, `halloween`, `hacktoberfest` and `birthday` are
seasonal. `auto` never picks them. Pin one, put the word in the pull
request title, or let the calendar do it:

```yaml
- uses: YauhenBichel/merge-cheer@v1
  with:
    seasonal: true
```

| When (UTC, the day the pull request merged) | Group |
| --- | --- |
| 24 to 26 December | `christmas` |
| 31 December, 1 January | `newyear` |
| 31 October | `halloween` |
| The repository's anniversary | `birthday` |
| October, label `hacktoberfest` or `hacktoberfest-accepted` | `hacktoberfest` |

Off by default. Merges only. A pinned `topic` always wins. On GitLab
and Bitbucket set the variable `SEASONAL=true`; the day is then today's
date and there is no `birthday`.

## Live demo

The still above opens the walkthrough. What / why / where / how:

**What.** Merge Cheer comments one G-rated GIF when a human pull request
merges. Bots are skipped. The Action does not check out the pull request.

**Why.** The merge is the moment people actually did the work. No Giphy
key. The Action ships its own loops, so it works on a new repository
with the default token.

**Where.** Code is this repository. The same video and a walkthrough live
on the site:
[yauhenbichel.github.io/merge-cheer](https://yauhenbichel.github.io/merge-cheer/#demo).
Real comments already landed on
[py-harness #350](https://github.com/YauhenBichel/py-harness/pull/350#issuecomment-5559092736)
and
[molecare-desktop #26](https://github.com/MoleCare/molecare-desktop/pull/26#issuecomment-5559101123).

**How.** Pin `@v1.10.0` on the default branch (see [Install](#install)).
Leave `topic` unset (or `topic: title`) to pick from the PR title.
Set `topic: auto` for a random theme, seeded by the pull request
number. Pin `topic: comic` when you want the same mood every time.

The loops below are the files the Action posts (open a file on GitHub to
see it move).

| ship | fix | docs | tests |
| --- | --- | --- | --- |
| ![ship](gifs/ship/ship-it.gif) | ![fix](gifs/fix/nailed-it.gif) | ![docs](gifs/docs/nice-work.gif) | ![tests](gifs/tests/high-five.gif) |

| cleanup | celebration | welcome | party |
| --- | --- | --- | --- |
| ![cleanup](gifs/cleanup/cleanup.gif) | ![celebration](gifs/celebration/celebration.gif) | ![welcome](gifs/welcome/high-five.gif) | ![party](gifs/party/confetti.gif) |

| space | magic | coffee | robot |
| --- | --- | --- | --- |
| ![space](gifs/space/planet.gif) | ![magic](gifs/magic/wand.gif) | ![coffee](gifs/coffee/mug.gif) | ![robot](gifs/robot/wave.gif) |

| comic | sunny | game | sticker | yeah |
| --- | --- | --- | --- | --- |
| ![comic](gifs/comic/burst.gif) | ![sunny](gifs/sunny/sun.gif) | ![game](gifs/game/levelup.gif) | ![sticker](gifs/sticker/star.gif) | ![yeah](gifs/yeah/pump.gif) |

| devops | sre | qa | design |
| --- | --- | --- | --- |
| ![devops](gifs/devops/loop.gif) | ![sre](gifs/sre/lighthouse.gif) | ![qa](gifs/qa/pass.gif) | ![design](gifs/design/palette.gif) |

| architecture | engineering | backend | frontend |
| --- | --- | --- | --- |
| ![architecture](gifs/architecture/blocks.gif) | ![engineering](gifs/engineering/wrench.gif) | ![backend](gifs/backend/db.gif) | ![frontend](gifs/frontend/browser.gif) |

| java | python | cpp | golang |
| --- | --- | --- | --- |
| ![java](gifs/java/mug.gif) | ![python](gifs/python/snake.gif) | ![cpp](gifs/cpp/plus.gif) | ![golang](gifs/golang/gopher.gif) |

| christmas | christmas | newyear | newyear |
| --- | --- | --- | --- |
| ![christmas tree](gifs/christmas/tree.gif) | ![christmas gift](gifs/christmas/gift.gif) | ![new year fireworks](gifs/newyear/fireworks.gif) | ![new year clock](gifs/newyear/clock.gif) |

| halloween | halloween | hacktoberfest | hacktoberfest |
| --- | --- | --- | --- |
| ![halloween pumpkin](gifs/halloween/pumpkin.gif) | ![halloween ghost](gifs/halloween/ghost.gif) | ![hacktoberfest leaves](gifs/hacktoberfest/leaves.gif) | ![hacktoberfest branch](gifs/hacktoberfest/branch.gif) |

| birthday | birthday |
| --- | --- |
| ![birthday cake](gifs/birthday/cake.gif) | ![birthday balloons](gifs/birthday/balloons.gif) |

This repository dogfoods
[.github/workflows/celebrate.yml](.github/workflows/celebrate.yml)
(`uses: ./`). Live comments already landed on
[merge-cheer #53](https://github.com/YauhenBichel/merge-cheer/pull/53#issuecomment-5574024316),
[py-harness #350](https://github.com/YauhenBichel/py-harness/pull/350#issuecomment-5559092736),
and
[molecare-desktop #26](https://github.com/MoleCare/molecare-desktop/pull/26#issuecomment-5559101123).

## Used by

8 public repositories in MoleCare and this account already run Merge
Cheer on the default branch.

**MoleCare:** [molecare-mcp](https://github.com/MoleCare/molecare-mcp),
[molecare-ml](https://github.com/MoleCare/molecare-ml),
[molecare-desktop](https://github.com/MoleCare/molecare-desktop),
[molecare-skin-llm](https://github.com/MoleCare/molecare-skin-llm),
[.github](https://github.com/MoleCare/.github).

**Also:** [py-harness](https://github.com/YauhenBichel/py-harness),
[python-vibe](https://github.com/YauhenBichel/python-vibe),
[readme-contributors](https://github.com/YauhenBichel/readme-contributors).

To be listed, merge a celebrate workflow that
`uses: YauhenBichel/merge-cheer@v1.10.0` on the default branch.

## Topics

Each group is a folder of GIFs (`gifs/<group>/`). The action picks one
file in the group (stable for a given pull request number).

| `topic` | Title contains (when `topic: title`) | Preview |
| --- | --- | --- |
| `ship` | `feat`, `add `, `added`, `new `, `launch`, `ship:` | ![ship](gifs/ship/ship-it.gif) |
| `fix` | `fix`, `bug`, `hotfix`, `patch` | ![fix](gifs/fix/nailed-it.gif) |
| `docs` | `doc`, `readme` | ![docs](gifs/docs/nice-work.gif) |
| `tests` | `test`, `ci`, `build:` | ![tests](gifs/tests/high-five.gif) |
| `cleanup` | `refactor`, `clean`, `typo`, `style`, `lint`, `format`, `chore:` | ![cleanup](gifs/cleanup/cleanup.gif) |
| `celebration` | anything else | ![celebration](gifs/celebration/celebration.gif) |
| `welcome` | `welcome`, `good first`, first-time contributor | ![welcome](gifs/welcome/high-five.gif) |
| `party` | `party`, `congrats`, `woo`, `hooray`, `celebrate` | ![party](gifs/party/confetti.gif) |
| `space` | `cosmos`, `galaxy`, `orbit`, `planet` | ![space](gifs/space/planet.gif) |
| `magic` | `magic`, `sparkle`, `wand`, `spell` | ![magic](gifs/magic/wand.gif) |
| `coffee` | `coffee`, `latte`, `caffeine`, `espresso` | ![coffee](gifs/coffee/mug.gif) |
| `robot` | `robot`, `android` | ![robot](gifs/robot/wave.gif) |
| `comic` | `comic`, `kapow` | ![comic](gifs/comic/burst.gif) |
| `sunny` | `sunny`, `sunshine`, `sunbeam` | ![sunny](gifs/sunny/sun.gif) |
| `game` | `level-up`, `level up`, `combo`, `high score` | ![game](gifs/game/levelup.gif) |
| `sticker` | `sticker` | ![sticker](gifs/sticker/star.gif) |
| `yeah` | `yeah`, `let's go`, `fist pump` | ![yeah](gifs/yeah/pump.gif) |
| `devops` | `devops`, `kubernetes`, `k8s`, `docker` | ![devops](gifs/devops/loop.gif) |
| `sre` | `sre`, `on-call`, `slo` | ![sre](gifs/sre/lighthouse.gif) |
| `qa` | `qa`, `sdet`, `quality` | ![qa](gifs/qa/pass.gif) |
| `design` | `design`, `figma`, `ux` | ![design](gifs/design/palette.gif) |
| `architecture` | `architecture`, `adr` | ![architecture](gifs/architecture/blocks.gif) |
| `engineering` | `software engineering`, `swe` | ![engineering](gifs/engineering/wrench.gif) |
| `backend` | `backend`, `graphql` | ![backend](gifs/backend/db.gif) |
| `frontend` | `frontend`, `javascript`, `react` | ![frontend](gifs/frontend/browser.gif) |
| `java` | `java:`, `jdk`, `jvm` | ![java](gifs/java/mug.gif) |
| `python` | `python`, `django`, `flask` | ![python](gifs/python/snake.gif) |
| `cpp` | `c++`, `cpp` | ![cpp](gifs/cpp/plus.gif) |
| `golang` | `golang`, `gopher` | ![golang](gifs/golang/gopher.gif) |
| `christmas` | `christmas`, `xmas` | ![christmas](gifs/christmas/tree.gif) |
| `newyear` | `new year`, `new-year` | ![newyear](gifs/newyear/fireworks.gif) |
| `halloween` | `halloween`, `spooky` | ![halloween](gifs/halloween/pumpkin.gif) |
| `hacktoberfest` | `hacktoberfest` | ![hacktoberfest](gifs/hacktoberfest/branch.gif) |
| `birthday` | `birthday`, `anniversary` | ![birthday](gifs/birthday/cake.gif) |

`welcome` also wins on `topic: title` when GitHub marks the author
`FIRST_TIME_CONTRIBUTOR` or `FIRST_TIMER` and the title did not match
another group. It reuses the tests and celebration loops — no extra art.
The comment adds `First contribution — welcome.` for those authors.

Conventional title types (`fix`, `feat`, `docs`, `test`, `refactor`)
win before mood keywords, so `feat: add party mode` still ships. The
seasonal groups are the exception and win first, so
`chore: happy new year` gets fireworks.

Aliases: `launch` → `ship`, `nailed-it` → `fix`, `nice-work` → `docs`,
`ci` / `high-five` → `tests`, `refactor` → `cleanup`, `first` → `welcome`,
`congrats` / `woo` → `party`, `cosmos` / `galaxy` → `space`,
`sparkle` → `magic`, `latte` → `coffee`, `bot` → `robot`,
`kapow` → `comic`, `sunshine` → `sunny`, `level-up` / `combo` → `game`,
`stickers` → `sticker`, `lets-go` / `fist-pump` → `yeah`,
`k8s` / `docker` → `devops`, `on-call` → `sre`, `testing` / `sdet` → `qa`,
`ux` / `figma` → `design`, `arch` → `architecture`, `swe` → `engineering`,
`js` / `react` → `frontend`, `jdk` → `java`, `py` → `python`,
`c++` → `cpp`, `go` / `gopher` → `golang`, `xmas` / `noel` → `christmas`,
`new-year` / `nye` → `newyear`, `spooky` → `halloween`,
`hacktober` → `hacktoberfest`, `anniversary` / `bday` → `birthday`.

`javascript` does not match `java`. Conventional `test` / `ci` still win
before `qa`. `feat: add python client` still ships.

## Inputs

| Input | Default | What it does |
| --- | --- | --- |
| `github-token` | `${{ github.token }}` | Posts the comment |
| `topic` | `title` | Group name, `title` to pick from the PR title and body, or `auto` for a random theme |
| `giphy-api-key` | empty | Optional. When set, try a G-rated Giphy GIF first |
| `gifs` | empty | Optional https image URLs (comma or newline). Merge only. One is picked, seeded by the pull request number |
| `gifs-path` | empty | Optional folder on the default branch of `.gif` / `.webp` / `.png` files. Listed via the GitHub API |
| `note` | empty | Optional extra line after the thank-you (Discord, docs). G-rated. Does not replace `message` |
| `message` | `Merged — thank you @{author}.` | `{author}` becomes `@login` so GitHub notifies them; `{authors}` adds up to five human co-authors (GitHub noreply `Co-authored-by` lines) and reviewers, on merge only |
| `locale` | `en` | Default thank-you and first-timer language (`en`, `es`, `de`, `fr`, `pt`, `uk`, `it`, `be`, `ja`). Unknown codes fall back to English. A pinned `message` wins |
| `closed-topic` / `closed-message` | `coffee` / closed thanks | Used when a pull request closes without a merge |
| `changes-topic` / `changes-message` | `yeah` / more-work line | Used when a reviewer asks for more work |
| `model` | empty | Optional chat model for the thank-you line only. GIF group stays from `topic` (`auto` is random, `title` is the map) |
| `model-api-key` | empty | Optional OpenAI-compatible key. Unset keeps the stdlib path |
| `model-base-url` | empty | Optional OpenAI-compatible API root |
| `rating` | `g` | Giphy rating when a key is set |

```yaml
- uses: YauhenBichel/merge-cheer@v1.10.0
  with:
    topic: welcome
    giphy-api-key: ${{ secrets.GIPHY_API_KEY }}
    message: "Shipped. Thank you @{authors}."
    # model: gpt-4o-mini
    # model-api-key: ${{ secrets.OPENAI_API_KEY }}
```

## Why this instead of a random Giphy Action

Most merge-GIF actions need a Giphy key and post whatever the API
returns. Merge Cheer works on a new repository with zero secrets, and
the fallback is a set of owned looping GIFs — not a pixel parrot.

## FAQ

### How do I stop it commenting on one pull request?

Add the label `no-cheer` or `skip-cheer`, or put `no-cheer` or `[skip cheer]`
in the title. Bot-authored pull requests are skipped by the example workflow.

### Does it send my data anywhere?

By default it calls only the GitHub API (to read the pull request and post one
comment). The comment links a GIF hosted in this repository. Two things are optional and off
until you set them. With `giphy-api-key`, it asks Giphy for a GIF. With `model`
and `model-api-key`, it sends the pull request title, a short excerpt of the
body, the author names and up to 20 changed file names to the model endpoint you
chose, to write one thank-you line.

### Does it need a Giphy key?

No. Without a key it uses the GIF groups that ship with the Action.

### Can it merge, approve or push?

No. It only comments. It does not check out the pull request.

### How is it different from other merge-GIF Actions?

See the section above: no Giphy key is needed, and the fallback GIFs are owned
by this project.

## Security

- The title is read from an environment variable, not interpolated into a shell.
- The action does not check out code.
- It only comments. It does not push, merge, or approve.

See [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

A good first change is another GIF in an existing group folder, or a
title keyword for a group, plus a test. If
[`good first issue`](https://github.com/YauhenBichel/merge-cheer/labels/good%20first%20issue)
is empty, open an issue first — see [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
python3 -m unittest discover -s tests -q
```

## Publish a release

Current release is `v1.10.0`. `@v1` now moves with each 1.x release, so
pinning it follows the line rather than freezing on the first tag. Listed on the [GitHub Marketplace](https://github.com/marketplace/actions/merge-cheer).
A reviewed Release is tests plus a human review — see [RELEASE.md](RELEASE.md).
Pushing a tag does not publish. Later releases update the existing listing.

The site is [yauhenbichel.github.io/merge-cheer](https://yauhenbichel.github.io/merge-cheer/).
The first Pages job 404s until you turn the site on in a browser:
**Settings → Pages → Build and deployment → Source → GitHub Actions**.
Then re-run the Pages workflow.

## Rebuild the GIFs

```bash
python3 -m pip install -r requirements-dev.txt
python3 scripts/make_gifs.py
```

Writes `gifs/<group>/<name>.gif`. Keep each file under 180 KB. A group
may hold several files; `alt.gif` is the same still with the pulse
inverted. Mood groups (`party`, `space`, `magic`, `coffee`, `robot`, `comic`,
`sunny`, `game`, `sticker`, `yeah`) each ship two original stills.

The seasonal groups have no still. They are drawn frame by frame
in [scripts/seasonal_art.py](scripts/seasonal_art.py), so the snow falls
and the fireworks open instead of one picture pulsing.

`ship/rocket.gif`, `fix/wrench.gif` and `celebration/trophy.gif` are drawn
the same way, in [scripts/motion_art.py](scripts/motion_art.py), and sit
next to the pulsing stills of those groups.

## License

[MIT](LICENSE). The GIFs are original stills animated for this Action.
See [NOTICE](NOTICE).

## Contributors

Thank you to everyone who has helped.

<!-- readme: contributors,bots/- -start -->
<p align="center">
  <a href="https://github.com/YauhenBichel" title="Yauhen Bichel" aria-label="Yauhen Bichel"><img src=".github/faces/YauhenBichel.svg" width="87" height="99" alt="Yauhen Bichel" /></a>
  <a href="https://github.com/Gambit-Checkmate" title="Checkmate" aria-label="Checkmate"><img src=".github/faces/Gambit-Checkmate.svg" width="66" height="75" alt="Checkmate" /></a>
  <a href="https://github.com/HeaTTap" title="HeaTTap" aria-label="HeaTTap"><img src=".github/faces/HeaTTap.svg" width="72" height="82" alt="HeaTTap" /></a>
  <a href="https://github.com/Jo-shreer" title="Jyoti Gupta" aria-label="Jyoti Gupta"><img src=".github/faces/Jo-shreer.svg" width="80" height="91" alt="Jyoti Gupta" /></a>
  <a href="https://github.com/Som0111" title="Soumya Padhi" aria-label="Soumya Padhi"><img src=".github/faces/Som0111.svg" width="63" height="72" alt="Soumya Padhi" /></a>
</p>
<!-- readme: contributors,bots/- -end -->

Filled from the GitHub contributors API (bots omitted). Live demo: [readme-contributors](https://github.com/YauhenBichel/readme-contributors#live-demo).

# Changelog

Notable changes to Merge Cheer. Releases and their full notes are on the
[releases page](https://github.com/YauhenBichel/merge-cheer/releases).

## Unreleased

- The model line is dropped when it names a person other than the
  pull request's people, a file that was not sent, or gives advice; the
  stdlib thank-you is posted instead (#108).
- The cheer line uses GitHub event facts it already had: the review text
  on a changes request, the merge size, and `merged_by`, who is now
  thanked with the authors. The stdlib merge line says how many files
  landed (#103).
- The stdlib thank-you names one or two words from the title, not up to
  eight. A language name (python, java) counts as weak, so a changed file
  name is used instead, with no "the" in front of a language. README.md
  shows as `README`. (#115)
- English stock lines sound more like a person when there is a hint:
  `Landed the login form — thank you @alice.`, `A bit more on the login
  form — you've got this @alice.`, `Closed the login form — thank you for
  the work @alice.` No hint keeps `Merged — thank you @alice.` Other
  locales and a pinned message are unchanged. (#117)
- The model's system prompt has a mood for each moment: glad on merge,
  supportive on changes requested (no review quotes, no reviewer ping),
  kind on close (no joke). Same JSON reply, same 60-token limit, same
  stdlib fallback. (#116)
- An empty `topic` now means `title` everywhere, also when `celebrate.py`
  is called with no topic. Before, an empty value fell back to the random
  `auto` pick. This changes the GIF for any repo that leaves `topic` unset.
  Set `topic: auto` to keep the random theme. The README says so. (#105)

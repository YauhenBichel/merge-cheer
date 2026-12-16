# Changelog

Notable changes to Merge Cheer. Releases and their full notes are on the
[releases page](https://github.com/YauhenBichel/merge-cheer/releases).

## Unreleased

- The model line is dropped when it names a person other than the
  pull request's people, a file that was not sent, or gives advice; the
  stdlib thank-you is posted instead (#108).
- The model's system prompt has a mood for each moment: glad on merge,
  supportive on changes requested (no review quotes, no reviewer ping),
  kind on close (no joke). Same JSON reply, same 60-token limit, same
  stdlib fallback. (#116)

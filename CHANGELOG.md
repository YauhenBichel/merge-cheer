# Changelog

Notable changes to Merge Cheer. Releases and their full notes are on the
[releases page](https://github.com/YauhenBichel/merge-cheer/releases).

## Unreleased

- The model line is dropped when it names a person other than the
  pull request's people, a file that was not sent, or gives advice; the
  stdlib thank-you is posted instead (#108).
- An empty `topic` now means `title` everywhere, also when `celebrate.py`
  is called with no topic. Before, an empty value fell back to the random
  `auto` pick. This changes the GIF for any repo that leaves `topic` unset.
  Set `topic: auto` to keep the random theme. The README says so. (#105)

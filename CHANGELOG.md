# Changelog

Release notes for tagged versions are on
[GitHub Releases](https://github.com/YauhenBichel/merge-cheer/releases).

## Unreleased

- An empty `topic` now means `title` everywhere, also when `celebrate.py`
  is called with no topic. Before, an empty value fell back to the random
  `auto` pick. This changes the GIF for any repo that leaves `topic` unset.
  Set `topic: auto` to keep the random theme. The README says so. (#105)

# Changelog

Release notes for tagged versions are on
[GitHub Releases](https://github.com/YauhenBichel/merge-cheer/releases).

## Unreleased

- The stdlib thank-you names one or two words from the title, not up to
  eight. A language name (python, java) counts as weak, so a changed file
  name is used instead, with no "the" in front of a language. README.md
  shows as `README`. (#115)
- English stock lines sound more like a person when there is a hint:
  `Landed the login form — thank you @alice.`, `A bit more on the login
  form — you've got this @alice.`, `Closed the login form — thank you for
  the work @alice.` No hint keeps `Merged — thank you @alice.` Other
  locales and a pinned message are unchanged. (#117)

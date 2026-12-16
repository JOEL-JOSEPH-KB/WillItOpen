# Contributing to WillItOpen

First pull request? You're welcome here. Pick a [good first issue](https://github.com/JOEL-JOSEPH-KB/WillItOpen/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) or open a small issue with a reproducible example. If you're planning a larger change, outline it first so others can coordinate.

## Make a change

1. Fork the repository and clone your fork. Create a branch with `git switch -c fix/short-description`.
2. Reproduce the problem using fictional data. Never post real answers, credentials, personal paths or private archives.
3. Make one focused change. Add a regression test for a bug fix. Documentation and accessibility improvements are welcome too.

## Check your work

Use Python 3.11 or newer. Run these commands from the project root.

```sh
python -m unittest discover -s tests -v
python -m willitopen examples/portable --strict
python -m willitopen . --json
```

For a new check, add a tiny failing example and a similar valid example in `tests/test_scan.py`. Explain any false positives you expect. For browser changes, start `python -m willitopen`, try the sample and confirm that severity filters and search still work. Never execute the project under inspection.

## Open a pull request

Push your branch to your fork and open a pull request against main. Include the issue number, what changed and the checks you ran. Mention any change to permissions, storage, compatibility or data handling. Keep examples local and avoid new runtime dependencies.

Review the work respectfully. Explain disagreements with concrete examples and give first-time contributors room to ask questions. By submitting a contribution you agree to make it available under the project's [MIT licence](LICENSE). You retain copyright in your work.

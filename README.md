# WillItOpen

**It works on your machine. What about the person opening your ZIP?**

A notebook points to a CSV on your desktop. A figure loads on Windows but disappears on Linux. Your collaborator gets halfway through the README and hits a missing file. WillItOpen catches common handoff problems before you send the project.

[Download ZIP](https://github.com/JOEL-JOSEPH-KB/WillItOpen/archive/refs/heads/main.zip) · [Contribute](CONTRIBUTING.md) · [Report a bug](https://github.com/JOEL-JOSEPH-KB/WillItOpen/issues/new/choose) · [MIT licence](LICENSE)

## Try it in a minute

Extract the ZIP, open a terminal beside `pyproject.toml` and run this with Python 3.11 or newer. There are no third-party runtime dependencies.

```sh
python -m willitopen
```

Choose **Try a sample** in the browser. The three-file demo shows how a perfectly ordinary project breaks in transit.

| Finding | Why it matters | Suggested fix |
| --- | --- | --- |
| `Data/trial.csv` in analysis.py | The actual folder is lowercase | Use `data/trial.csv` |
| Missing `notes.md` | A README link leads nowhere | Include the file or correct the link |
| Undeclared `pandas` import | A fresh environment might lack a dependency | Check the dependency list |

Drop your own ZIP or choose a folder. Filter findings, review the suggested fixes and save JSON. Use the CLI below for a standalone HTML report. Press Ctrl+C in the terminal to stop the local server.

**Your files stay on your machine.** The scanner reads supported text without running project code or extracting archives. A clean report still needs a real test on a second machine.

## Bring us a project that breaks

Found a false alarm? A path we missed? Recreate it with a tiny fictional example. [Browse good first issues](https://github.com/JOEL-JOSEPH-KB/WillItOpen/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) or [read the contribution guide](CONTRIBUTING.md). We welcome first-time contributors, especially people who share notebooks, teaching materials and research data.

## CLI and CI

    python -m willitopen path/to/project
    python -m willitopen submission.zip --html review.html
    python -m willitopen path/to/project --json --strict
    python -m unittest discover -s tests -v

Use a new filename for HTML output. Exit 0 means no reported errors, 1 means errors or truncated findings, and 2 means invalid input or CLI usage. With --strict warnings also return 1. Optional installation via pip install . adds the willitopen command. Use --no-browser without a source for a URL you can open yourself.

## Coverage

| Check | What to look for |
| --- | --- |
| Archive and folder names | Windows reserved names, long paths, case and Unicode conflicts, duplicated ZIP files and unsafe paths |
| References | Missing files, exact capitalization, absolute or escaping paths, working directory assumptions and possible replacements by filename |
| Python | Literal arguments to common file readers, selected pathlib calls, imports compared with standard library, local modules, requirements.txt and PEP 621 dependencies |
| Notebooks and web | Python cells, Markdown inline links, HTML resource attributes and CSS URLs |
| Sharing | Files above 100 MiB, symbolic links and selected filenames that may contain private information |

The browser sends the selected ZIP or folder metadata and supported text to the local Python process. No external service is used. Reports can include private names and path literals. Review before distributing.

## Limits

This is a static review. It cannot guarantee that a project runs. Dynamic references, generated inputs, environment markers, alternate package names and extensionless routes can cause misses or false alarms. Relative references are first checked beside the source file. A root-relative web URL may work on a deployed server. Notebook line numbers are cell-relative. Dependencies are checked project-wide. External URLs are never fetched.

For best fidelity use the CLI on a directory. Browser folder selection can omit links and hidden files, normalize text encoding or expose linked files as regular files. The CLI skips symbolic links and typical environment/cache folders. Binary contents and nested archives are not inspected. The scanner reads at most 10,000 file entries, 2 MB per text file and 32 MB of text overall. The report keeps up to 1,500 findings. Web requests are limited to 64 MB. Use ordinary trusted project archives. Resource limits are not a sandbox.



## Licence

[MIT](LICENSE) © 2026 Joel Joseph K B and contributors. You can use, modify and redistribute this project with the copyright and licence notice included.


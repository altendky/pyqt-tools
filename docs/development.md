# Development

Install the repository tools with `mise install --locked` and run
`pre-commit run --all-files` before pushing. Building and testing the packages
needs Qt and the build platforms, so CI does those. The Qt, PyQt, Python and
platform versions that CI builds and tests are set in `.github/ci-config.json`.

## History

The packages were developed in the separate qt-applications, qt-tools and
pyqt-plugins repositories until their full histories were merged in here.
Package tags are prefixed with the directory name, such as `qt-tools-v1.3`. To
view a file's history from before the move, pass both paths:

```sh
git log -- packages/qt-tools/setup.py setup.py
```

## qt-applications contents

See [what qt-applications includes](qt-applications.md), and why.

## Releases

Releases are made through pull requests opened with `mise run release`, for
example `mise run release qt-tools=1.4`. CI then tags, publishes, and opens a
pull request for the next development versions. See
[the release process](release.md).

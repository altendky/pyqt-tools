# What qt-applications includes

qt-applications provides Qt's applications, such as Designer, Linguist and
`qml`, for the other packages.  They should work as they would from Qt's own
install, so the wheels include what a Qt install provides for running them, and
leave out what is only for building against Qt.

The build in `packages/qt-applications/_build.py` installs Qt with
`aqt install-qt`, using its default archives for the Qt version in
`.github/ci-config.json`.  Modules outside those archives aren't included.
Qt 5's default archives include its add-on modules, such as Qt3D, Location and
Multimedia, while Qt 6's don't.

## Included

- Applications: every program in Qt's `bin`, and in `libexec` for Qt 6 on
  Linux and macOS, apart from Qt's build-system scripts.  On macOS, the `.app`
  bundles.
- Plugins: every plugin.
- QML modules: every module in Qt's `qml`.
- Translations: every `.qm` file.
- Linguist's phrase books.
- The Qt libraries all of these use.  They are found with `ldd` on Linux and
  `windeployqt` on Windows.  On macOS, all of Qt's `lib` is included.

## Left out

- Files for building against Qt: headers, CMake, pkg-config, `.prl` and `.la`
  files, metatypes, static and import libraries, `mkspecs`, and build
  objects.  Build tools such as `qmake` and `qt-cmake` are included with the
  other programs, but can't build against Qt without these.
- Debug builds and symbols: Windows debug libraries, `.pdb` files and `.dSYM`
  bundles.
- Documentation and examples, so Assistant has no Qt documentation to show.
- QtWebEngine and anything using it.  It isn't in aqt's default archives, and
  has been left out since 2017 without a recorded reason.  Its size would
  likely push the macOS wheels past PyPI's limit.
- System libraries.  Only files from the Qt install are included, so plugins
  that use system libraries, such as OpenGL, GTK, CUPS, GStreamer, or
  PulseAudio for Qt 5's Multimedia, work where the system has them.

## Size

PyPI limits each project's file size and total size.  qt5-applications and
qt6-applications may upload files up to 200 MiB, and each project has 10 GiB in
total.  CI checks wheels against the file limits, with the limits kept in
`scripts/release.py`.  A wheel getting too large is a reason to revisit this,
rather than to leave things out one at a time.

## Tests

The qt-applications tests check representative parts of this: that Designer
shows a window on Wayland and finds its plugins, that Qt has OpenGL on X11, that
`qml`, `qmltestrunner` and `qmllint` can use the QML modules, that the phrase
books are included, and that no development files are.

## History

Linux and macOS used to include only the `platforms` and `sqldrivers` plugins,
and no wheels included QML modules, though Windows wheels did briefly in 2019.
That left Designer without a window on Wayland, and without many image
formats, and the QML tools unable to load most QML (#237, #240, #241).

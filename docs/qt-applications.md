# What qt-applications includes

qt-applications provides Qt's applications, such as Designer, Linguist and
`qml`, for the other packages.  They should work as they would from Qt's own
install, so the wheels include what a Qt install provides for running them, and
leave out what is only for building against Qt.

The build in `packages/qt-applications/_build.py` installs Qt with
`aqt install-qt`, for the Qt version in `.github/ci-config.json`, with every
add-on module aqt offers apart from QtWebEngine.  Qt 6's Qt3D and Location
are in parts of Qt's repository that aqt doesn't install from, so they aren't
included.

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
- QtWebEngine and anything using it.  It has been left out since 2017,
  without a recorded reason at the time.  Now its size is the reason: Qt 6's
  macOS archives for it alone are 153 MiB, compressed, which would take the
  wheel past PyPI's limit.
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

The build used aqt's default archives from 2020.  For Qt 5 they include most
of Qt's modules, but Qt 6 moved most of them to optional add-ons, so the Qt 6
wheels had much less of Qt than the Qt 5 ones until the add-ons were included
(#246).

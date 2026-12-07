# What qt-applications includes

qt-applications provides Qt's applications, such as Designer, Linguist and
`qml`, for the other packages.  They should work as they would from Qt's own
install, so the wheels include what a Qt install provides for running them, and
leave out what is only for building against Qt.

## Qt modules

The applications are for people writing PyQt and PySide applications, so they
should handle whatever those applications can use.  Designer should open
their images, and `qml`, `qmllint` and `qmlls` should handle their QML.  So
the wheels include the Qt modules that PyQt or PySide provides, including
their separate packages such as PyQt6-Charts.  That's Qt's default install,
and nearly all of its add-on modules.

The add-on modules neither provides are left out: gRPC and Protobuf, OpenAPI,
Task Tree and the QML language server library for Qt 6, and the WebGL
platform plugin for Qt 5.  QtWebEngine is left out too, for its size.

The build in `packages/qt-applications/_build.py` installs Qt with
`aqt install-qt`, for the Qt version in `.github/ci-config.json`, and those
add-on modules.  Qt 6 keeps Qt3D and Location in their own parts of Qt's
repository, which aqt doesn't install from, so the build downloads them
itself.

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

Qt 6's macOS binaries are universal, for both Intel and Apple Silicon, which
made the Qt 6 macOS wheel 277 MB with these modules.  So there are separate
macOS wheels for each architecture, each keeping only its architecture's
binaries.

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

The build used aqt's default archives from 2020, without choosing which
modules on purpose.  For Qt 5 they include most of Qt's modules, but Qt 6
moved most of them to optional add-ons.  Including the modules PyQt and
PySide provide makes the Qt 5 and Qt 6 wheels alike (#246).

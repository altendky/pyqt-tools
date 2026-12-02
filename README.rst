==========
pyqt-tools
==========

This repository holds four packages that together provide Qt Designer and the
other Qt tools for use with PyQt.  Each package is built and published to PyPI
separately, for both Qt 5 and Qt 6.

.. list-table::
   :header-rows: 1

   * - Directory
     - PyPI packages
     - Purpose
   * - `packages/qt-applications`_
     - qt5-applications, qt6-applications
     - The Qt applications themselves
   * - `packages/qt-tools`_
     - qt5-tools, qt6-tools
     - Wrappers for running the Qt applications
   * - `packages/pyqt-plugins`_
     - pyqt5-plugins, pyqt6-plugins
     - The PyQt Designer and QML plugins
   * - `packages/pyqt-tools`_
     - pyqt5-tools, pyqt6-tools
     - Wrappers for Designer and QML tools, with the PyQt plugins enabled by
       the optional ``plugins`` extra

Each package depends on the one listed above it, except that pyqt-tools
depends on pyqt-plugins only through its ``plugins`` extra.  Most users want
pyqt5-tools or pyqt6-tools; see `packages/pyqt-tools`_ for the supported Qt,
Python and platform versions, installation and usage.

Maintenance is hopeful rather than scheduled, so new Qt, PyQt and Python
versions can take a while to arrive.  If you need one that hasn't been
released yet, please `open an issue`_.

These packages were previously developed in the separate qt-applications,
qt-tools, and pyqt-plugins repositories.

Licensing differs between packages; see the ``COPYING`` file in each package
directory.

Notes for working on the packages are in `docs/development.md`_.

.. _`packages/qt-applications`: packages/qt-applications
.. _`packages/qt-tools`: packages/qt-tools
.. _`packages/pyqt-plugins`: packages/pyqt-plugins
.. _`packages/pyqt-tools`: packages/pyqt-tools
.. _`docs/development.md`: docs/development.md
.. _`open an issue`: https://github.com/altendky/pyqt-tools/issues

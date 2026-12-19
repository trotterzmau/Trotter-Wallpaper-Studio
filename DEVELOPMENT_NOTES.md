# Development notes

The supplied v2.1 package reports a successful Python `py_compile` syntax check.

The following were not runtime-tested in the build environment and should be verified on Windows:
- Qt GUI rendering and interactions.
- System tray integration and taskbar icon.
- Windows startup registry behavior.
- Live Wallhaven API/network search and image downloads.
- Windows wallpaper application through the desktop wallpaper API.

Please test these behaviors on the target Windows configuration before publishing a release binary.

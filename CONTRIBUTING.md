# Contributing

Thanks for your interest in Trotter Wallpaper Studio!

## Reporting bugs

When opening an issue, include:

- Windows version.
- Python version (if running from source).
- Number of monitors, their resolutions and orientation.
- Selected application mode (SPAN, CUSTOM SPAN or INDEPENDENT).
- Exact steps to reproduce the issue.
- Error text or a screenshot, if available.

Do not include personal files, private paths or sensitive information in screenshots or logs.

## Suggesting features

Explain the use case and the expected behavior. For multi-monitor features, include the monitor layout and resolutions involved.

## Pull requests

- Keep changes focused.
- Preserve the existing interface unless a UI change is part of the request.
- Avoid committing generated folders such as `build/`, `dist/`, `__pycache__/` or virtual environments.
- Test changes on Windows where possible.
- Update the README when user-facing behavior changes.

## Testing note

A successful Python syntax check is not a substitute for testing the Qt interface, Windows system tray, startup behavior, display detection or wallpaper application on a real Windows system.

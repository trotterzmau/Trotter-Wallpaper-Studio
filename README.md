# Trotter Wallpaper Studio

**A multi-monitor wallpaper manager for Windows.**

Trotter Wallpaper Studio helps you arrange, customize, preview, save and apply wallpapers across multiple displays — including mixed landscape, ultrawide and portrait setups.

<p align="center">
  <img src="app_icon.ico" alt="Trotter Wallpaper Studio icon" width="96">
</p>

> **Current package:** v2.1  
> **Platform:** Windows 10 / 11  
> **Project status:** Active development  
> **License:** PolyForm Noncommercial 1.0.0

## Features

### Multi-monitor layouts

- **SPAN MODE** — one continuous wallpaper across the virtual desktop.
- **CUSTOM SPAN** — combine the two landscape displays and keep another display independent.
- **INDEPENDENT MODE** — configure a separate wallpaper for each detected monitor.

### Wallpaper editing

- Live multi-monitor preview.
- Zoom and X/Y positioning.
- Fit and Fill options.
- Rotation and horizontal/vertical flip.
- Sharpening.
- Select a monitor directly in the preview in Independent Mode; drag to reposition its image.

### Auto Suggest Wallpaper

Search Wallhaven from inside the application:

- Uses the detected target display dimensions to guide the search.
- Shows wallpaper previews in the application.
- Downloads the selected image and loads it into the current editor target.
- Requires an internet connection. Results depend on Wallhaven API availability and network access.

### Profiles and session recovery

- Save, load and delete named wallpaper profiles.
- Profiles retain the selected layout and display-specific image adjustments.
- The current session is saved automatically.
- Wallpaper files loaded into the app are copied into its managed Assets folder so the app does not depend on the original file location.

### Windows integration

- Optional minimize-to-tray behavior (off by default).
- System tray menu for restoring the app, applying the current wallpaper and exiting.
- Optional Start with Windows setting.
- PNG output for lossless wallpaper rendering.

## Screenshots

Screenshots are not included in this repository yet. Add real captures from the application to `screenshots/` and uncomment or update the examples below.

<!--
![Main window](screenshots/main-interface.png)
![Independent mode](screenshots/independent-mode.png)
![Wallpaper search](screenshots/wallpaper-search.png)
-->

## Installation

### Requirements

- Windows 10 or Windows 11.
- Python 3.10 or newer.
- Internet connection for Wallhaven search and downloads.

### Run from source

1. Download this repository using **Code → Download ZIP**, or clone it:
   ```bash
   git clone https://github.com/YOUR-USERNAME/Trotter-Wallpaper-Studio.git
   cd Trotter-Wallpaper-Studio
   ```
2. Make sure Python is installed and added to `PATH`.
3. Double-click `run.bat`.

The launcher creates/uses a local virtual environment, installs the packages listed in `requirements.txt`, and starts the application.

You can also start it manually:

```bash
python -m pip install -r requirements.txt
python main.py
```

## First-time setup

1. Launch the application.
2. Check that the detected monitor arrangement matches Windows Display Settings.
3. Select the layout mode that matches the way you want wallpapers assigned.
4. Load an image or open **Auto Suggest Wallpaper** to search online.
5. Adjust the image using zoom, position, fit/fill and transform controls.
6. Use the preview to verify the result.
7. Save a profile before trying a different desktop arrangement.
8. Apply the wallpaper when you are happy with the result.

## Choosing a layout mode

| Mode | Use it when |
| --- | --- |
| SPAN MODE | You want one continuous image across all displays. |
| CUSTOM SPAN | You want the landscape displays combined and another display handled separately. |
| INDEPENDENT MODE | You want different images or adjustments on individual displays. |

**Tip:** For the sharpest result, choose source images at least as large as the target display resolution. Upscaling a small image cannot restore missing detail.

## Profiles

Profiles are useful when you want to switch between desktop themes or safely experiment.

- Select **Save profile** and enter a name to store the current setup.
- Select a saved profile and choose **Load profile** to restore it.
- Use **Delete** to remove a profile you no longer need.

Profiles and the active session use the application's managed image assets. Do not manually delete files from the application data folder while you rely on saved profiles.

## Building a Windows executable

1. Open the project folder on Windows.
2. Double-click `build_exe.bat`.
3. When the build completes, find the executable in the `dist` folder.

The build script uses PyInstaller. The executable must be built and tested on Windows; this repository does not include a prebuilt binary.

## Where application data is stored

The app stores its local data under:

```text
%APPDATA%\TrotterWallpaperStudio\
```

Typical contents:

```text
TrotterWallpaperStudio/
├── Assets/       # Managed wallpaper images
├── Profiles/     # Saved profile JSON files
└── session.json  # Automatically saved current session
```

Back up this folder if you want to preserve your profiles and managed images when moving to another Windows installation.

## Troubleshooting

### The app does not start

- Confirm Python 3.10+ is installed and available in `PATH`.
- Run `run.bat` from the project folder and read any error printed in the console.
- If dependencies are missing, run `python -m pip install -r requirements.txt`.

### Wallpaper search returns no results

- Check your internet connection.
- Try a less restrictive search phrase or another target monitor.
- Wallhaven's API or network access may be temporarily unavailable.
- Search results are provided by Wallhaven; the app cannot guarantee that every query returns matches.

### The system tray icon is not visible

- Windows may place background icons in the hidden-icons area of the taskbar.
- Check the taskbar's hidden-icons menu and Windows notification-area settings.
- Keep **Minimize to tray** disabled if you prefer the normal window to remain visible when minimized/closed.

### The applied wallpaper does not match the preview

- Confirm the display arrangement and scaling in Windows Display Settings.
- Check that the selected mode matches the intended monitor layout.
- Try applying again after Windows has finished detecting all displays.

## Known limitations

- The CUSTOM SPAN layout is designed around two landscape displays and a separate portrait display; arbitrary monitor topologies may require further refinement.
- Windows GUI, system tray, startup integration, live Wallhaven requests and wallpaper application should be tested on the target Windows machine.
- Online search requires access to Wallhaven.
- PNG output avoids additional JPEG compression, but cannot restore detail already lost in a low-resolution or compressed source image.

## Dependencies

- [PySide6](https://pypi.org/project/PySide6/)
- [Pillow](https://pypi.org/project/Pillow/)
- [comtypes](https://pypi.org/project/comtypes/)
- [PyInstaller](https://pypi.org/project/pyinstaller/) — used by the executable build script.

## Support the project

If Trotter Wallpaper Studio is useful to you, you can support its continued development through GitHub Sponsors.

Use the **Sponsor** button at the top of this repository once GitHub Sponsors is enabled for the maintainer account. Sponsorship is voluntary and does not purchase a commercial license or additional usage rights.

## Contributing

Bug reports, feature suggestions and pull requests are welcome. Before submitting a change:

1. Describe the problem or improvement clearly.
2. Keep changes focused and avoid unrelated UI redesigns.
3. Test on Windows where possible, especially monitor detection, tray behavior and wallpaper application.
4. Include screenshots or steps to reproduce UI issues.

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License and commercial use

Trotter Wallpaper Studio is provided under the **PolyForm Noncommercial License 1.0.0**.

- Personal, hobby, educational and other permitted noncommercial use is allowed under the license.
- Commercial use, including selling the software or offering it as part of a commercial product or service, is not permitted without separate written permission from the copyright holder.
- Redistribution and modifications must follow the license terms and retain the required notices.

For commercial licensing or other permissions, contact the project owner through the GitHub profile.

This is source-available software, not an OSI-approved open-source license. See [LICENSE](LICENSE) and the [official license text](https://polyformproject.org/licenses/noncommercial/1.0.0).

---

**TROTTER** — Trotter Wallpaper Studio

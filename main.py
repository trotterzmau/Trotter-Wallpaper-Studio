
import sys, os, ctypes, winreg, json, shutil, hashlib, urllib.request, urllib.parse
from pathlib import Path
from PIL import Image, ImageOps, ImageFilter
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPixmap, QImage, QPainter, QColor, QPen, QAction, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QFileDialog,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QDoubleSpinBox,
    QSpinBox, QComboBox, QCheckBox, QFrame, QMessageBox, QGroupBox,
    QScrollArea, QSizePolicy, QSystemTrayIcon, QMenu, QStyle, QInputDialog, QDialog, QDialogButtonBox
)
from PySide6.QtGui import QGuiApplication

APP_NAME = "Trotter Wallpaper Studio"
APP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE = "TrotterWallpaperStudio"

def make_app_icon():
    """Create a crisp purple T icon for the window, taskbar and system tray."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#17131f"))
    painter.drawRoundedRect(2, 2, 60, 60, 15, 15)
    painter.setBrush(QColor("#8b5cf6"))
    painter.drawRoundedRect(10, 11, 44, 10, 4, 4)
    painter.drawRoundedRect(27, 18, 10, 36, 4, 4)
    painter.setBrush(QColor("#e879f9"))
    painter.drawEllipse(43, 42, 9, 9)
    painter.end()
    return QIcon(pix)

def windows_screens():
    """
    Return physical-pixel monitor rectangles from Win32.
    Qt's QScreen.geometry() can be DPI-scaled logical coordinates; Windows
    wallpaper SPAN uses the physical virtual-desktop coordinate space.
    """
    if os.name != "nt":
        screens = []
        for i, s in enumerate(QGuiApplication.screens()):
            g = s.geometry()
            screens.append({
                "name": s.name() or f"Monitor {i+1}",
                "x": g.x(), "y": g.y(), "w": g.width(), "h": g.height(),
                "primary": s == QGuiApplication.primaryScreen()
            })
        return screens

    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG), ("top", wintypes.LONG),
            ("right", wintypes.LONG), ("bottom", wintypes.LONG)
        ]

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", wintypes.WCHAR * 32)
        ]

    monitors = []
    MONITORINFOF_PRIMARY = 1
    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
        ctypes.POINTER(RECT), wintypes.LPARAM
    )

    def callback(hmonitor, hdc, lprect, lparam):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            device = info.szDevice.rstrip("\x00")
            # Read the active Windows display mode for rotation and refresh rate.
            class DEVMODEW(ctypes.Structure):
                _fields_ = [
                    ("dmDeviceName", wintypes.WCHAR * 32),
                    ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
                    ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
                    ("dmFields", wintypes.DWORD),
                    ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                    ("dmDisplayOrientation", wintypes.DWORD),
                    ("dmDisplayFixedOutput", wintypes.DWORD),
                    ("dmColor", wintypes.SHORT), ("dmDuplex", wintypes.SHORT),
                    ("dmYResolution", wintypes.SHORT), ("dmTTOption", wintypes.SHORT),
                    ("dmCollate", wintypes.SHORT), ("dmFormName", wintypes.WCHAR * 32),
                    ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                    ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                    ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                    ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                    ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                    ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                    ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)
                ]
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(DEVMODEW)
            rotation_map = {0: 0, 1: 90, 2: 180, 3: 270}
            rotation, refresh = 0, None
            if user32.EnumDisplaySettingsW(device, -1, ctypes.byref(dm)):
                rotation = rotation_map.get(int(dm.dmDisplayOrientation), 0)
                if 20 <= int(dm.dmDisplayFrequency) <= 1000:
                    refresh = int(dm.dmDisplayFrequency)
            # Effective Windows DPI scaling, where supported.
            scale_percent = None
            try:
                dpi_x, dpi_y = wintypes.UINT(), wintypes.UINT()
                shcore = ctypes.windll.shcore
                if shcore.GetDpiForMonitor(hmonitor, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y)) == 0:
                    scale_percent = round(dpi_x.value / 96 * 100)
            except Exception:
                pass
            width, height = int(r.right-r.left), int(r.bottom-r.top)
            monitors.append({
                "name": device,
                "x": int(r.left), "y": int(r.top), "w": width, "h": height,
                "primary": bool(info.dwFlags & MONITORINFOF_PRIMARY),
                "rotation": rotation,
                "refresh_hz": refresh,
                "scale_percent": scale_percent,
                "orientation": "Landscape" if width >= height else "Portrait"
            })
        return True

    cb = callback_type(callback)
    if not user32.EnumDisplayMonitors(0, 0, cb, 0) or not monitors:
        raise ctypes.WinError()
    monitors.sort(key=lambda m: (m["x"], m["y"]))
    return monitors


def apply_wallpaper_per_monitor(image, screens, output_dir):
    """
    Save an exact crop for each physical monitor and apply it using the modern
    IDesktopWallpaper COM API. Each output image is exactly that monitor's
    physical resolution, so Windows does not need to span/scale a single image.
    """
    if os.name != "nt":
        raise RuntimeError("Applying wallpapers is supported on Windows only.")

    try:
        import comtypes
        from comtypes import GUID, IUnknown, COMMETHOD, HRESULT
        from ctypes import wintypes
    except ImportError as exc:
        raise RuntimeError(
            "The Windows COM helper is missing. Install the requirements again."
        ) from exc

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG), ("top", wintypes.LONG),
            ("right", wintypes.LONG), ("bottom", wintypes.LONG)
        ]

    class IDesktopWallpaper(IUnknown):
        _iid_ = GUID("{B92B56A9-8B55-4E14-9A89-0199BBB6F93B}")
        _methods_ = [
            COMMETHOD([], HRESULT, "SetWallpaper",
                      (["in"], wintypes.LPCWSTR, "monitorID"),
                      (["in"], wintypes.LPCWSTR, "wallpaper")),
            COMMETHOD([], HRESULT, "GetWallpaper",
                      (["in"], wintypes.LPCWSTR, "monitorID"),
                      (["out"], ctypes.POINTER(wintypes.LPWSTR), "wallpaper")),
            COMMETHOD([], HRESULT, "GetMonitorDevicePathAt",
                      (["in"], wintypes.UINT, "monitorIndex"),
                      (["out"], ctypes.POINTER(wintypes.LPWSTR), "monitorID")),
            COMMETHOD([], HRESULT, "GetMonitorDevicePathCount",
                      (["out"], ctypes.POINTER(wintypes.UINT), "count")),
            COMMETHOD([], HRESULT, "GetMonitorRECT",
                      (["in"], wintypes.LPCWSTR, "monitorID"),
                      (["out"], ctypes.POINTER(RECT), "displayRect")),
            COMMETHOD([], HRESULT, "SetBackgroundColor",
                      (["in"], wintypes.DWORD, "color")),
            COMMETHOD([], HRESULT, "GetBackgroundColor",
                      (["out"], ctypes.POINTER(wintypes.DWORD), "color")),
            COMMETHOD([], HRESULT, "SetPosition",
                      (["in"], ctypes.c_int, "position")),
        ]

    # IDesktopWallpaper is a Windows 8+ API. 0 = Center, 1 = Tile,
    # 2 = Stretch, 3 = Fit, 4 = Fill, 5 = Span.
    # Initialize COM for this GUI thread (safe if already initialized).
    try:
        comtypes.CoInitialize()
    except Exception:
        pass

    from comtypes.client import CreateObject
    desktop = CreateObject(
        GUID("{C2CF3110-460E-4FC1-B9D0-8A1C0C9CC4BD}"),
        interface=IDesktopWallpaper
    )

    minx = min(s["x"] for s in screens)
    miny = min(s["y"] for s in screens)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # The incoming image is the full virtual desktop composition. Crop exact
    # monitor rectangles from it; the canvas uses physical-pixel dimensions.
    if image.size != (
        max(s["x"] + s["w"] for s in screens) - minx,
        max(s["y"] + s["h"] for s in screens) - miny
    ):
        raise RuntimeError("Composed wallpaper dimensions do not match the detected virtual desktop.")

    # Set exact per-monitor images. COM monitor IDs are enumerated by Windows;
    # match them to the monitor rectangles returned by the same API.
    # comtypes automatically unwraps [out] parameters and returns them from
    # the method call. Do not pass ctypes.byref() for these output arguments:
    # doing so produces "call takes exactly 1 arguments (2 given)".
    count_result = desktop.GetMonitorDevicePathCount()
    count_value = int(count_result[0] if isinstance(count_result, tuple) else count_result)

    monitor_ids = []
    for i in range(count_value):
        monitor_result = desktop.GetMonitorDevicePathAt(i)
        monitor_id = monitor_result[0] if isinstance(monitor_result, tuple) else monitor_result
        if isinstance(monitor_id, bytes):
            monitor_id = monitor_id.decode(errors="replace")
        monitor_ids.append(str(monitor_id))

    if len(monitor_ids) != len(screens):
        raise RuntimeError(
            f"Windows reports {len(monitor_ids)} monitor(s), but the editor detected {len(screens)}."
        )

    # Query each COM monitor's physical rectangle and pair it with the editor's
    # screen rectangle, independent of enumeration order.
    com_rects = []
    for mid in monitor_ids:
        rect_result = desktop.GetMonitorRECT(mid)
        r = rect_result[0] if isinstance(rect_result, tuple) else rect_result
        com_rects.append((mid, (int(r.left), int(r.top),
                                int(r.right-r.left), int(r.bottom-r.top))))

    used = set()
    for screen in screens:
        target = (screen["x"], screen["y"], screen["w"], screen["h"])
        match_index = next(
            (i for i, (_, rect) in enumerate(com_rects)
             if i not in used and rect == target),
            None
        )
        if match_index is None:
            raise RuntimeError(
                "Could not match a detected display to Windows' wallpaper monitor list. "
                "Refresh monitor detection and try again."
            )
        used.add(match_index)
        monitor_id, _ = com_rects[match_index]
        left = screen["x"] - minx
        top = screen["y"] - miny
        crop = image.crop((left, top, left + screen["w"], top + screen["h"])).convert("RGB")
        target_path = output_dir / f"monitor_{match_index+1}.png"
        crop.save(target_path, format="PNG", optimize=False)
        desktop.SetWallpaper(monitor_id, str(target_path))

    # Each monitor image is already its exact native size. Center avoids an
    # additional Fill crop by Explorer; it also preserves the editor composition.
    desktop.SetPosition(0)

class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(180, 140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.pixmap = None
        self.screens = []
        self.drag_start = None
        self.drag_origin = None
        self.on_drag = None
        self.on_select = None
        self._press_pos = None
        self._did_drag = False
        self.selected_index = 0

    def set_selected_index(self, index):
        self.selected_index = max(0, int(index))
        self.update()

    def _monitor_at(self, point):
        if not self.screens:
            return None
        minx = min(s["x"] for s in self.screens)
        miny = min(s["y"] for s in self.screens)
        maxx = max(s["x"] + s["w"] for s in self.screens)
        maxy = max(s["y"] + s["h"] for s in self.screens)
        vw, vh = maxx - minx, maxy - miny
        margin = 24
        scale = min((self.width()-2*margin)/vw, (self.height()-2*margin)/vh)
        ox = (self.width()-vw*scale)/2
        oy = (self.height()-vh*scale)/2
        px, py = point.x(), point.y()
        for i, s in enumerate(self.screens):
            x = ox + (s["x"]-minx)*scale
            y = oy + (s["y"]-miny)*scale
            w, h = s["w"]*scale, s["h"]*scale
            if x <= px <= x+w and y <= py <= y+h:
                return i
        return None

    def set_content(self, pixmap, screens):
        self.pixmap, self.screens = pixmap, screens
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101116"))
        if not self.screens:
            p.setPen(QColor("#858797"))
            p.drawText(self.rect(), Qt.AlignCenter, "Connect or detect your monitors")
            return
        minx = min(s["x"] for s in self.screens)
        miny = min(s["y"] for s in self.screens)
        maxx = max(s["x"] + s["w"] for s in self.screens)
        maxy = max(s["y"] + s["h"] for s in self.screens)
        vw, vh = maxx-minx, maxy-miny
        margin = 24
        scale = min((self.width()-2*margin)/vw, (self.height()-2*margin)/vh)
        ox = (self.width()-vw*scale)/2
        oy = (self.height()-vh*scale)/2
        for i, s in enumerate(self.screens):
            x = ox + (s["x"]-minx)*scale
            y = oy + (s["y"]-miny)*scale
            w, h = s["w"]*scale, s["h"]*scale
            p.fillRect(int(x), int(y), max(1,int(w)), max(1,int(h)), QColor("#20232d"))
            if self.pixmap and not self.pixmap.isNull():
                # preview image is already a complete virtual-desktop composition
                p.drawPixmap(int(x), int(y), int(w), int(h), self.pixmap,
                             int((s["x"]-minx)*self.pixmap.width()/vw),
                             int((s["y"]-miny)*self.pixmap.height()/vh),
                             max(1,int(s["w"]*self.pixmap.width()/vw)),
                             max(1,int(s["h"]*self.pixmap.height()/vh)))
            if i == self.selected_index:
                p.setPen(QPen(QColor("#269BFF"), 4.0))
            else:
                p.setPen(QPen(QColor("#777B91"), 1.2))
            p.drawRect(int(x)+1, int(y)+1, max(1,int(w)-2), max(1,int(h)-2))
            p.setPen(QColor("#f2f2f6"))
            p.drawText(int(x)+7, int(y)+18, f"DISPLAY {i+1}" + ("  • PRIMARY" if s["primary"] else ""))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position().toPoint()
            self._did_drag = False
            self.drag_start = self._press_pos
            self.drag_origin = self.on_drag("get") if self.on_drag else None

    def mouseMoveEvent(self, event):
        if self.drag_start is not None and self.on_drag:
            d = event.position().toPoint() - self.drag_start
            if abs(d.x()) + abs(d.y()) >= 4:
                self._did_drag = True
                self.on_drag("set", d.x(), d.y())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press_pos is not None:
            if not self._did_drag and self.on_select:
                idx = self._monitor_at(event.position().toPoint())
                if idx is not None:
                    self.on_select(idx)
        self.drag_start = None
        self.drag_origin = None
        self._press_pos = None
        self._did_drag = False

class WallpaperSuggestDialog(QDialog):
    """Small Wallhaven gallery filtered to the detected target resolution."""
    def __init__(self, parent, width, height, title):
        super().__init__(parent)
        self.setWindowTitle("Auto Suggest Wallpaper")
        self.resize(760, 620)
        self.selected_path = None
        root = QVBoxLayout(self)
        heading = QLabel(f"Suggestions for {title}  •  {width} × {height} px")
        heading.setStyleSheet("font-size:13pt;font-weight:650;color:#c4b5fd;")
        root.addWidget(heading)
        self.query = QComboBox(); self.query.setEditable(True)
        self.query.addItems(["purple nebula", "space galaxy", "minimal dark", "nature landscape", "abstract", "city night"])
        root.addWidget(self.query)
        self.search_btn = QPushButton("Search wallpapers")
        root.addWidget(self.search_btn)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.results = QWidget(); self.grid = QGridLayout(self.results)
        self.scroll.setWidget(self.results); root.addWidget(self.scroll, 1)
        self.info = QLabel("Search Wallhaven for images matching the detected display dimensions.")
        self.info.setStyleSheet("color:#9295a5;")
        root.addWidget(self.info)
        self.search_btn.clicked.connect(lambda: self.search(width, height))
        self.search(width, height)

    def search(self, width, height):
        self.search_btn.setEnabled(False); self.info.setText("Searching wallpapers…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            # Wallhaven ratio filters only support a limited set of ratios. An exact
            # 32:9 / portrait ratio filter silently excludes useful images, so use
            # the detected resolution as a minimum and fall back to a broad search.
            query = self.query.currentText().strip() or "wallpaper"
            base = {"q": query, "sorting": "relevance", "purity": "100", "page": 1}
            params = urllib.parse.urlencode({**base, "atleast": f"{width}x{height}"})
            req = urllib.request.Request("https://wallhaven.cc/api/v1/search?"+params, headers={"User-Agent":"TrotterWallpaperStudio/2.1"})
            with urllib.request.urlopen(req, timeout=25) as response:
                data = json.loads(response.read().decode("utf-8"))
            if not data.get("data"):
                params = urllib.parse.urlencode(base)
                req = urllib.request.Request("https://wallhaven.cc/api/v1/search?"+params, headers={"User-Agent":"TrotterWallpaperStudio/2.1"})
                with urllib.request.urlopen(req, timeout=25) as response:
                    data = json.loads(response.read().decode("utf-8"))
            for i in reversed(range(self.grid.count())):
                item=self.grid.takeAt(i); w=item.widget()
                if w: w.deleteLater()
            entries=data.get("data", [])[:18]
            if not entries:
                self.info.setText("No matching wallpapers found. Try another search term or lower resolution.")
            for idx, entry in enumerate(entries):
                card=QFrame(); card.setStyleSheet("QFrame{background:#22242e;border:1px solid #393c4a;border-radius:8px;}")
                lay=QVBoxLayout(card); lay.setContentsMargins(7,7,7,7)
                thumb=QLabel("Loading preview…"); thumb.setAlignment(Qt.AlignCenter); thumb.setFixedSize(205,116)
                thumb.setStyleSheet("background:#17181f;color:#9295a5;border:0;")
                try:
                    with urllib.request.urlopen(urllib.request.Request(entry["thumbs"]["large"], headers={"User-Agent":"Mozilla/5.0"}), timeout=12) as r:
                        pix=QPixmap(); pix.loadFromData(r.read())
                    thumb.setPixmap(pix.scaled(205,116,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                except Exception: thumb.setText("Preview unavailable")
                lay.addWidget(thumb)
                meta=QLabel(f"{entry.get('resolution','')}  •  {entry.get('file_type','image').upper()}")
                meta.setStyleSheet("color:#b9bac7;border:0;"); lay.addWidget(meta)
                btn=QPushButton("Download & use"); btn.setObjectName("primary")
                btn.clicked.connect(lambda checked=False, url=entry.get("path"): self.download(url))
                lay.addWidget(btn)
                self.grid.addWidget(card, idx//3, idx%3)
            self.info.setText(f"Found {len(entries)} wallpapers. Select Download & use to add one to the editor.")
        except Exception as exc:
            self.info.setText(f"Search failed: {exc}")
        finally:
            QApplication.restoreOverrideCursor(); self.search_btn.setEnabled(True)

    def download(self, url):
        if not url: return
        try:
            self.info.setText("Downloading full-resolution wallpaper…")
            req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as r: raw=r.read()
            import tempfile
            suffix=Path(urllib.parse.urlparse(url).path).suffix.lower() or ".jpg"
            fd, path=tempfile.mkstemp(prefix="trotter_wallpaper_", suffix=suffix)
            with os.fdopen(fd,"wb") as f: f.write(raw)
            self.selected_path=path
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self,"Download failed",str(exc))


def gcd(a,b):
    while b: a,b=b,a%b
    return max(1,a)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(make_app_icon())
        self.resize(1180, 760)
        self.setMinimumSize(680, 460)
        self.image = None
        self.image_path = None
        self.screens = windows_screens()
        self.offset_x = 0
        self.offset_y = 0
        self.scale = 100
        self.base_scale = 1.0
        self.fit_mode = "fill"
        self.sharpen_amount = 35
        self.rotation = 0
        self.flip_h = False
        self.flip_v = False
        self.mode = "SPAN"
        self.independent_states = {}
        self.independent_active = 0
        self.custom_active = "landscape"
        self.custom_states = {}
        self.portrait_image = None
        self.portrait_image_path = None
        self.output_path = Path.home() / "Pictures" / "TrotterWallpaperStudio"
        self.output_path.mkdir(parents=True, exist_ok=True)
        appdata = Path(os.environ.get("APPDATA", str(Path.home())))
        self.session_path = appdata / "TrotterWallpaperStudio" / "session.json"
        self.profile_dir = appdata / "TrotterWallpaperStudio" / "Profiles"
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._restoring_session = False
        self._build_ui()
        self.refresh_profiles()
        self._restore_session()
        self._setup_tray()
        # Enable Windows startup by default so the editor returns after reboot.
        if os.name == "nt" and not self.startup_enabled():
            self.startup.setChecked(True)
        self.refresh_monitors()
        self.render_preview()

    def _build_ui(self):
        self.setStyleSheet("""
        QMainWindow, QWidget { background:#17181f; color:#ececf3; font-family:'Segoe UI'; font-size:10pt; }
        QFrame#sidebar { background:#12131a; border-right:1px solid #292b36; }
        QLabel#brand { font-size:19pt; font-weight:700; color:#ffffff; }
        QLabel#sub { color:#a78bfa; font-size:9pt; letter-spacing:2px; }
        QGroupBox { border:1px solid #30323e; border-radius:9px; margin-top:12px; padding:12px 9px 9px; font-weight:600; }
        QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 5px; color:#c4b5fd; }
        QPushButton { background:#282a35; border:1px solid #393c4a; border-radius:7px; padding:8px 12px; color:#f4f4f8; }
        QPushButton:hover { background:#353846; border-color:#8b5cf6; }
        QPushButton#primary { background:#7c3aed; border:1px solid #8b5cf6; font-weight:700; }
        QPushButton#primary:hover { background:#8b5cf6; }
        QSlider::groove:horizontal { height:5px; background:#393b48; border-radius:2px; }
        QSlider::handle:horizontal { background:#a78bfa; width:14px; margin:-5px 0; border-radius:7px; }
        QDoubleSpinBox, QSpinBox, QComboBox { background:#22242e; border:1px solid #393c4a; border-radius:5px; padding:5px; min-height:22px; }
        QCheckBox { spacing:8px; }
        QComboBox, QSpinBox, QDoubleSpinBox { min-height:24px; }
        QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border:1px solid #269BFF; }
        QScrollArea { background:transparent; border:0; }
        QScrollBar:vertical { background:#17181f; width:9px; margin:2px; }
        QScrollBar::handle:vertical { background:#45495a; border-radius:4px; min-height:24px; }
        QScrollBar::handle:vertical:hover { background:#269BFF; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
        """)
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        side = QFrame(); side.setObjectName("sidebar"); side.setMinimumWidth(140); side.setMaximumWidth(180); side.setFixedWidth(150)
        self.sidebar = side
        sl = QVBoxLayout(side); sl.setContentsMargins(18,22,18,18)
        brand = QLabel("TROTTER"); brand.setObjectName("brand")
        sub = QLabel("WALLPAPER STUDIO"); sub.setObjectName("sub")
        sl.addWidget(brand); sl.addWidget(sub); sl.addSpacing(28)
        for label in ["▦  Workspace", "▣  Monitor setup", "⚙  Settings"]:
            b = QPushButton(label); b.setFlat(True); b.setStyleSheet("text-align:left;padding:12px;background:transparent;border:0;")
            sl.addWidget(b)
        sl.addStretch()
        info = QLabel("MULTI-DISPLAY EDITOR\nVersion 2.1 • Auto Suggest Wallpaper")
        info.setStyleSheet("color:#777b8b;font-size:8pt;")
        sl.addWidget(info)
        root.addWidget(side)

        main = QVBoxLayout(); main.setContentsMargins(12,12,12,12); main.setSpacing(10)
        root.addLayout(main,1)
        top = QHBoxLayout()
        titlebox = QVBoxLayout()
        title = QLabel("Wallpaper workspace"); title.setStyleSheet("font-size:20pt;font-weight:650;")
        self.status = QLabel("No image loaded"); self.status.setStyleSheet("color:#9295a5;")
        titlebox.addWidget(title); titlebox.addWidget(self.status)
        top.addLayout(titlebox); top.addStretch()
        self.open_btn = QPushButton("＋  Open image"); self.open_btn.setObjectName("primary")
        self.open_btn.clicked.connect(self.open_image)
        top.addWidget(self.open_btn)
        main.addLayout(top)

        modes = QHBoxLayout()
        self.mode_combo = QComboBox(); self.mode_combo.addItems([
            "SPAN MODE — one image across all displays",
            "INDEPENDENT MODE — edit each display separately",
            "CUSTOM SPAN — landscape pair + portrait"
        ])
        self.mode_combo.currentIndexChanged.connect(self.change_mode)
        modes.addWidget(self.mode_combo,1)
        self.custom_target = QComboBox()
        self.custom_target.addItems(["Edit: Landscape pair (Displays 1 + 2)", "Edit: Portrait (Display 3)"])
        self.custom_target.currentIndexChanged.connect(self.switch_custom_target)
        self.custom_target.setVisible(False)
        modes.addWidget(self.custom_target)
        self.independent_target = QComboBox()
        self.independent_target.setVisible(False)
        self.independent_target.currentIndexChanged.connect(self.switch_independent_target)
        modes.addWidget(self.independent_target)
        self.same_image_btn = QPushButton("＋ Load same image to all")
        self.same_image_btn.setVisible(False)
        self.same_image_btn.clicked.connect(self.load_same_image_to_all)
        modes.addWidget(self.same_image_btn)
        self.portrait_btn = QPushButton("＋ Load portrait image")
        self.portrait_btn.clicked.connect(self.load_portrait_image)
        self.portrait_btn.setVisible(False)
        modes.addWidget(self.portrait_btn)
        self.detect_btn = QPushButton("⟳  Detect monitors"); self.detect_btn.clicked.connect(self.refresh_monitors)
        modes.addWidget(self.detect_btn)
        self.suggest_btn = QPushButton("✦  Auto suggest wallpaper"); self.suggest_btn.setObjectName("primary"); self.suggest_btn.clicked.connect(self.auto_suggest_wallpaper)
        modes.addWidget(self.suggest_btn)
        main.addLayout(modes)

        profile_row = QHBoxLayout()
        profile_row.addWidget(QLabel("PROFILE"))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(180)
        self.profile_combo.setPlaceholderText("Select saved profile")
        profile_row.addWidget(self.profile_combo, 1)
        self.save_profile_btn = QPushButton("Save profile")
        self.save_profile_btn.clicked.connect(self.save_profile)
        profile_row.addWidget(self.save_profile_btn)
        self.load_profile_btn = QPushButton("Load profile")
        self.load_profile_btn.clicked.connect(self.load_profile)
        profile_row.addWidget(self.load_profile_btn)
        self.delete_profile_btn = QPushButton("Delete")
        self.delete_profile_btn.clicked.connect(self.delete_profile)
        profile_row.addWidget(self.delete_profile_btn)
        main.addLayout(profile_row)

        content = QHBoxLayout(); content.setSpacing(10)
        preview_card = QVBoxLayout()
        preview_head = QHBoxLayout()
        preview_head.addWidget(QLabel("LIVE PREVIEW"))
        preview_head.addStretch()
        self.monitor_count = QLabel("3 displays")
        self.monitor_count.setStyleSheet("color:#a78bfa;")
        preview_head.addWidget(self.monitor_count)
        preview_card.addLayout(preview_head)
        self.preview = Preview()
        self.preview.setStyleSheet("border:1px solid #30323e;border-radius:10px;")
        self.preview.on_drag = self.preview_drag
        self.preview.on_select = self.preview_select_monitor
        self.preview.set_selected_index(0)
        preview_card.addWidget(self.preview,1)
        content.addLayout(preview_card, 1)

        panel_widget = QWidget()
        panel = QVBoxLayout(panel_widget); panel.setSpacing(9); panel.setContentsMargins(4,4,8,4)
        transform = QGroupBox("TRANSFORM")
        tg = QGridLayout(transform)
        for text_, fn, row, col in [
            ("Rotate −90°", lambda:self.rotate(-90),0,0), ("Rotate +90°",lambda:self.rotate(90),0,1),
            ("Flip H ↔",lambda:self.flip("h"),1,0), ("Flip V ↕",lambda:self.flip("v"),1,1),
            ("Reset transform",self.reset_transform,2,0)
        ]:
            b=QPushButton(text_); b.clicked.connect(fn); tg.addWidget(b,row,col)
        panel.addWidget(transform)

        pos = QGroupBox("POSITION")
        pg=QGridLayout(pos)
        self.x_spin=QSpinBox(); self.x_spin.setRange(-20000,20000); self.x_spin.setSuffix(" px"); self.x_spin.valueChanged.connect(self.position_changed)
        self.y_spin=QSpinBox(); self.y_spin.setRange(-20000,20000); self.y_spin.setSuffix(" px"); self.y_spin.valueChanged.connect(self.position_changed)
        pg.addWidget(QLabel("Horizontal (X)"),0,0); pg.addWidget(self.x_spin,0,1)
        pg.addWidget(QLabel("Vertical (Y)"),1,0); pg.addWidget(self.y_spin,1,1)
        row=QHBoxLayout()
        for label,dx,dy in [("←",-10,0),("→",10,0),("↑",0,-10),("↓",0,10)]:
            b=QPushButton(label); b.setFixedWidth(42); b.clicked.connect(lambda checked=False,a=dx,b_=dy:self.nudge(a,b_)); row.addWidget(b)
        pg.addLayout(row,2,0,1,2)
        panel.addWidget(pos)

        scale_box=QGroupBox("SCALE")
        q=QVBoxLayout(scale_box)
        sr=QHBoxLayout(); self.scale_slider=QSlider(Qt.Horizontal); self.scale_slider.setRange(10,300); self.scale_slider.setValue(100); self.scale_slider.valueChanged.connect(self.scale_changed)
        self.scale_spin=QSpinBox(); self.scale_spin.setRange(10,300); self.scale_spin.setSuffix("%"); self.scale_spin.setValue(100); self.scale_spin.valueChanged.connect(self.scale_changed)
        sr.addWidget(self.scale_slider,1); sr.addWidget(self.scale_spin); q.addLayout(sr)
        self.fit_combo=QComboBox(); self.fit_combo.addItems(["Manual scale", "Fit to virtual desktop", "Fill virtual desktop"])
        self.fit_combo.currentIndexChanged.connect(self.fit_image); q.addWidget(self.fit_combo)
        sharp_row = QHBoxLayout()
        sharp_label = QLabel("Sharpen")
        self.sharpen_slider = QSlider(Qt.Horizontal)
        self.sharpen_slider.setRange(0, 150)
        self.sharpen_slider.setValue(self.sharpen_amount)
        self.sharpen_value = QLabel(f"{self.sharpen_amount}%")
        self.sharpen_slider.valueChanged.connect(self.sharpen_changed)
        sharp_row.addWidget(sharp_label)
        sharp_row.addWidget(self.sharpen_slider, 1)
        sharp_row.addWidget(self.sharpen_value)
        q.addLayout(sharp_row)
        panel.addWidget(scale_box)
        panel.addStretch()
        self.reset_btn=QPushButton("↺  Reset view"); self.reset_btn.clicked.connect(self.reset_view); panel.addWidget(self.reset_btn)
        self.export_btn=QPushButton("Export wallpaper"); self.export_btn.clicked.connect(self.export_wallpaper); panel.addWidget(self.export_btn)
        self.apply_btn=QPushButton("✓  APPLY TO WINDOWS"); self.apply_btn.setObjectName("primary"); self.apply_btn.clicked.connect(self.apply_wallpaper); panel.addWidget(self.apply_btn)
        panel_scroll = QScrollArea()
        panel_scroll.setWidgetResizable(True)
        panel_scroll.setFrameShape(QFrame.NoFrame)
        panel_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        panel_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        panel_scroll.setMinimumWidth(230)
        panel_scroll.setMaximumWidth(330)
        panel_scroll.setWidget(panel_widget)
        content.addWidget(panel_scroll, 0)
        main.addLayout(content,1)

        footer=QHBoxLayout()
        self.startup=QCheckBox("Start with Windows"); self.startup.setChecked(self.startup_enabled()); self.startup.stateChanged.connect(self.toggle_startup)
        footer.addWidget(self.startup)
        self.minimize_to_tray = QCheckBox("Minimize to tray")
        self.minimize_to_tray.setChecked(False)
        self.minimize_to_tray.setToolTip(
            "When enabled, minimizing or closing the window keeps the editor running in the system tray."
        )
        footer.addWidget(self.minimize_to_tray)
        footer.addStretch()
        footer.addWidget(QLabel("Local processing • No internet required"))
        main.addLayout(footer)

    def _session_payload(self):
        if self.mode == "INDEPENDENT":
            self._save_active_independent_state()
        elif self.mode == "CUSTOM":
            self._save_active_custom_state()
        current = self._serialize_state(self._state_from_current())
        return {
            "version": 1,
            "mode": self.mode,
            "current": current,
            "independent_active": int(self.independent_active),
            "independent_states": {
                str(k): self._serialize_state(v)
                for k, v in self.independent_states.items()
            },
            "custom_active": self.custom_active,
            "custom_states": {
                k: self._serialize_state(v)
                for k, v in self.custom_states.items()
            },
            "portrait_image_path": self.portrait_image_path
        }

    def refresh_profiles(self, select_name=None):
        if not hasattr(self, "profile_combo"):
            return
        current = select_name or self.profile_combo.currentText()
        names = sorted(p.stem for p in self.profile_dir.glob("*.json") if p.is_file())
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        self.profile_combo.addItems(names)
        if current in names:
            self.profile_combo.setCurrentText(current)
        self.profile_combo.blockSignals(False)
        self.load_profile_btn.setEnabled(bool(names))
        self.delete_profile_btn.setEnabled(bool(names))

    def save_profile(self):
        name, ok = QInputDialog.getText(self, "Save profile", "Profile name:")
        if not ok:
            return
        name = name.strip()
        if not name:
            QMessageBox.information(self, "Profile", "Enter a profile name.")
            return
        safe_name = "".join(ch for ch in name if ch.isalnum() or ch in (" ", "-", "_")).strip()
        if not safe_name:
            QMessageBox.warning(self, "Profile", "That profile name is not valid.")
            return
        path = self.profile_dir / f"{safe_name}.json"
        if path.exists():
            answer = QMessageBox.question(
                self, "Overwrite profile",
                f'Profile "{safe_name}" already exists. Replace it?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if answer != QMessageBox.Yes:
                return
        try:
            payload = self._session_payload()
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            temp.replace(path)
            self._save_session()
            self.refresh_profiles(safe_name)
            self.status.setText(f'Profile saved: {safe_name}')
        except Exception as exc:
            QMessageBox.critical(self, "Save profile failed", str(exc))

    def load_profile(self):
        name = self.profile_combo.currentText().strip()
        if not name:
            return
        path = self.profile_dir / f"{name}.json"
        if not path.is_file():
            QMessageBox.warning(self, "Profile", "The selected profile file was not found.")
            self.refresh_profiles()
            return
        answer = QMessageBox.question(
            self, "Load profile",
            f'Load "{name}"? Current editing settings will be replaced by this profile.',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        try:
            # Reuse the session restore path so all modes and per-display states
            # are reconstructed consistently from the saved profile.
            payload = json.loads(path.read_text(encoding="utf-8"))
            temp = self.session_path.with_suffix(".profile.tmp")
            temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            temp.replace(self.session_path)
            self._restore_session()
            self.render_preview()
            self.status.setText(f'Profile loaded: {name}')
        except Exception as exc:
            QMessageBox.critical(self, "Load profile failed", str(exc))

    def delete_profile(self):
        name = self.profile_combo.currentText().strip()
        if not name:
            return
        answer = QMessageBox.question(
            self, "Delete profile", f'Delete saved profile "{name}"?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        try:
            (self.profile_dir / f"{name}.json").unlink(missing_ok=True)
            self.refresh_profiles()
        except Exception as exc:
            QMessageBox.critical(self, "Delete profile failed", str(exc))

    def _store_image_asset(self, source_path):
        """Copy an image into app-managed storage so session restore is independent
        of the user's original folders, removable drives, or network locations."""
        if not source_path:
            return source_path
        source = Path(source_path).expanduser()
        if not source.is_file():
            raise FileNotFoundError(f"Image file not found: {source}")
        asset_dir = self.session_path.parent / "Assets"
        asset_dir.mkdir(parents=True, exist_ok=True)
        # Content hash avoids duplicate copies when the same image is loaded again.
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        suffix = source.suffix.lower() or ".img"
        destination = asset_dir / f"{digest.hexdigest()[:20]}{suffix}"
        if not destination.exists():
            temp = destination.with_suffix(destination.suffix + ".tmp")
            shutil.copy2(source, temp)
            temp.replace(destination)
        return str(destination)

    def _serialize_state(self, state):
        if not state:
            return None
        return {
            "image_path": state.get("image_path"),
            "offset_x": int(state.get("offset_x", 0)),
            "offset_y": int(state.get("offset_y", 0)),
            "scale": int(state.get("scale", 100)),
            "base_scale": float(state.get("base_scale", 1.0)),
            "fit_mode": state.get("fit_mode", "fill"),
            "rotation": int(state.get("rotation", 0)),
            "flip_h": bool(state.get("flip_h", False)),
            "flip_v": bool(state.get("flip_v", False)),
            "sharpen_amount": int(state.get("sharpen_amount", 35))
        }

    def _deserialize_state(self, data):
        if not isinstance(data, dict):
            return None
        path = data.get("image_path")
        image = None
        if path and Path(path).is_file():
            try:
                path = self._store_image_asset(path)
                image = Image.open(path).convert("RGBA")
            except Exception:
                image = None
        return {
            "image": image, "image_path": path if image is not None else None,
            "offset_x": int(data.get("offset_x", 0)),
            "offset_y": int(data.get("offset_y", 0)),
            "scale": int(data.get("scale", 100)),
            "base_scale": float(data.get("base_scale", 1.0)),
            "fit_mode": data.get("fit_mode", "fill"),
            "rotation": int(data.get("rotation", 0)),
            "flip_h": bool(data.get("flip_h", False)),
            "flip_v": bool(data.get("flip_v", False)),
            "sharpen_amount": int(data.get("sharpen_amount", 35))
        }

    def _save_session(self):
        if getattr(self, "_restoring_session", False):
            return
        try:
            payload = self._session_payload()
            payload["window_geometry"] = [self.x(), self.y(), self.width(), self.height()]
            temp = self.session_path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            temp.replace(self.session_path)
        except Exception as exc:
            print(f"Could not save session: {exc}")

    def _restore_session(self):
        if not self.session_path.is_file():
            return
        self._restoring_session = True
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
            self.mode = data.get("mode", "SPAN")
            mode_index = {"SPAN": 0, "INDEPENDENT": 1, "CUSTOM": 2}.get(self.mode, 0)
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentIndex(mode_index)
            self.mode_combo.blockSignals(False)
            self.custom_active = data.get("custom_active", "landscape")
            self.independent_active = max(0, int(data.get("independent_active", 0)))
            self.independent_states = {}
            for key, value in data.get("independent_states", {}).items():
                state = self._deserialize_state(value)
                if state is not None:
                    self.independent_states[int(key)] = state
            self.custom_states = {}
            for key, value in data.get("custom_states", {}).items():
                state = self._deserialize_state(value)
                if state is not None:
                    self.custom_states[key] = state
            portrait_path = data.get("portrait_image_path")
            if portrait_path and Path(portrait_path).is_file():
                portrait_path = self._store_image_asset(portrait_path)
                self.portrait_image_path = portrait_path
                self.portrait_image = Image.open(portrait_path).convert("RGBA")
            current = self._deserialize_state(data.get("current"))
            if current is not None:
                self._load_state_to_current(current)
            if self.mode == "INDEPENDENT":
                self.independent_target.blockSignals(True)
                self.independent_target.clear()
                self.independent_target.addItems([
                    f"Edit: Display {i+1} ({m['w']} × {m['h']})"
                    for i, m in enumerate(self.screens)
                ])
                self.independent_active = min(self.independent_active, max(0, len(self.screens)-1))
                if self.independent_target.count():
                    self.independent_target.setCurrentIndex(self.independent_active)
                self.independent_target.blockSignals(False)
                self.independent_target.setVisible(True)
                self.same_image_btn.setVisible(True)
                self._load_active_independent_state()
            elif self.mode == "CUSTOM":
                self.custom_target.setVisible(True)
                self.portrait_btn.setVisible(True)
                self.custom_target.setCurrentIndex(0 if self.custom_active == "landscape" else 1)
                self._load_active_custom_state()
            else:
                self._load_state_to_current(current) if current is not None else None
            self.preview.set_selected_index(self.independent_active)
            geom = data.get("window_geometry")
            if isinstance(geom, list) and len(geom) == 4:
                self.setGeometry(*[int(v) for v in geom])
        except Exception as exc:
            print(f"Could not restore session: {exc}")
        finally:
            self._restoring_session = False

    def _setup_tray(self):
        self._really_quit = False
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(make_app_icon())
        self.tray.setToolTip(APP_NAME)

        menu = QMenu()
        show_action = QAction("Open Wallpaper Studio", self)
        show_action.triggered.connect(self.show_from_tray)
        menu.addAction(show_action)
        menu.addSeparator()
        apply_action = QAction("Apply current wallpaper", self)
        apply_action.triggered.connect(self.apply_wallpaper)
        menu.addAction(apply_action)
        menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.exit_application)
        menu.addAction(exit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)

        # Keep the tray icon available, but do not hide the main window by default.
        # Users can explicitly enable Minimize to tray in the footer.
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        else:
            self.minimize_to_tray.setChecked(False)
            self.minimize_to_tray.setEnabled(False)
            self.minimize_to_tray.setToolTip("System tray is not available on this desktop.")

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_from_tray()

    def show_from_tray(self):
        self._restore_session()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def exit_application(self):
        self._save_session()
        self._really_quit = True
        self.tray.hide()
        QApplication.instance().quit()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (event.type() == event.Type.WindowStateChange and
                self.isMinimized() and
                hasattr(self, "minimize_to_tray") and
                self.minimize_to_tray.isChecked() and
                self.tray.isVisible()):
            self.hide()

    def closeEvent(self, event):
        self._save_session()
        if (not self._really_quit and
                hasattr(self, "minimize_to_tray") and
                self.minimize_to_tray.isChecked() and
                self.tray.isVisible()):
            event.ignore()
            self.hide()
            self.tray.showMessage(
                APP_NAME,
                "Wallpaper Studio is still running in the system tray.",
                QSystemTrayIcon.Information,
                2500
            )
            return
        self.tray.hide()
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Reclaim horizontal space for the preview and controls on compact windows.
        if hasattr(self, "sidebar"):
            self.sidebar.setVisible(self.width() >= 900)

    def refresh_monitors(self):
        self.screens = windows_screens()
        self.monitor_count.setText(f"{len(self.screens)} display(s) detected • physical pixels")
        details = []
        for i, m in enumerate(self.screens, 1):
            hz = f"{m['refresh_hz']} Hz" if m.get("refresh_hz") else "refresh n/a"
            dpi = f"{m['scale_percent']}% scaling" if m.get("scale_percent") else "scaling n/a"
            primary = " • PRIMARY" if m.get("primary") else ""
            details.append(
                f"DISPLAY {i}{primary} — {m['name']}\n"
                f"{m['w']} × {m['h']} px • {m.get('orientation','Unknown')} • "
                f"Rotation {m.get('rotation', 0)}° • {hz} • {dpi} • "
                f"Position X:{m['x']} Y:{m['y']}"
            )
        self.monitor_count.setToolTip("\n\n".join(details))
        if self.image is not None and self.fit_mode in ("fit", "fill"):
            self.update_base_scale()
        self.render_preview()

    def change_mode(self, idx):
        self.mode = ["SPAN", "INDEPENDENT", "CUSTOM"][idx]
        is_custom = self.mode == "CUSTOM"
        is_independent = self.mode == "INDEPENDENT"
        self.custom_target.setVisible(is_custom)
        self.independent_target.setVisible(is_independent)
        self.same_image_btn.setVisible(is_independent)
        if is_independent:
            self._save_active_independent_state()
            self.independent_target.blockSignals(True)
            self.independent_target.clear()
            self.independent_target.addItems([
                f"Edit: Display {i+1} ({m['w']} × {m['h']})"
                for i, m in enumerate(self.screens)
            ])
            self.independent_target.setCurrentIndex(min(self.independent_active, max(0, len(self.screens)-1)))
            self.independent_target.blockSignals(False)
            if not self.independent_states and self.image is not None:
                self.independent_states[0] = self._state_from_current()
            self._load_active_independent_state()
            self.preview.set_selected_index(self.independent_active)
            self.status.setText("INDEPENDENT MODE: each display has its own image and adjustments.")
        self.portrait_btn.setVisible(is_custom)
        if is_custom and self.screens:
            self._save_active_custom_state()
            self.custom_active = "landscape"
            self.custom_target.blockSignals(True)
            self.custom_target.setCurrentIndex(0)
            self.custom_target.blockSignals(False)
            self._load_active_custom_state()
            self.status.setText("CUSTOM SPAN: Displays 1 + 2 are one canvas; Display 3 is independent.")
        elif self.mode == "SPAN":
            self.status.setText("SPAN MODE active")
        else:
            self.status.setText("INDEPENDENT MODE active — edit each display separately")
        self.render_preview()

    def _save_active_independent_state(self):
        if self.mode == "INDEPENDENT" and self.screens:
            self.independent_states[self.independent_active] = self._state_from_current()

    def _load_active_independent_state(self):
        if not self.screens:
            return
        idx = self.independent_active
        state = self.independent_states.get(idx)
        if state is None:
            state = {
                "image": None, "image_path": None,
                "offset_x": 0, "offset_y": 0, "scale": 100, "base_scale": 1.0,
                "fit_mode": "fill", "rotation": 0, "flip_h": False, "flip_v": False,
                "sharpen_amount": 35
            }
            self.independent_states[idx] = state
        self._load_state_to_current(state)
        if self.image is not None:
            self.update_base_scale()

    def switch_independent_target(self, idx):
        if self.mode != "INDEPENDENT" or idx < 0 or idx >= len(self.screens):
            return
        self._save_active_independent_state()
        self.independent_active = idx
        self.preview.set_selected_index(idx)
        self._load_active_independent_state()
        self.status.setText(f"Editing Display {idx+1}: " +
                            (Path(self.image_path).name if self.image_path else "No image loaded"))
        self.render_preview()

    def load_same_image_to_all(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load the same image on all displays", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)"
        )
        if not path:
            return
        try:
            stored_path = self._store_image_asset(path)
            source = Image.open(stored_path).convert("RGBA")
            for idx in range(len(self.screens)):
                state = {
                    "image": source.copy(), "image_path": stored_path,
                    "offset_x": 0, "offset_y": 0, "scale": 100, "base_scale": 1.0,
                    "fit_mode": "fill", "rotation": 0, "flip_h": False, "flip_v": False,
                    "sharpen_amount": 35
                }
                self.independent_states[idx] = state
            self.independent_active = 0
            self.independent_target.blockSignals(True)
            self.independent_target.setCurrentIndex(0)
            self.independent_target.blockSignals(False)
            self._load_active_independent_state()
            self.status.setText(f"Same source loaded independently on all {len(self.screens)} displays")
            self.render_preview()
        except Exception as e:
            QMessageBox.critical(self, "Could not load image", str(e))

    def independent_composition(self):
        self._save_active_independent_state()
        minx, miny, vw, vh = self.virtual_bounds()
        result = Image.new("RGB", (vw, vh), (20, 21, 27))
        for idx, screen in enumerate(self.screens):
            state = self.independent_states.get(idx)
            if state is None or state.get("image") is None:
                continue
            panel = self._render_state(state, (screen["w"], screen["h"]))
            result.paste(panel, (screen["x"] - minx, screen["y"] - miny))
        return result

    def _state_from_current(self):
        return {
            "image": self.image, "image_path": self.image_path,
            "offset_x": self.offset_x, "offset_y": self.offset_y,
            "scale": self.scale, "base_scale": self.base_scale,
            "fit_mode": self.fit_mode, "rotation": self.rotation,
            "flip_h": self.flip_h, "flip_v": self.flip_v,
            "sharpen_amount": self.sharpen_amount
        }

    def _load_state_to_current(self, state):
        self.image = state["image"]
        self.image_path = state["image_path"]
        self.offset_x = state["offset_x"]; self.offset_y = state["offset_y"]
        self.scale = state["scale"]; self.base_scale = state["base_scale"]
        self.fit_mode = state["fit_mode"]; self.rotation = state["rotation"]
        self.flip_h = state["flip_h"]; self.flip_v = state["flip_v"]
        self.sharpen_amount = state["sharpen_amount"]
        self.x_spin.blockSignals(True); self.y_spin.blockSignals(True)
        self.scale_slider.blockSignals(True); self.scale_spin.blockSignals(True)
        self.sharpen_slider.blockSignals(True)
        self.x_spin.setValue(self.offset_x); self.y_spin.setValue(self.offset_y)
        self.scale_slider.setValue(self.scale); self.scale_spin.setValue(self.scale)
        self.sharpen_slider.setValue(self.sharpen_amount)
        self.sharpen_value.setText(f"{self.sharpen_amount}%")
        self.x_spin.blockSignals(False); self.y_spin.blockSignals(False)
        self.scale_slider.blockSignals(False); self.scale_spin.blockSignals(False)
        self.sharpen_slider.blockSignals(False)
        self.fit_combo.blockSignals(True)
        self.fit_combo.setCurrentIndex({"custom":0, "fit":1, "fill":2}.get(self.fit_mode, 2))
        self.fit_combo.blockSignals(False)

    def _save_active_custom_state(self):
        if self.mode == "CUSTOM":
            self.custom_states[self.custom_active] = self._state_from_current()

    def _load_active_custom_state(self):
        state = self.custom_states.get(self.custom_active)
        if state is None:
            if self.custom_active == "portrait" and self.portrait_image is not None:
                self.image = self.portrait_image
                self.image_path = self.portrait_image_path
                self.offset_x = self.offset_y = 0
                self.scale = 100; self.rotation = 0
                self.flip_h = self.flip_v = False
                self.fit_mode = "fill"; self.sharpen_amount = 35
                self.base_scale = 1.0
                state = self._state_from_current()
                self.custom_states["portrait"] = state
            elif self.custom_active == "landscape":
                state = self._state_from_current()
                self.custom_states["landscape"] = state
            else:
                return
        self._load_state_to_current(state)
        self.update_base_scale()

    def switch_custom_target(self, idx):
        if self.mode != "CUSTOM":
            return
        self._save_active_custom_state()
        self.custom_active = "landscape" if idx == 0 else "portrait"
        self._load_active_custom_state()
        self.status.setText(
            "Editing landscape pair (Displays 1 + 2)" if idx == 0
            else ("Editing portrait display (Display 3)" if self.image is not None
                  else "Load an image for Display 3")
        )
        self.render_preview()

    def load_portrait_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load portrait monitor image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)"
        )
        if not path:
            return
        try:
            stored_path = self._store_image_asset(path)
            im = Image.open(stored_path).convert("RGBA")
            self.portrait_image = im
            self.portrait_image_path = stored_path
            self.custom_states.pop("portrait", None)
            if self.mode == "CUSTOM" and self.custom_active == "portrait":
                self._load_active_custom_state()
                self.render_preview()
            self.status.setText(f"Portrait image loaded: {Path(path).name}")
        except Exception as e:
            QMessageBox.critical(self, "Could not open portrait image", str(e))

    def auto_suggest_wallpaper(self):
        if not self.screens:
            QMessageBox.warning(self, "No displays", "Detect your monitors first."); return
        if self.mode == "INDEPENDENT":
            screen = self.screens[min(self.independent_active, len(self.screens)-1)]
            width, height = screen["w"], screen["h"]
            title = f"Display {self.independent_active+1} ({screen['orientation']})"
        elif self.mode == "CUSTOM" and self.custom_active == "portrait":
            screen = next((x for x in self.screens if x["h"] > x["w"]), self.screens[-1])
            width, height = screen["w"], screen["h"]; title = "Portrait display"
        else:
            if self.mode == "CUSTOM":
                group = [x for x in self.screens if x["w"] >= x["h"]]
                width = sum(x["w"] for x in group) if group else self.screens[0]["w"]
                height = max((x["h"] for x in group), default=self.screens[0]["h"])
                title = "Landscape pair"
            else:
                _, _, width, height = self.virtual_bounds(); title = "Full virtual desktop"
        dialog=WallpaperSuggestDialog(self,width,height,title)
        if dialog.exec() == QDialog.Accepted and dialog.selected_path:
            path=dialog.selected_path
            try:
                stored_path=self._store_image_asset(path)
                im=Image.open(stored_path).convert("RGBA")
                if self.mode == "CUSTOM" and self.custom_active == "portrait":
                    self.portrait_image=im; self.portrait_image_path=stored_path
                    self.custom_states.pop("portrait",None)
                    self._load_active_custom_state()
                else:
                    self.image=im; self.image_path=stored_path
                    self.offset_x=self.offset_y=0; self.scale=100; self.rotation=0
                    self.flip_h=self.flip_v=False; self.fit_mode="fill"
                    self.scale_slider.setValue(100); self.scale_spin.setValue(100)
                    self.x_spin.setValue(0); self.y_spin.setValue(0)
                    self.fit_combo.blockSignals(True); self.fit_combo.setCurrentIndex(2); self.fit_combo.blockSignals(False)
                    self.update_base_scale()
                    if self.mode == "CUSTOM": self.custom_states["landscape"]=self._state_from_current()
                    elif self.mode == "INDEPENDENT": self.independent_states[self.independent_active]=self._state_from_current()
                self.status.setText(f"Downloaded wallpaper: {Path(stored_path).name}")
                self.render_preview()
            except Exception as exc:
                QMessageBox.critical(self,"Could not load downloaded wallpaper",str(exc))
            finally:
                try: os.unlink(path)
                except OSError: pass

    def open_image(self):
        path,_=QFileDialog.getOpenFileName(self,"Open wallpaper","","Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if not path: return
        try:
            stored_path = self._store_image_asset(path)
            self.image=Image.open(stored_path).convert("RGBA")
            self.image_path=stored_path
            self.offset_x=self.offset_y=0
            self.scale=100
            self.rotation=0
            self.flip_h=self.flip_v=False
            self.fit_mode="fill"
            self.scale_slider.setValue(100)
            self.scale_spin.setValue(100)
            self.x_spin.setValue(0)
            self.y_spin.setValue(0)
            self.status.setText(Path(path).name + "  •  Fill baseline 100%")
            self.fit_combo.blockSignals(True)
            self.fit_combo.setCurrentIndex(2)
            self.fit_combo.blockSignals(False)
            self.update_base_scale()
            if self.mode == "CUSTOM":
                self.custom_states["landscape"] = self._state_from_current()
            elif self.mode == "INDEPENDENT":
                self.independent_states[self.independent_active] = self._state_from_current()
            self.render_preview()
        except Exception as e:
            QMessageBox.critical(self,"Could not open image",str(e))

    def virtual_bounds(self):
        if not self.screens:
            raise RuntimeError("No displays detected. Connect or detect your monitors first.")
        minx=min(s["x"] for s in self.screens); miny=min(s["y"] for s in self.screens)
        maxx=max(s["x"]+s["w"] for s in self.screens); maxy=max(s["y"]+s["h"] for s in self.screens)
        return minx,miny,maxx-minx,maxy-miny

    def transformed(self, target_size):
        if self.image is None: return None
        im=self.image.copy()
        if self.flip_h: im=ImageOps.mirror(im)
        if self.flip_v: im=ImageOps.flip(im)
        if self.rotation: im=im.rotate(self.rotation, expand=True, resample=Image.Resampling.BICUBIC)
        tw,th=target_size
        # 100% means the selected Fit/Fill baseline exactly; scale adjusts relative to it.
        factor=self.base_scale * (self.scale/100.0)
        nw=max(1,int(im.width*factor)); nh=max(1,int(im.height*factor))
        if (nw, nh) != im.size:
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        # Mild post-upscale sharpening can improve perceived edge clarity.
        # It cannot recreate detail absent from the source image, so keep it adjustable.
        if self.sharpen_amount > 0 and (nw > self.image.width or nh > self.image.height):
            im=im.filter(ImageFilter.UnsharpMask(
                radius=1.35,
                percent=int(self.sharpen_amount),
                threshold=3
            ))
        canvas=Image.new("RGBA",(tw,th),(20,21,27,255))
        x=(tw-nw)//2+self.offset_x; y=(th-nh)//2+self.offset_y
        canvas.alpha_composite(im,(x,y))
        return canvas.convert("RGB")

    def _render_state(self, state, target_size):
        image = state["image"]
        if image is None:
            return Image.new("RGB", target_size, (35, 37, 47))
        im = image.copy()
        if state["flip_h"]: im = ImageOps.mirror(im)
        if state["flip_v"]: im = ImageOps.flip(im)
        if state["rotation"]: im = im.rotate(state["rotation"], expand=True, resample=Image.Resampling.BICUBIC)
        factor = state["base_scale"] * (state["scale"] / 100.0)
        nw = max(1, int(im.width * factor)); nh = max(1, int(im.height * factor))
        if (nw, nh) != im.size:
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        if state["sharpen_amount"] > 0 and (nw > image.width or nh > image.height):
            im = im.filter(ImageFilter.UnsharpMask(radius=1.35, percent=int(state["sharpen_amount"]), threshold=3))
        canvas = Image.new("RGBA", target_size, (20, 21, 27, 255))
        canvas.alpha_composite(im, ((target_size[0]-nw)//2+state["offset_x"],
                                    (target_size[1]-nh)//2+state["offset_y"]))
        return canvas.convert("RGB")

    def custom_composition(self):
        if len(self.screens) < 3:
            raise RuntimeError("CUSTOM SPAN requires at least three detected displays.")
        self._save_active_custom_state()
        landscape = self.custom_states.get("landscape")
        portrait = self.custom_states.get("portrait")
        if landscape is None:
            landscape = self._state_from_current()
            self.custom_states["landscape"] = landscape
        minx, miny, vw, vh = self.virtual_bounds()
        result = Image.new("RGB", (vw, vh), (20, 21, 27))
        s0, s1, s2 = self.screens[0], self.screens[1], self.screens[2]
        # Group 1 is a single canvas spanning the two landscape displays.
        gx = s0["x"] - minx
        gy = min(s0["y"], s1["y"]) - miny
        gw = (s1["x"] + s1["w"]) - s0["x"]
        gh = max(s0["y"] + s0["h"], s1["y"] + s1["h"]) - min(s0["y"], s1["y"])
        group_image = self._render_state(landscape, (gw, gh))
        result.paste(group_image, (gx, gy))
        if portrait is not None and portrait["image"] is not None:
            p_image = self._render_state(portrait, (s2["w"], s2["h"]))
            result.paste(p_image, (s2["x"]-minx, s2["y"]-miny))
        return result

    def preview_select_monitor(self, idx):
        # Blue outline always identifies the clicked display; Independent Mode
        # also switches the editor controls to that display.
        self.preview.set_selected_index(idx)
        if self.mode == "INDEPENDENT" and 0 <= idx < self.independent_target.count():
            if self.independent_target.currentIndex() != idx:
                self.independent_target.setCurrentIndex(idx)

    def render_preview(self):
        if not self.screens:
            return
        _, _, vw, vh = self.virtual_bounds()
        if self.mode == "CUSTOM":
            im = self.custom_composition()
        elif self.mode == "INDEPENDENT":
            im = self.independent_composition()
        elif self.image:
            im = self.transformed((vw, vh))
        else:
            im = Image.new("RGB", (vw, vh), (35, 37, 47))
        max_edge = 1800
        if max(im.size) > max_edge:
            ratio = max_edge / max(im.size)
            im = im.resize((max(1, round(im.width*ratio)),
                            max(1, round(im.height*ratio))), Image.Resampling.LANCZOS)
        data = im.convert("RGB").tobytes()
        q = QImage(data, im.width, im.height, im.width*3, QImage.Format_RGB888).copy()
        self.preview.set_content(QPixmap.fromImage(q), self.screens)
        self._save_session()

    def position_changed(self):
        self.offset_x=self.x_spin.value(); self.offset_y=self.y_spin.value(); self.render_preview()

    def nudge(self,dx,dy):
        self.x_spin.setValue(self.x_spin.value()+dx); self.y_spin.setValue(self.y_spin.value()+dy)

    def preview_drag(self, action, dx=0, dy=0):
        if action=="get": return (self.offset_x,self.offset_y)
        if not self.screens or self.preview.drag_origin is None: return
        # Use the mouse-down position as the stable origin, avoiding cumulative drag drift.
        _,_,vw,vh=self.virtual_bounds()
        display_scale=min((self.preview.width()-48)/vw,(self.preview.height()-48)/vh)
        start_x, start_y = self.preview.drag_origin
        self.x_spin.blockSignals(True); self.y_spin.blockSignals(True)
        self.x_spin.setValue(start_x + int(dx/max(display_scale,0.001)))
        self.y_spin.setValue(start_y + int(dy/max(display_scale,0.001)))
        self.x_spin.blockSignals(False); self.y_spin.blockSignals(False)
        self.offset_x=self.x_spin.value(); self.offset_y=self.y_spin.value()
        self.render_preview()

    def sharpen_changed(self, val):
        self.sharpen_amount = int(val)
        self.sharpen_value.setText(f"{self.sharpen_amount}%")
        self.render_preview()

    def scale_changed(self,val):
        self.scale=int(val)
        self.scale_slider.blockSignals(True); self.scale_spin.blockSignals(True)
        self.scale_slider.setValue(self.scale); self.scale_spin.setValue(self.scale)
        self.scale_slider.blockSignals(False); self.scale_spin.blockSignals(False)
        self.render_preview()

    def rotate(self,deg):
        self.rotation=(self.rotation+deg)%360
        if self.fit_mode in ("fit", "fill"):
            self.update_base_scale()
        self.render_preview()

    def flip(self,axis):
        if axis=="h": self.flip_h=not self.flip_h
        else: self.flip_v=not self.flip_v
        self.render_preview()

    def reset_transform(self):
        self.rotation=0; self.flip_h=self.flip_v=False; self.render_preview()

    def reset_view(self):
        self.offset_x=self.offset_y=0
        self.scale=100
        self.rotation=0
        self.flip_h=self.flip_v=False
        self.fit_mode="fill"
        self.x_spin.setValue(0)
        self.y_spin.setValue(0)
        self.scale_slider.setValue(100)
        self.scale_spin.setValue(100)
        self.fit_combo.blockSignals(True)
        self.fit_combo.setCurrentIndex(2)
        self.fit_combo.blockSignals(False)
        self.update_base_scale()
        self.render_preview()

    def active_target_size(self):
        if self.mode == "INDEPENDENT" and self.screens:
            screen = self.screens[self.independent_active]
            return screen["w"], screen["h"]
        if self.mode == "CUSTOM" and len(self.screens) >= 3:
            if self.custom_active == "landscape":
                return (self.screens[1]["x"] + self.screens[1]["w"] -
                        self.screens[0]["x"],
                        max(self.screens[0]["h"], self.screens[1]["h"]))
            return (self.screens[2]["w"], self.screens[2]["h"])
        _, _, vw, vh = self.virtual_bounds()
        return vw, vh

    def update_base_scale(self):
        if self.image is None or not self.screens:
            self.base_scale=1.0
            return
        tw, th = self.active_target_size()
        im=self.image.copy()
        if self.rotation in (90,270):
            im=im.rotate(self.rotation,expand=True)
        sx=tw/im.width
        sy=th/im.height
        self.base_scale = min(sx,sy) if self.fit_mode=="fit" else max(sx,sy)

    def fit_image(self,idx):
        if self.image is None:
            return
        if idx==0:
            self.fit_mode="custom"
            self.render_preview()
            return
        self.fit_mode="fit" if idx==1 else "fill"
        self.update_base_scale()
        self.offset_x=self.offset_y=0
        self.x_spin.setValue(0)
        self.y_spin.setValue(0)
        self.scale_slider.setValue(100)
        self.scale_spin.setValue(100)
        self.render_preview()

    def export_wallpaper(self):
        if self.mode == "INDEPENDENT":
            self._save_active_independent_state()
            if not any(st.get("image") is not None for st in self.independent_states.values()):
                QMessageBox.information(self, "No images", "Load an image for at least one display.")
                return
        elif self.image is None:
            QMessageBox.information(self,"No image","Open an image first."); return
        _,_,vw,vh=self.virtual_bounds()
        im = (self.custom_composition() if self.mode == "CUSTOM" else
              self.independent_composition() if self.mode == "INDEPENDENT" else
              self.transformed((vw,vh)))
        path,_=QFileDialog.getSaveFileName(self,"Export wallpaper",str(self.output_path/"trotter-wallpaper.png"),"PNG (*.png);;JPEG (*.jpg)")
        if not path: return
        try:
            suffix = Path(path).suffix.lower()
            if suffix not in (".png", ".jpg", ".jpeg"):
                path += ".png"
                suffix = ".png"
            if suffix == ".png":
                im.save(path, format="PNG", optimize=False)
            else:
                im.save(path, format="JPEG", quality=95, subsampling=0, optimize=True)
            self.status.setText(f"Exported: {Path(path).name}")
        except Exception as e: QMessageBox.critical(self,"Export failed",str(e))

    def apply_wallpaper(self):
        if self.mode == "INDEPENDENT":
            self._save_active_independent_state()
            if not any(st.get("image") is not None for st in self.independent_states.values()):
                QMessageBox.information(self, "No images", "Load an image for at least one display.")
                return
        elif self.image is None:
            QMessageBox.information(self,"No image","Open an image first."); return
        _,_,vw,vh=self.virtual_bounds()
        try:
            composed = (self.custom_composition() if self.mode == "CUSTOM" else
                        self.independent_composition() if self.mode == "INDEPENDENT" else
                        self.transformed((vw,vh)))
            apply_wallpaper_per_monitor(composed, self.screens, self.output_path)
            QMessageBox.information(
                self, "Wallpaper applied",
                "Wallpaper applied separately to each monitor using exact-resolution images."
            )
        except Exception as e:
            QMessageBox.critical(self,"Apply failed",str(e))

    def startup_enabled(self):
        if os.name!="nt": return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,APP_KEY,0,winreg.KEY_READ) as k:
                winreg.QueryValueEx(k,STARTUP_VALUE); return True
        except OSError: return False

    def toggle_startup(self,state):
        if os.name!="nt": return
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,APP_KEY,0,winreg.KEY_SET_VALUE) as k:
                if state:
                    exe=sys.executable
                    if getattr(sys,"frozen",False): command=f'"{exe}"'
                    else: command=f'"{exe}" "{Path(__file__).resolve()}"'
                    winreg.SetValueEx(k,STARTUP_VALUE,0,winreg.REG_SZ,command)
                else:
                    try: winreg.DeleteValue(k,STARTUP_VALUE)
                    except FileNotFoundError: pass
        except OSError as e:
            QMessageBox.warning(self,"Startup setting",str(e))

def main():
    # Keep all monitor coordinates in physical pixels, matching Windows wallpaper SPAN.
    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                pass
    app=QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(make_app_icon())
    app.setQuitOnLastWindowClosed(False)
    w=MainWindow(); w.show()
    sys.exit(app.exec())

if __name__=="__main__":
    main()

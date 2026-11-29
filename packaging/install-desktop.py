#!/usr/bin/env python3
"""Install a KDE application-menu entry for this checkout, without root."""
import os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
launcher = root / "run.sh"
# Desktop Entry quoting is different from shell quoting.
escaped = str(launcher).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
destination = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications/io.dreamttv.DreamTTV.desktop"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(f'''[Desktop Entry]
Version=1.0
Type=Application
Name=Dream TTV
Comment=Turn prose into illustration prompts for animation
Exec="{escaped}" %f
Icon=applications-graphics
Terminal=false
Categories=Graphics;Office;Qt;
MimeType=text/plain;text/markdown;
StartupNotify=true
''', encoding="utf-8")
print(f"Installed {destination}")
print("Dream TTV is now available in your application launcher. Keep this checkout in place.")

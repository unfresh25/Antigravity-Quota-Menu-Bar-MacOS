# Antigravity Quota - Build Instructions

## 📦 Building the App

### 1. Build the app with icon
```bash
# Build the app
pyinstaller "Antigravity Quota.spec"
```

### 2. Create DMG installer
```bash
# Create distributable DMG
./create_dmg.sh
```

The DMG will be created at: `dist/Antigravity-Quota-Installer-1.0.0.dmg`

### 3. Install locally (for testing)
```bash
# Remove old version
rm -rf "/Applications/Antigravity Quota.app"

# Install new version
mv "dist/Antigravity Quota.app" /Applications/
```

## 📤 Distributing to Users

Share the DMG file (`Antigravity-Quota-Installer-1.0.0.dmg`) with users.

**Installation instructions for users:**
1. Download and open the DMG file
2. Drag "Antigravity Quota.app" to the Applications folder
3. Open from Spotlight (Cmd+Space → "Antigravity Quota")
4. The app will appear in the menu bar (no Dock icon)

## 🔧 Requirements

Users need:
- macOS 10.14 or later
- Antigravity must be installed and running
- The language server must be active

## 📝 Files

- `icon.png` - Source icon (1024x1024)
- `Antigravity Quota.spec` - PyInstaller configuration
- `create_dmg.sh` - DMG creation script

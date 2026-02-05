#!/bin/bash
# Script to create a DMG installer for Antigravity Quota

set -e

APP_NAME="Antigravity Quota"
DMG_NAME="Antigravity-Quota-Installer"
VERSION="1.0.0"
SOURCE_APP="dist/${APP_NAME}.app"
DMG_DIR="dmg_build"
FINAL_DMG="dist/${DMG_NAME}-${VERSION}.dmg"

echo "🚀 Creating DMG installer for ${APP_NAME}..."

# Check if app exists
if [ ! -d "$SOURCE_APP" ]; then
    echo "❌ Error: App not found at $SOURCE_APP"
    echo "Please build the app first with: pyinstaller 'Antigravity Quota.spec'"
    exit 1
fi

# Create temporary DMG directory
echo "📁 Creating temporary directory..."
rm -rf "$DMG_DIR"
mkdir -p "$DMG_DIR"

# Copy app to DMG directory
echo "📦 Copying app..."
cp -R "$SOURCE_APP" "$DMG_DIR/"

# Create Applications symlink for easy installation
echo "🔗 Creating Applications symlink..."
ln -s /Applications "$DMG_DIR/Applications"

# Create DMG
echo "💿 Creating DMG..."
rm -f "$FINAL_DMG"

hdiutil create -volname "${APP_NAME}" \
    -srcfolder "$DMG_DIR" \
    -ov -format UDZO \
    "$FINAL_DMG"

# Clean up
echo "🧹 Cleaning up..."
rm -rf "$DMG_DIR"

echo "✅ DMG created successfully: $FINAL_DMG"
echo ""
echo "📊 File size:"
ls -lh "$FINAL_DMG" | awk '{print $5, $9}'
echo ""
echo "🎉 Done! You can now distribute this DMG file."
echo "Users can drag '${APP_NAME}.app' to the Applications folder."

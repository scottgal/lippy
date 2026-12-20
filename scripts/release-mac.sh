#!/bin/bash
# Publish a single self-contained .NET executable in a drag-to-install disk image.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(dotnet msbuild Viewer/Viewer.csproj -nologo -getProperty:Version)
mkdir -p data/releases
out="$PWD/data/releases/lippy-$version-macos-arm64.dmg"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
app="$build/image/lippy.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
dotnet publish Viewer -c Release -r osx-arm64 --self-contained true -p:LippyMac=true \
    -p:Version="$version" -o "$build/publish"
cp "$build/publish/Viewer" "$app/Contents/MacOS/lippy"
icons="$build/lippy.iconset"
mkdir "$icons"
for size in 16 32 128 256 512; do
    rsvg-convert -w "$size" Viewer/Mac/icon.svg > "$icons/icon_${size}x${size}.png"
    rsvg-convert -w "$((size * 2))" Viewer/Mac/icon.svg > "$icons/icon_${size}x${size}@2x.png"
done
iconutil -c icns "$icons" -o "$app/Contents/Resources/lippy.icns"
cp LICENSE "$app/Contents/Resources/LICENSE"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIconFile</key><string>lippy.icns</string>
<key>CFBundleName</key><string>lippy</string>
<key>CFBundleIdentifier</key><string>io.github.scottgal.lippy</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundleVersion</key><string>$version</string>
<key>CFBundleExecutable</key><string>lippy</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
ln -s /Applications "$build/image/Applications"
hdiutil create -ov -format UDZO -fs HFS+ -volname "lippy $version" -srcfolder "$build/image" "$out"
hdiutil verify "$out"
shasum -a 256 "$out"

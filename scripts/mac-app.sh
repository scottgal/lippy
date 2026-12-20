#!/bin/bash
# Local Finder entry point. The Python environment, VLC, weights and clips stay in the checkout.
set -eu
cd "$(dirname "$0")/.."
version=$(dotnet msbuild Viewer/Viewer.csproj -nologo -getProperty:Version)
app="$PWD/lippy.app/Contents"
mkdir -p "$app/MacOS"
dotnet publish Viewer/Viewer.csproj -c Release --no-self-contained -p:NuGetAudit=false -o "$app/MacOS/app" "$@"
cat > "$app/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>lippy</string>
<key>CFBundleDisplayName</key><string>lippy</string>
<key>CFBundleIdentifier</key><string>local.lippy.viewer</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>lippy</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
cat > "$app/MacOS/lippy" <<'LAUNCH'
#!/bin/bash
set -eu
cd "$(dirname "$0")/app"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/usr/local/share/dotnet:$HOME/.dotnet"
exec dotnet "$PWD/Viewer.dll" "$@"
LAUNCH
chmod +x "$app/MacOS/lippy"
plutil -lint "$app/Info.plist"

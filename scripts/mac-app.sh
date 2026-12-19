#!/bin/bash
# Local Finder entry point. The Python environment, VLC, weights and clips stay in the checkout.
set -eu
cd "$(dirname "$0")/.."
app="$PWD/Read My Lips.app/Contents"
mkdir -p "$app/MacOS"
dotnet publish Viewer/Viewer.csproj -c Release --no-self-contained -p:NuGetAudit=false -o "$app/MacOS/app" "$@"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Read My Lips</string>
<key>CFBundleDisplayName</key><string>Read My Lips</string>
<key>CFBundleIdentifier</key><string>local.readmylips.viewer</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>0.1.0</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>ReadMyLips</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
cat > "$app/MacOS/ReadMyLips" <<'LAUNCH'
#!/bin/bash
set -eu
cd "$(dirname "$0")/app"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/usr/local/share/dotnet:$HOME/.dotnet"
exec dotnet "$PWD/Viewer.dll" "$@"
LAUNCH
chmod +x "$app/MacOS/ReadMyLips"
plutil -lint "$app/Info.plist"

#!/bin/sh
# Builds Curlew.app: tools/mac.sh FOLDER
# Signed for this Mac only, unless CURLEW_SIGN names a "Developer ID Application" certificate. With CURLEW_NOTARY, the name of
# what `xcrun notarytool store-credentials` kept, Apple checks it, too, and curlew-macos-arm64.zip is ready to give away.
set -eu
cd "$(dirname "$0")/.."
out=$1
app=$out/Curlew.app
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
version=$(sed -n 's/^    version: "\(.*\)"/\1/p' package.blood)

blood build curlew.main --opt s -o "$work/curlew"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources/licenses" "$work/Curlew.iconset"
cp "$work/curlew" "$app/Contents/MacOS/curlew"
cp LICENSE tools/fonts/*-OFL.txt "$app/Contents/Resources/licenses/"
cp src/js/quickjs/LICENSE "$app/Contents/Resources/licenses/quickjs.txt"
blood_home=$HOME/.blood/toolchains/v$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' package.blood)
cp "$blood_home/LICENSE" "$app/Contents/Resources/licenses/blood.txt"
cp "$blood_home/THIRD-PARTY-NOTICES.md" "$app/Contents/Resources/licenses/blood-third-party.md"

# A Mac icon has a margin of about a tenth on every side
for size in 16 32 128 256 512; do
    for k in 1 2; do
        px=$((size * k))
        name=$work/Curlew.iconset/icon_${size}x$size$([ $k = 2 ] && echo @2x || true).png
        sips -s format png --resampleHeightWidth $((px * 824 / 1024)) $((px * 824 / 1024)) docs/assets/icon.svg --out "$name" >/dev/null
        sips --padToHeightWidth $px $px "$name" >/dev/null
    done
done
iconutil -c icns "$work/Curlew.iconset" -o "$app/Contents/Resources/Curlew.icns"

cat > "$app/Contents/Info.plist" <<END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
    <key>CFBundleIdentifier</key><string>com.usecurlew.curlew</string>
    <key>CFBundleName</key><string>Curlew</string>
    <key>CFBundleExecutable</key><string>curlew</string>
    <key>CFBundleIconFile</key><string>Curlew</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>CFBundleVersion</key><string>$version</string>
    <key>LSMinimumSystemVersion</key><string>15.0</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.developer-tools</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSHumanReadableCopyright</key><string>MIT license</string>
</dict></plist>
END
if [ -n "${CURLEW_SIGN:-}" ]; then codesign --force --options runtime --timestamp --sign "$CURLEW_SIGN" "$app"; else codesign --force --sign - "$app"; fi
codesign --verify --strict "$app"
du -sh "$app"
if [ -n "${CURLEW_NOTARY:-}" ]; then
    ditto -c -k --keepParent "$app" "$work/check.zip"
    xcrun notarytool submit "$work/check.zip" --keychain-profile "$CURLEW_NOTARY" --wait
    xcrun stapler staple "$app"
    spctl --assess --type execute --verbose "$app"
fi
# Without extended attributes: `unzip` would make ._ files of them inside the app, and those break its signature
ditto -c -k --norsrc --noextattr --keepParent "$app" "$out/curlew-macos-arm64.zip"
(cd "$out" && shasum -a 256 curlew-macos-arm64.zip)

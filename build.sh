#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
: "${ANDROID_JAR:?Set ANDROID_JAR to the API 35 android.jar}"
: "${R8_JAR:?Set R8_JAR to r8.jar}"
: "${KEYSTORE:?Set KEYSTORE to the signing keystore path}"
: "${PASS_FILE:?Set PASS_FILE to the signing password file path}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/classes" build
javac --release 8 -classpath "$ANDROID_JAR" -d "$work/classes" android/*.java
java -cp "$R8_JAR" com.android.tools.r8.D8 --min-api 28 --lib "$ANDROID_JAR" \
    --output "$work" "$work"/classes/io/github/gogamid/lamp/*.class
aapt2 compile --dir android/res -o "$work/res.zip"
aapt2 link -I "$ANDROID_JAR" --manifest android/AndroidManifest.xml \
    --version-code 5 --version-name 1.3 -o "$work/base.apk" "$work/res.zip"
zip -jq "$work/base.apk" "$work/classes.dex"
apksigner sign --ks "$KEYSTORE" --ks-pass "file:$PASS_FILE" \
    --out build/Lamp-Shortcut.apk "$work/base.apk"
apksigner verify build/Lamp-Shortcut.apk

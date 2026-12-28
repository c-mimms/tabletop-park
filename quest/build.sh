#!/bin/zsh
# Build out/tabletop-park.apk. Run quest/fetch.sh once first.
set -eo pipefail
cd "$(dirname "$0")/.."
sdk=${ANDROID_HOME:-$HOME/Library/Android/sdk}; tools=$sdk/build-tools/35.0.0
export JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk@17}
ndk=$PWD/reference/android-ndk-r27d
cmake -Wno-deprecated -G Ninja -S engine -B out/build-quest -DCMAKE_BUILD_TYPE=Release -DOPENXR=$PWD/reference/openxr \
    -DJSON_INCLUDE=${JSON_INCLUDE:-/opt/homebrew/opt/nlohmann-json/include} \
    -DCMAKE_TOOLCHAIN_FILE=$ndk/build/cmake/android.toolchain.cmake -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-32 -DANDROID_STL=c++_static >/dev/null
ninja -C out/build-quest park | tail -40
apk=out/quest-apk; rm -rf $apk; mkdir -p $apk/lib/arm64-v8a
$ndk/toolchains/llvm/prebuilt/darwin-x86_64/bin/llvm-strip --strip-debug -o $apk/lib/arm64-v8a/libpark.so out/build-quest/libpark.so
cp reference/openxr/jni/arm64-v8a/libopenxr_loader.so $apk/lib/arm64-v8a/
$tools/aapt2 link --manifest quest/AndroidManifest.xml -I $sdk/platforms/android-35/android.jar -o $apk/base.apk
(cd $apk && zip -qr base.apk lib)
$tools/zipalign -f 4 $apk/base.apk $apk/aligned.apk
key=out/debug.keystore
[[ -f $key ]] || $JAVA_HOME/bin/keytool -genkeypair -keystore $key -storepass android -keypass android -alias debug -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Local debug" 2>/dev/null
$tools/apksigner sign --ks $key --ks-pass pass:android --out out/tabletop-park.apk $apk/aligned.apk
ls -l out/tabletop-park.apk

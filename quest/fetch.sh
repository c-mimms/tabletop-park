#!/bin/zsh
# Fetch what the build needs into reference/: OpenRCT2, zstd, Google's Android NDK and the OpenXR loader. About 900 MB to download, 4 GB on disk.
set -eo pipefail
cd ${0:A:h}/..
mkdir -p reference/downloads
fetch() {
    local file=reference/downloads/$1 url=$2 sum=$3
    [[ -f $file ]] || { print "Downloading $1"; curl -fL --progress-bar -o $file.part $url; mv $file.part $file }
    print "$sum  $file" | shasum -a ${4:-256} -c - >/dev/null || { print "$file is damaged. Delete it and run this again."; exit 1 }
}
if [[ ! -d reference/OpenRCT2 ]]; then
    print "Fetching OpenRCT2"
    git init -q reference/OpenRCT2.part
    git -C reference/OpenRCT2.part fetch -q --depth 1 https://github.com/OpenRCT2/OpenRCT2.git 1c21b3ec0d19e4ca23a74a0eb62bdc715c6f7a22
    git -C reference/OpenRCT2.part checkout -q FETCH_HEAD
    mv reference/OpenRCT2.part reference/OpenRCT2
fi
fetch zstd-1.5.7.tar.gz https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3
[[ -d reference/zstd-1.5.7 ]] || tar -xf reference/downloads/zstd-1.5.7.tar.gz -C reference
fetch openxr-loader-1.1.65.aar https://repo1.maven.org/maven2/org/khronos/openxr/openxr_loader_for_android/1.1.65/openxr_loader_for_android-1.1.65.aar a298c326085b09181c85235fb04d37510939bd30938ed4322c093c09780e8643
[[ -d reference/openxr ]] || unzip -q reference/downloads/openxr-loader-1.1.65.aar -d reference/openxr
fetch android-ndk-r27d.zip https://dl.google.com/android/repository/android-ndk-r27d-darwin.zip 2970926d705988f79baa9b04c51b4f7914dd8c56 1
[[ -d reference/android-ndk-r27d ]] || { print "Unpacking the Android NDK"; unzip -q reference/downloads/android-ndk-r27d.zip -d reference }
print "Ready. Next: zsh quest/build.sh"

#!/bin/zsh
# Build out/tabletop-park.zip, the package for someone who builds nothing. Build the app first, and commit: the source goes in too.
set -eo pipefail
cd ${0:A:h}/..
[[ -z $(git status --porcelain) ]] || { print "Commit first. The package holds the source of the app."; exit 1 }
name="Tabletop Park" to=out/package
rm -rf $to out/tabletop-park.zip; mkdir -p "$to/$name/park"
cd "$to/$name"
root=../../..
cp $root/out/tabletop-park.apk $root/setup/setup.sh $root/setup/README.txt .
cp $root/reference/OpenRCT2/licence.txt LICENCE.txt
cp -R $root/out/home/{data,shapes,rigs} park/
find . -name .DS_Store -delete
print "OpenRCT2: https://github.com/OpenRCT2/OpenRCT2 commit $(git -C $root/reference/OpenRCT2 rev-parse HEAD), in reference/OpenRCT2
zstd 1.5.7: https://github.com/facebook/zstd, in reference/zstd-1.5.7" > $root/out/VERSIONS.txt
git -C $root archive --format zip --add-file out/VERSIONS.txt -o $PWD/source.zip HEAD
cd ..
COPYFILE_DISABLE=1 zip -qr -X ../tabletop-park.zip $name
ls -lh ../tabletop-park.zip

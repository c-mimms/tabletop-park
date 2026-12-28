#!/bin/zsh
# Put Tabletop Park and the player's own copies of the games on a Quest 3 or 3S.
#   zsh setup.sh [RCT2_FOLDER [RCT1_FOLDER]]
setopt null_glob no_case_glob pipe_fail
export LC_ALL=C COPYFILE_DISABLE=1
here=${0:A:h}
app=${TABLETOP_APP:-local.tabletop.rct} apk=${TABLETOP_APK:-$here/tabletop-park.apk}
home=/sdcard/Android/data/$app/files/home

stop() { print -r -- $'\n'"Setup stopped: $1"; exit 1 }
say() { print -r -- $'\n'"$1" }
agreed() { local answer; print -rn -- "$1 [y/n] "; read -r answer && [[ $answer == [yY]* ]] }

# The folder inside $1 called $2, whatever its capitals.
inside() { local found=($1/$2(N-/)); [[ -n $found ]] && print -r -- $found[1] }
has() { local folder=$(inside $1 $2) found; [[ -n $folder ]] || return 1; found=($folder/${~3}(N-.)); [[ -n $found ]] }
isRct2() { has $1 Data 'g1.dat' && has $1 ObjData '*.dat' && has $1 Scenarios '*.sc6' }
isRct1() { has $1 Data 'csg1.dat' || has $1 Data 'csg1.1' || return 1; has $1 Scenarios '*.sc4' }

# Look in the usual places, then ask.
gameFolder() {
    local check=$1 title=$2 given=$3 folder
    if [[ -n $given ]]; then
        $check ${given%/} && print -r -- ${given:A} && return
        print -ru2 -- "$given is not an installed copy of $title."; return 1
    fi
    for folder in {$HOME,$HOME/Downloads,$HOME/Desktop,$HOME/Documents,$HOME/Games,/Applications,/Volumes/*,$HOME/Library/Application\ Support/Steam/steamapps/common}/*roller*coaster*(N-/); do
        if $check $folder; then
            print -ru2 -- "Found $title in $folder"
            print -r -- $folder; return
        fi
    done
    while true; do
        print -ru2 -- "Choose the folder where $title is installed. A window is open for this."
        folder=$(osascript -e "POSIX path of (choose folder with prompt \"Choose the folder where $title is installed\")" 2>/dev/null) || return 1
        $check ${folder%/} && print -r -- ${folder%/} && return
        print -ru2 -- "That folder does not hold an installed copy of $title. It must contain folders named Data and Scenarios."
    done
}

print "Tabletop Park setup"
[[ -f $apk && -d $here/park/data && -d $here/park/shapes && -d $here/park/rigs ]] || stop "some files of this package are missing. Unpack the whole download again."

say "Step 1 of 4: your games"
rct2=$(gameFolder isRct2 "RollerCoaster Tycoon 2" $1) || stop "RollerCoaster Tycoon 2 is needed."
rct1=$(gameFolder isRct1 "RollerCoaster Tycoon 1" $2) || {
    agreed "RollerCoaster Tycoon 1 was not found. Go on without it? Its parks and many of its rides will be missing." || stop "no copy of RollerCoaster Tycoon 1."
    rct1=
}

say "Step 2 of 4: the tool that talks to the headset"
adb=$here/tools/platform-tools/adb
[[ -x $adb ]] || adb=$(whence -p adb) || adb=$HOME/Library/Android/sdk/platform-tools/adb
if [[ ! -x $adb ]]; then
    print "This needs Google's free Android platform tools (about 15 MB), from dl.google.com."
    print "By downloading them you accept Google's terms: https://developer.android.com/studio/terms"
    agreed "Download them into this folder?" || stop "the Android platform tools are needed."
    mkdir -p $here/tools
    curl -fL --progress-bar -o $here/tools/platform-tools.zip https://dl.google.com/android/repository/platform-tools-latest-darwin.zip || stop "the download failed."
    ditto -xk $here/tools/platform-tools.zip $here/tools || stop "the download could not be unpacked."
    adb=$here/tools/platform-tools/adb
fi
print "Ready."

say "Step 3 of 4: your headset"
said= headset=
while [[ -z $headset ]]; do
    list=$($adb devices -l 2>/dev/null)
    ready=(${(f)"$(print -r -- $list | awk '$2 == "device" && /model:Quest_3/ { print $1 }')"})
    if (( $#ready == 1 )); then headset=$ready[1]; break; fi
    if (( $#ready > 1 )); then now="More than one Quest is connected. Unplug all but one."
    elif [[ $list == *unauthorized* ]]; then now="Put the headset on and choose Allow in the window that asks about USB debugging."
    else now="Connect the Quest 3 or 3S with a USB cable, and turn it on. Developer mode must be on: see README.txt."; fi
    [[ $now == $said ]] || print -r -- $now
    said=$now; sleep 2
done
on() { $adb -s $headset "$@" </dev/null }
print "Connected."

# Everything that goes over, laid out as the app wants it.
work=$(mktemp -d) || stop "no room for temporary files."
trap 'rm -rf -- $work' EXIT
mkdir -p $work/home/rct2
for part in data shapes rigs; do ln -s $here/park/$part $work/home/$part; done
lay() {
    local part from; from=$1 to=$2; shift 2
    for part in $@; do
        local folder=$(inside $from $part)
        [[ -z $folder ]] || ln -s $folder $work/home/$to/$part
    done
}
lay $rct2 rct2 Data ObjData Scenarios Tracks
[[ -z $rct1 ]] || { mkdir $work/home/rct1; lay $rct1 rct1 Data Scenarios Tracks }
need=$(du -skL $work/home | cut -f1)
free=$(on shell df -k /sdcard | awk 'END { print $4 }')
(( free > need + 500000 )) || stop "the headset needs $((need / 1024 + 500)) MB free and has $((free / 1024)) MB."

say "Step 4 of 4: copying about $((need / 1024)) MB"
on shell am force-stop $app
answer=$(on install -r $apk 2>&1) || {
    [[ $answer == *UPDATE_INCOMPATIBLE* ]] && stop "another build of Tabletop Park is on the headset. Remove it there first. That also removes its saved parks."
    stop "the app could not be installed. $answer"
}
print "The app is installed. Copying the games..."
on shell "mkdir -p $home" || stop "the app's folder could not be made."
tar -cLf - --format ustar --no-mac-metadata --no-xattrs --exclude .DS_Store -C $work/home . | $adb -s $headset shell -T "tar -xf - -C $home" || stop "copying failed. Check the cable and run this again."
on shell "cd $home && chmod 777 . && chmod -R 777 $(cd $work/home; print *)" || stop "the app's files could not be opened up."

print "Checking every file..."
(cd $work/home && find -L . -type f ! -name .DS_Store -exec md5 -r {} + | sort) > $work/here
on shell "cd $home && find data shapes rigs rct2 rct1 -type f -exec md5sum {} + 2>/dev/null" | sed 's/  / .\//' | sort > $work/there
wrong=$(comm -23 $work/here $work/there | wc -l)
(( wrong == 0 )) || stop "$((wrong)) files did not arrive whole. Run this again."

say "Done. All $(($(wc -l < $work/here))) files arrived. In the headset, open the app library, choose Unknown sources, then Tabletop Park."

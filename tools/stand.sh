# Collect the pictures of some objects from the game: zsh tools/stand.sh NAME...
# Writes out/stand/NAME/ for the other shape tools.
cd ${0:A:h}/..
for o in $@; do
    mkdir -p out/stand/$o
    ( out/build-mac/stand $PWD/out/home $o out/stand/$o 4000 2>&1 | tail -1 | sed "s/^/$o: /" ) &
done; wait

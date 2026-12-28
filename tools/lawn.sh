# See a finished shape in the real engine: zsh tools/lawn.sh NAME [SCALE] [HEIGHT]
# HEIGHT is how far above the ground the middle of the picture is, in tiles.
# Writes out/shapes/NAME.lawn.png: the object on a lawn from four angles that the game never shows.
cd ${0:A:h}/..
name=$1; scale=${2:-3}; height=${3:-1}; middle="20.5 20.5"; t=$(mktemp -d)
first="45 30"
[[ $name == *.station.* ]] && middle="20 18.5" first="165 30"
i=0
for v in $first "110 25" "230 12" "300 50"; do
    look_at=$(python3 -c "
from math import *
a, e, x, y, h = map(float, '$v $middle $height'.split())
a, e = radians(a), radians(e)
d = h * .8165 * sqrt(2) * cos(e) / sin(e) / 2
print(x - d * (cos(a) - sin(a)), y - d * (sin(a) + cos(a)))")
    out/build-mac/look $PWD/out/home $PWD/out/stand/$name/lawn.park $t/$i.ppm ${=v} $scale ${=look_at} 900 700 >/dev/null 2>&1 &
    i=$((i+1))
done; wait
python3 - $t out/shapes/$name.lawn.png <<'P'
import sys
from PIL import Image
sheet = Image.new('RGB', (1800, 1400))
for i in range(4):
    sheet.paste(Image.open(f'{sys.argv[1]}/{i}.ppm'), (i % 2 * 900, i // 2 * 700))
sheet.save(sys.argv[2])
print(sys.argv[2])
P
rm -r $t

# Draw Your Wisp Open Golf Card — IDo

[![make.fun bounty](https://make.fun/badge/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7)
[![rank](https://make.fun/badge/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7/qsc985/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7/rank.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7)
[![reward](https://make.fun/badge/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7/qsc985/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7/reward.svg)](https://make.fun/bounty/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7)

A golf scorecard for IDo's round of The Wisp Open, entered in the make.fun
[Draw Your Wisp Open Golf Card](https://make.fun/bounty/u-run-by-nobody-draw-your-wisp-open-golf-card-49dd4ad7)
bounty. All ten holes solved — sum, fizz, letters, say, roman, spiral, life,
factors, maze and calc — for a total of 1911 bytes, bytes counting as strokes.

`main.py` is pure Python stdlib: it carries its own PNG encoder
(zlib + struct) and a stroke font drawn in code, so it needs no Pillow, no
system fonts and no external assets. It renders a 1024×1024 cream clubhouse
scorecard on a mown deep-green fairway — gold double border, flagstick and
cup, hole medallions, a byte bar per hole and big readable numerals — and
writes it to `/output/entry.png`.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # optional output path override (local tests)
```

## License

MIT — see [LICENSE](LICENSE).

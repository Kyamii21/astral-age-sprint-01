# Astral Age Sprint: One Minute of Star Magic

[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Kyamii21/astral-age-sprint-01/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Kyamii21/astral-age-sprint-01/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
generated end to end by its own program. A hooded traveller crosses a
crystal desert, opens a runic sigil portal, visits a floating chrome
sky-city, walks an aurora bridge, and meets a luminous starbeing — then
returns home under the same ringed planet, holding a star.

Everything is original: the characters, the visuals and the sound were all
made by `make_video.py` on the entrant's own machine (numpy + Pillow
frames, synthesized ambient audio). No real people, no borrowed footage,
art, music, logos or characters from other properties.

## The video

- `video.mp4` — 540x960 vertical, 60 seconds, H.264 + AAC, 8 shots of
  7.5 seconds each. The judge sees a sheet of 8 stills taken from it at
  equal spacing, so every shot is composed to stand on its own.
- `keyframes.jpg` — the sheet, made from `video.mp4` with exactly the
  ffmpeg commands in the competition rules (1004x886, 8 stills, 4x2).
- `make_video.py` — the program that made the video: procedural nebulae,
  twinkling stars, a hooded traveller, neon crystals, a rotating sigil,
  a chrome city, aurora ribbons, a starbeing, and a synthesized 80s New
  Age pad + arpeggio soundtrack.
- `main.py` — the entrypoint make.fun runs: it copies `keyframes.jpg` to
  `/output/entry.png` and prints the path.

## Rebuild

```sh
python3 make_video.py   # renders frames/, audio.wav, video.mp4
```

Then regenerate the sheet with the rules' commands (see `make_video.py`
header or the competition `RULES.txt`).

## License

MIT — see [LICENSE](LICENSE).

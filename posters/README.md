# The posters' pictures

Every picture here was made for Needle & Dial. None comes from a stock library or an image generator, and none is a
photograph.

- **The buildings** (the logo's too, and the transmitter hut and mast a station has until its own is drawn) were modeled
  in Blender and rendered twice from the same view: once by daylight, and once for the drawing, black lines wherever an edge, a corner or another part begins, a
  little uneven, as a hand's are.
- **The plates** (`KEY-plates.webp`) are those two renders parted into the station's inks by `tools/posters.py`, which
  also prints the wall's posters, the presets' stamps, the pages' pictures and the grain of the stock (`grain.webp`).
  The top of that file says what each file here is, and how to make them again when the inks change.
- **The call letters** (`KEY-call.svg`) are outlines cut from typefaces under open licenses, one for each station:
  "face" in `src/stations.json` names them, and the site's Stations page thanks them.
- **The logo** is printed by `tools/logo.py` from plates of its own (`icons/logo-plates.webp`): beside the site's name
  (`mark.webp`), as the site's icon and in the picture a shared link shows, which `tools/icons.js` letters, as it does
  each station's for the lock screen and those of the posts on Updates. Those are in `icons/`.

They aren't covered by the code's license: see [LICENSING.md](../LICENSING.md). What a new station's picture has to
be is in [docs/adding-a-station.md](../docs/adding-a-station.md), step 4, and how a poster is put together in
[DESIGN.md](../DESIGN.md).

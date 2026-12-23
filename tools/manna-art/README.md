# Manna Catch art
Python + Blender (`pip install bpy pillow shapely`) models for the game's characters, items, camp and logo. Nothing here ships with the site.
1. `python3 scene.py dawn 864 1872` (then day, dusk, night) renders the camp.
2. `python3 sprites.py eli` (then eli2, tirzah2 for the Sabbath robes, items, cloud, logo; see sprites.py for the baskets, lamb and medals) renders the sprites.
3. `python3 pack.py` packs everything into `site/games/manna/` and writes the frame positions into `manna.js`.
The scripts use `/tmp/art` as the working folder and need Lilita One (SIL Open Font License) there as `lilita.ttf`.

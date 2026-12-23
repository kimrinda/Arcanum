# Arcanum

You are a skeleton mage in a bright walled kingdom surrounded by villages, dirt roads, tall meadow grass, broad canopy forest, dry leaves falling from the canopy, green leaves riding the same gusts that bend the grass, a clear living river, a bridge, a lake, and old ruins. Explore the royal keep, market, gardens, towers, farm fields, and homes outside the gates, then approach a gate to raise its portcullis or break your own way through the walls. Unlock twenty spells, shape a nine spell loadout, face a rival skeleton mage, and turn ground, water, trees, and buildings into part of every combo.

**Play in your browser:** https://kimrinda.github.io/Arcanum/

Version 2.10.1 corrects the crayon castle regression from 2.10.0. Atlas padding is clipped inside each tile so material colors no longer bleed across the atlas, and castle, roof, cloth, window, moss, and leaf tiles are remapped to a natural stone, timber, plaster, slate, and sage palette while preserving texture detail. Version 2.10.0 focused the first minute on the spawn plaza, fountain, house lane, gates, meadow edge, and river approach. Original procedural signs, awnings, benches, planters, facade trim, and rooted trees dress the route, while per vertex finish data gives stone, plaster, cloth, leaves, brass, glass, and wet surfaces one material language. Chunked instancing, adaptive render scale, and selective fountain and river reflections keep the richer district inside the existing staged size cap. The index budget rises from 890,000 to 910,000 bytes for this felt quality slice, with no padding assets.

## How to play

- **WASD** to move, **mouse** to look in every direction and aim, **click** or **E** for Grave Shard, your default damage skill. Tap for a fast bone shard, hold to charge a heavier piercing one, and **Space** to jump.
- **1 to 9** cast the nine spells in your loadout. Press **Tab** to open the skill picker, press 1 to 9 to choose a slot, then click a spell. Tap, hold, steer, pour, draw, or release according to the spell verb.
- The nine default spells are Giant Fireball, Lightning Spear, Magic Circle, Meteor Fall, Soul Nova, Gravechill, Kingsgale, Rootbound, and Ember Psalm.
- Unlock Hexwall, Cyclone Shepherd, Kingdom Teeth, Tomb Chains, Starfall Script, Oathline, Gravefall, Hollow Star, Ancestor Echo, Still Hour, and Violet Conjunction at wave 8.
- Open the visual **Grimoire** in the menu, in settings, or between waves to assign spell medallions to nine slots.
- **Shift** to dash. You have three dash charges.
- **Hold right click** or **F** for a mana ward. Right click and **Escape** cancel an active cast.
- On mobile, play in landscape with the left joystick, drag the right side up, down, left, or right to look, and tap or hold the skill icons. Draw spells use the same held finger.
- Controller: left stick moves, right stick looks, LB and RB select a spell, RT casts, LT wards, A fires Grave Shard, tap or hold to charge, Y jumps, X dashes, B cancels, and Start opens settings.
- Open the gear menu for volume, camera and controller sensitivity, quality, shake, flash, reduced motion, HUD and touch scale, left handed layout, toggle charge, aim assist, key remapping, records, and reset options.

## Modes and records

Wave mode grows through slimes, bats, goblins, dire wolves, giant spiders, skeletons, dark mages, orcs, mimics, and a stone golem boss every five waves. Crosshair and mobile aim target each monster body center with lead, and projectiles use swept capsule collision so short goblins and fast bolts still register. The playable kingdom is four times the area of the old walled core, with a wide plaza and roads, open meadow, clustered west forest islands with broad clearings and trails, an east river and bridge, a southeast lake and ruins, and mountain boundaries. The player skeleton is an original Blender model with human walk and run gaits with heel strike, toe off, flight phase, and phase synced blending, plus strafe, backpedal, dash, jump start, jump air, land, cast, ward, hurt, and death clips blended from local movement. The monster roster is original Blender work with per species rigs and idle, move, windup, attack, hurt, and death clips, plus strafe and flee for the goblin and stagger, summon, and rock throw for the stone golem. The kingdom architecture comes from an original modular Blender castle kit with instanced walls, towers, houses, and props over the same colliders and destruction proxies. Grave Shard, the always ready default damage skill, throws a carved bone and soul shard with a curved ribbon trail, and every spell charge gathers at the staff crystal with milestone chimes, a drawn target sigil, and an audible overcharge warning. Magic Circle is drawn on the ground in stages, outer ring, glyph bands, polygon ring, carved sigil shards, and rune pillars under a translucent dome, before it locks and blasts. Ribbon shaped spells scorch, crack, freeze, soak, grow, and stain the ground, with hit stop, slow motion, camera impact, and mass based knockback. Fire spreads through fuel and wind, river water has a carved bed, current, wading depth, a bridge, and a shallow ford, and it splashes at your feet, freezes, and carries lightning, with steam reserved for fire and Meteor impacts, and no tree or castle structure is immune to destructive magic: a direct full charge Meteor fells trees and breaches walls, towers, houses, gates, the fountain, and the keep can crack, burn, freeze, fall, and leave passable rubble. A full charge Meteor in low wet ground can break the aquifer, open a real crater, and fill it with groundwater that boils under fire, carries lightning, freezes under Gravechill, and clears under Rootbound. Crack networks, lifted earth slabs, wood splinters, roof tile shards, bent metal, crystal fragments, torn stall cloth, split trees, and material specific collapse sounds stay pooled for PC performance. Organic garden beds with soil, stone borders, flowers, and narrow upright grass replace rectangular core plots, contact shadows ground the skeleton and monsters, and the fountain combines translucent arcs with animated ripple foam and splash spray. Chimney smoke bends with the wind, dragonflies hover over the river, fish rings spread on the water, pollen drifts in the light, and footsteps sound different on grass, dirt, stone, wood, mud, leaf litter, and shallow water. The kingdom repairs part of its damage between waves and fully resets for a new run.

**Rival Duel** is a best of three fight against a rival skeleton mage using the same mana, cooldown, dash, ward, and telegraph rules. **Daily Challenge** uses a date seed and a local ghost of your best run. Local records track waves, score, kills, spell casts, hits, damage, badges with progress, run history, personal top runs, daily and weekly bests, duel rating, and death causes. Profiles can be exported, imported, restored from a local backup, or reset. A playtest report can be downloaded locally from settings. Nothing is uploaded automatically.

Arcanum can be installed as a landscape web app where the browser supports it. The first visit needs the pinned Three.js modules online. After a successful load, the service worker caches the app shell and those exact modules for offline play. Updates wait for player confirmation instead of reloading during a wave.

<details>
<summary>Run, validate, or build on the game</summary>

Start a local server from the project folder, then open the address shown in your terminal:

```bash
python3 -m http.server 8000
```

GitHub Pages deploys through GitHub Actions. Validation runs first. The workflow stages only `index.html`, `.nojekyll`, `manifest.webmanifest`, `sw.js`, `CREDITS.md`, and `assets`. Development tools, Blender files, and this README are not staged.

Run the local validation script before publishing:

```bash
node tools/check.mjs
```

The checker validates JavaScript syntax, required systems, duplicate ids, version sync, staged file list, size budgets, forbidden files, asset contracts, licence entries, hashes, PNG and GLB headers, WAV duration, peak, RMS, loudness, clipping, PWA icons, and deterministic offline synth analysis.

Add `?debug` to the local game address to expose `window.ArcanumLab` for seeded checks, fixed-step simulation, starter and unlock casting, loadout changes, rival duel, daily mode, fake gamepad and touch input, replay parity, state hash, performance reports, world, camera, quality budget, river steam, village, vegetation, run gait, living leaves, living world, render resolution, grass stability, camera input, gate, gate lane, layout, nine skill, jump, destruction acceptance, crater pond, broken world, and reset checks, scene benchmarks, and an `OfflineAudioContext` audio probe. Quality can be forced with `?q=low` or tuned with values such as `?qv=grass:8000,shadow:512,particles:500,samples:0`.

Painted textures and fantasy sound effects are original repository assets generated by `tools/generate_textures.py` and `tools/generate_audio.py`, with canvas and synthesized WebAudio fallbacks. The player model at `assets/models/skeleton.glb` is an original Blender asset generated by `blender/experiments/build_skeleton.py`, with idle, walk, run, strafe, backpedal, dash, jump start, jump air, land, cast, ward, hurt, and death clips. Monster models, the modular castle kit, the nature kit, and the hero spell meshes in `assets/models/` are original Blender assets generated by the scripts in `blender/experiments/`. If a model fails to load, the built-in procedural version remains as fallback. Asset rules, fallbacks, budgets, hashes, and licence requirements live in `assets/manifest.json`. Credits and third party licence notes live in [CREDITS.md](CREDITS.md).

Release checklist: run validation, start a local server, check menu and gameplay, cast starter and unlock spells, change the loadout, start a duel, resize to phone landscape and portrait, confirm the skill bar stays on one line, confirm the staged file list, then publish one commit and verify the live page.

</details>

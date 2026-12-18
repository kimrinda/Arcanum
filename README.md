# Arcanum

You are a skeleton mage trapped inside a walled kingdom. Explore its streets, market, gardens, towers, and royal keep while monster waves pour through the gates. Unlock nineteen spells, shape a five spell loadout, face a rival skeleton mage, and turn the kingdom ground into part of every combo.

**Play in your browser:** https://kimrinda.github.io/Arcanum/

## How to play

- **WASD** to move, **mouse** to look and aim, **click** for a basic spell.
- **1 to 5** cast the spells in your loadout. Tap, hold, steer, pour, draw, or release according to the spell verb.
- Starter spells are Giant Fireball, Lightning Spear, Magic Circle, Meteor Fall, and Soul Nova.
- Unlock Gravechill, Kingsgale, Rootbound, Ember Psalm, Hexwall, Cyclone Shepherd, Kingdom Teeth, Tomb Chains, Starfall Script, Oathline, Gravefall, Hollow Star, Ancestor Echo, and Still Hour.
- Open the **Grimoire** in the menu, in settings, or between waves to assign unlocked spells to five slots.
- **Shift** to dash. You have three dash charges.
- **Hold right click** or **F** for a mana ward. Right click and **Escape** cancel an active cast.
- On mobile, play in landscape with the left joystick, drag the right side to look, and tap or hold the skill icons. Draw spells use the same held finger.
- Controller: left stick moves, right stick looks, LB and RB select a spell, RT casts, LT wards, A fires a basic spell, X dashes, B cancels, and Start opens settings.
- Open the gear menu for volume, camera and controller sensitivity, quality, shake, flash, reduced motion, HUD and touch scale, left handed layout, toggle charge, aim assist, key remapping, records, and reset options.

## Modes and records

Wave mode grows through slimes, bats, goblins, dire wolves, giant spiders, skeletons, dark mages, orcs, mimics, and a stone golem boss every five waves. Spells scorch, crack, freeze, soak, grow, and stain the ground. Fire spreads through fuel and wind, trees and stalls react, roofs and battlements can fall, and debris stays behind.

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

The checker validates JavaScript syntax, required systems, duplicate ids, version sync, staged file list, size budgets, forbidden files, asset contracts, licence entries, hashes, PNG and GLB headers, audio headers, PWA icons, and deterministic offline synth peak, RMS, loudness, and clipping.

Add `?debug` to the local game address to expose `window.ArcanumLab` for seeded checks, fixed-step simulation, starter and unlock casting, loadout changes, rival duel, daily mode, fake gamepad and touch input, replay parity, state hash, performance reports, and an `OfflineAudioContext` audio probe. Quality can be forced with `?q=low` or tuned with values such as `?qv=grass:8000,shadow:512,particles:500,samples:0`.

A Blender model exported as `assets/models/skeleton.glb` replaces the built-in skeleton mage when it contains idle, walk, and cast clips. A starter script is available at `blender/generate_skeleton.py`. Asset rules, fallbacks, budgets, and licence requirements live in `assets/manifest.json`. Credits and third party licence notes live in [CREDITS.md](CREDITS.md).

Release checklist: run validation, start a local server, check menu and gameplay, cast starter and unlock spells, change the loadout, start a duel, resize to phone landscape and portrait, confirm the skill bar stays on one line, confirm the staged file list, then publish one commit and verify the live page.

</details>

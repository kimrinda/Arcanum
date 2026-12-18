# Arcanum

You are a skeleton mage trapped inside a walled kingdom. Explore its streets, market, gardens, towers, and royal keep while monster waves pour through the gates.

**Play in your browser:** https://kimrinda.github.io/Arcanum/

## How to play

- **WASD** to move, **mouse** to look and aim, **click** for a basic spell.
- **Hold 1** to charge Giant Fireball, then release. A quick tap casts it at once.
- **Hold 2** to charge Lightning Spear, then release. The spear plants where it lands before the sky answers.
- **Hold 3** to steer Magic Circle, then release to lock it in place.
- **Hold 4** to gather and steer Meteor Fall. A quick tap drops a smaller meteor.
- **Tap 5** for a Soul Nova burst, or **hold 5** to open the Soul Domain.
- **Shift** to dash. You have three dash charges.
- **Hold right click** or **F** for a mana ward. Right click also cancels an active cast, and **Escape** cancels safely.
- Open the gear menu for volume, camera sensitivity, quality, shake, flash, FPS, records, and reset options.
- On mobile, play in landscape with the left joystick, drag the right side of the screen to look, and tap or hold the skill icons.

Face slimes, bats, goblins, dire wolves, giant spiders, skeletons, dark mages, orcs, mimics, and the stone golem. Every wave grows stronger, and a boss waits every five waves. Spells scorch, crack, freeze, grow, and stain the kingdom ground. Fire spreads through fuel and wind, trees and stalls react, roofs and battlements can fall, and debris stays behind. Local records track waves, score, monster kills, spell use, combos, and badges.

<details>
<summary>Run or build on the game</summary>

Start a local server from the project folder, then open the address shown in your terminal:

```bash
python3 -m http.server 8000
```

GitHub Pages deploys through GitHub Actions. The workflow stages only the playable site files, including `index.html`, `assets`, and `.nojekyll`. Development tools are not staged.

Run the local validation script before publishing:

```bash
node tools/check.mjs
```

Add `?debug` to the local game address to expose `window.ArcanumLab` for seeded state checks, fixed-step simulation, casting, spawning, wave control, and quality control.

A Blender model exported as `assets/models/skeleton.glb` replaces the built-in skeleton mage. A starter script with a named armature and simple idle, walk, and cast actions is available at `blender/generate_skeleton.py`.

</details>

# Arcanum

You are a skeleton mage trapped inside a walled kingdom. Explore its streets, market, gardens, towers, and royal keep while monster waves pour through the gates.

**Play in your browser:** https://kimrinda.github.io/Arcanum/

## How to play

- **WASD** to move, **mouse** to look and aim, **click** for a basic spell.
- **Hold 1** to charge Giant Fireball, then release. A quick tap casts it at once.
- **Hold 2** to charge Lightning Spear, then release. The spear plants where it lands before the sky answers.
- **3** Magic Circle, **4** Meteor Fall, **5** Soul Nova.
- **Shift** to dash.
- Open the gear menu to turn sound on or off and adjust camera sensitivity.
- On mobile, play in landscape with the left joystick, drag the right side of the screen to look, and tap or hold the skill icons.

Face slimes, bats, goblins, dire wolves, giant spiders, skeletons, dark mages, orcs, mimics, and the stone golem. Every wave grows stronger, and a boss waits every five waves. Spells scorch, crack, and stain the kingdom ground, shake banners and stalls, break crates and barrels, and leave debris behind.

<details>
<summary>Run or build on the game</summary>

Start a local server from the project folder, then open the address shown in your terminal:

```bash
python3 -m http.server 8000
```

GitHub Pages deploys through GitHub Actions. The workflow stages only the playable site files, including `index.html`, `assets`, and `.nojekyll`.

A Blender model exported as `assets/models/skeleton.glb` replaces the built-in skeleton mage. A starter script with a named armature and simple idle, walk, and cast actions is available at `blender/generate_skeleton.py`.

</details>

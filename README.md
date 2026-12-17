# Arcanum

You are a skeleton mage trapped inside a walled kingdom. Explore its streets, market, gardens, towers, and royal keep while monster waves pour through the gates.

**Play in your browser:** https://kimrinda.github.io/Arcanum/

## How to play

- **WASD** to move, **mouse** to look and aim, **click** for a basic spell.
- **1** Giant Fireball, **2** Lightning Spear, **3** Magic Circle, **4** Meteor Fall, **5** Soul Nova.
- **Shift** to dash.
- Open the gear menu to turn sound on or off and adjust camera sensitivity.
- On mobile, play in landscape with the left joystick and drag the right side of the screen to look.

Face slimes, bats, goblins, dire wolves, giant spiders, skeletons, dark mages, orcs, mimics, and the stone golem. Every wave grows stronger, and a boss waits every five waves.

<details>
<summary>Run or build on the game</summary>

Start a local server from the project folder, then open the address shown in your terminal:

```bash
python3 -m http.server 8000
```

GitHub Pages deploys through GitHub Actions. The workflow stages only the playable site files, including `index.html`, `assets`, and `.nojekyll`.

A Blender model exported as `assets/models/skeleton.glb` replaces the built-in skeleton mage. A starter script is available at `blender/generate_skeleton.py`.

</details>

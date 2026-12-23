# Credits and Licences

Arcanum game code, procedural models, the Blender skeleton mage, monster roster, modular castle kit, nature kit with broken wall and fallen tree variants, and hero spell mesh models and animation clips, painted textures, procedural signage, per vertex finish shading, physical synthesis sound effects, synthesized fallback audio, icons, and interface art are original work for this project. The Blender source scripts live in `blender/experiments/`, including the skeleton, goblin, biped monsters, creature monsters, castle kit, and nature kit builders. Texture and sound generators live in `tools/generate_textures.py` and `tools/generate_audio.py`.

Three.js 0.160.0 is loaded from the pinned jsDelivr CDN and is licensed under the MIT License by the Three.js authors. The service worker caches those exact modules after a successful online load so later visits can work offline. No Three.js source is modified by Arcanum.

Vegetation workflow research used MIT licensed Blender skill checklists for canopy clusters, scattering masks, LOD budgets, and wind weights as references only. The shipped nature kit generator, geometry, textures, and placement code are original Arcanum work, and no external vegetation code or asset is copied into this repository.

No third party model, music, recording, artwork, or raw licensed asset is shipped in this repository. The shipped GLB models are original Arcanum work with their source scripts in the repository. Any future model must follow `assets/manifest.json`, include a clear redistribution licence, and pass `node tools/check.mjs` before release.

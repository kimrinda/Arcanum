# Credits and Licences

Arcanum game code, procedural models, the Blender skeleton mage model and animation clips, painted textures, physical synthesis sound effects, synthesized fallback audio, icons, and interface art are original work for this project. The skeleton source script lives in `blender/experiments/build_skeleton.py`. Texture and sound generators live in `tools/generate_textures.py` and `tools/generate_audio.py`.

Three.js 0.160.0 is loaded from the pinned jsDelivr CDN and is licensed under the MIT License by the Three.js authors. The service worker caches those exact modules after a successful online load so later visits can work offline. No Three.js source is modified by Arcanum.

No third party model, music, recording, artwork, or raw licensed asset is shipped in this repository. The shipped skeleton GLB is original Arcanum work with its source script in the repository. Any future model must follow `assets/manifest.json`, include a clear redistribution licence, and pass `node tools/check.mjs` before release.

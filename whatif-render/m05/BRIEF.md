# m05: "What if you jumped into Saturn?" (40.92 s, 1080x1920, 30 fps)

The audio is final: `audio/m05.m4a` holds the voice, the score and real SFX, already mixed and loudness-normalised. The picture has to land on these times; the sound effects are placed on them.

## Look
- Stylized 3D in Blender Cycles on the GPU: bright, saturated and clean, like a premium animated short. No photoreal grit.
- The hero is **"you"**: a small, chunky cartoon astronaut.
  - Big round glass bubble helmet, with an expressive face visible inside: big white eyes with dark pupils, eyebrows and a mouth.
  - Coral-red suit (#FF6B5E), cream boots and gloves.
  - From 9.6 s the "magic suit" is **gold** with a soft glow.
  - This is our own character. Do not copy anyone's.
  - Big eyes are the point: the reference channels win on a face the viewer can read. Animate the face at every beat: blink, widen, worry, grin.
- Saturn is a pale gold/cream banded sphere with rings. The interior layers read as clear colour zones:
  - cream ammonia clouds;
  - deeper amber haze;
  - dark brown-red hot zone;
  - silver liquid-metal hydrogen.
- Camera language: punchy push-ins, a slight handheld drift, and a fast whip or cut between shots.
- Keep the area y = 1380-1520 px clear of important detail; burned-in captions go there. Labels go top-left, at y ≈ 300-470.

## Shot list (times in seconds, must match)
| Shot | Time | Picture | What the voice says |
|---|---|---|---|
| 1 | 0.0-2.0 | Wide hero shot of Saturn and its rings. A tiny "you" stands in an open spaceship hatch, the ship's edge in the foreground. At **0.85** you leap toward Saturn, arms out. | "What if you jumped into Saturn?" |
| 2 | 2.0-6.2 | Push in toward Saturn. At **3.2** a cutaway wedge slices open and shows gas layers all the way down, with no rocky surface. You look down, worried. | "First problem. There's no ground. Saturn is basically one giant ball of gas." |
| 3 | 6.2-9.35 | Atmospheric entry: you streak in head-first with an orange-white plasma glow and a trail. Shake builds. At **9.35**, a flash whiteout. | "You'd hit the atmosphere at almost eighty thousand miles an hour and burn up like a meteor." |
| 3b | 9.35-12.3 | Out of the flash, a sparkle burst at **9.65** reveals the gold magic suit. You give a thumbs-up at **10.8** with a cocky grin. | "So, fine. We'll give you a magic suit." |
| 4 | 12.3-16.8 | Falling through cream-white ammonia ice clouds. Ice crystals stream **sideways** fast (1,000 mph winds) and you tumble a little. Whoosh-bys at 13.5 and 15.0. | "You fall through clouds of ammonia ice, in winds over a thousand miles an hour." |
| 5 | 16.8-22.2 | Light dies to near black (**16.9-17.6**). A red heat glow rises from below (**18.5**). Pressure (**19.8-21.8**): the suit visibly squeezes and dents slightly and the face strains. | "It gets dark. Then hot. Then the pressure crushes harder than the bottom of the deepest ocean." |
| 6 | 22.2-25.6 | Sparkling diamonds rain down around you, catching light. Clinks at 22.6, 23.5 and 23.9. A diamond **bonks your helmet at 24.6** with a comic reaction (eyes cross, a little dizzy). | "Some scientists think it actually rains diamonds down here." |
| 7 | 25.6-29.8 | You plunge into a glossy silver liquid-metal ocean at **25.9**: chrome reflections and a slow ripple, then submerged. | "Deeper still, hydrogen gets squeezed so hard it turns into liquid metal." |
| 8 | 29.8-34.2 | Slow sinking through dark chrome depths. You drift and slow, and come to a gentle stop at **32.95**, floating suspended with a "huh" face. | "And you never hit a floor. You just sink... and sink... until the planet itself stops you." |
| 9 | 34.2-40.92 | Whip to a gag: a giant white bathtub floating in space, with **Saturn bobbing in the water like a rubber duck** and its rings resting on the surface. "You" sit on the tub rim in a towel, waving at **39.8**. Tap drips at 35.6 and 37.2, bubbles pop at 38.9. | "Oh, and the weirdest part? Saturn is so light, it would float in water. You'd just need a bathtub bigger than the planet." |

## Deliver
1. Render frames to `frames/0001.png..1228.png` (1080x1920, 30 fps, 1228 frames). A 720p low-sample draft first is fine.
2. `python comp.py frames m05_saturn.mp4` adds the labels, the speed counter and the word captions (Fredoka font, bundled) and muxes `audio/m05.m4a`.
3. Check the output: 40.9 s, captions readable, labels not covering the face.
4. Save it to `Desktop\WhatIf_Finals\m05_saturn.mp4`.
5. Make a 60-75 MB copy and upload it to Buffer as an asset. Do not schedule it; the main thread schedules.

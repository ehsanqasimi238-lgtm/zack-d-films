# Scene plan: CONTENT-20261218-0001 "Your Shadow Stopped Following You"

30 s · 3 blocks · 20 hard cuts (~1.5 s average) · 9:16 · night street, cobalt ambient + one amber lantern.
Shot starts are tied to script words (project.json "shots"), so the cuts follow the real voice timing.
Times below come from the estimated timing (2.7 words/s); the cloud run re-times them from the real narration.

## The physical trick (it's real optics, built so Blender computes it)
One lantern streetlamp, bulb at 3.6 m. The cat sits on a bracket just below and beside the bulb, so its
real Cycles shadow is projected ~6x bigger onto the sidewalk ahead, with the ears at the far end.
You start inside it (it looks like your shadow), walk out of it, and it stays.

## Asset roster (each built once and reused in every shot)
| Asset | Used in | States |
|---|---|---|
| ENV_street: sidewalk + curb + road + cobalt brick wall + far buildings with amber windows | all | - |
| PROP_lamp: lantern streetlamp, amber point light (small radius = crisp shadow), cat bracket | all | - |
| CH_you: stylized hoodie figure (primitives), walk cycle, turn, wave | hook→wave, behind, size, lookup | walking / stopped / waving |
| CH_cat: orange tabby (primitives), glowing eyes, eyelids | lamp (hidden in glare), behind (tiny), cat, onlamp, judging | hidden / revealed / slow blink |
| SHADOW_cat: the real cast shadow | hook→monster, onlamp | - |
| ANN_red: neon frame round the big shadow, ear ring, glowing "?" | stays, size, ears, monster | pop / pulse |
| ANN_green: dashed light rays, cat outline, demo block outline | behind, blocked, closer, bigger, cat, onlamp | build-on |
| DEMO_block: dark cube with green outline that slides toward the bulb | blocked, closer, bigger | moving |

## Block 1 (0–10 s)
| # | Shot (word) | Size / angle | Action | Annotation | Camera |
|---|---|---|---|---|---|
| 1 | hook (0) | WIDE high, behind-left | you stroll under the lamp, big shadow ahead | hook text | slow push |
| 2 | feet (4) | LOW ground POV | sneakers stepping through the shadow | - | tracks forward |
| 3 | stop (8) | MED side | you walk out; the shadow doesn't move | red frame pops | drift + crash zoom |
| 4 | keep (12) | MED from ahead, looking back | you walk toward camera, shadow left behind | red frame | dolly back |
| 5 | stays (16) | TOP-DOWN | big still shadow vs your small moving one | red frame pulse | slow descend |
| 6 | lamp (22) | LOW close on lantern | amber bulb bloom (cat hidden in the glare) | - | tilt up |
| 7 | behind (27) | WIDE eye level from ahead | you, lamp behind you | green dashed rays bulb→ground | push |

## Block 2 (10–20 s)
| # | Shot (word) | Size / angle | Action | Annotation | Camera |
|---|---|---|---|---|---|
| 8 | size (30) | WIDE side | you (stopped) beside the huge shadow | red frame pulse | lateral drift |
| 9 | ears (34) | MACRO top-down on ears | two pointy ear shapes on the pavement | red ring pops | crash zoom |
| 10 | wave (39) | OTS over your shoulder | you turn and wave at the shadow | - | handheld |
| 11 | nowave (41) | TOP-DOWN | your small shadow waves, big one is still (gag) | - | static, deadpan |
| 12 | monster (45) | GROUND low, along the shadow | it looms | red "?" pops, shake | push-in |
| 13 | no (50) | WIDE | hard reset | - | crash zoom out |
| 14 | blocked (51) | SIDE on the lamp | rays fall to the ground, the block cuts one | green rays | drift |

## Block 3 (20–30 s)
| # | Shot (word) | Size / angle | Action | Annotation | Camera |
|---|---|---|---|---|---|
| 15 | closer (57) | SIDE | block slides toward the bulb | green outline | follow |
| 16 | bigger (65) | HIGH on the ground | its real shadow grows huge | - | pull up |
| 17 | lookup (70) | POV tilt | from the shadow up to the lamp | - | whip tilt |
| 18 | cat (73) | LOW hero | the cat on the bracket beside the bulb | green outline pops | push |
| 19 | onlamp (76) | WIDE | lamp, tiny cat, giant shadow | green dashed line bulb→cat→ears | slow orbit |
| 20 | judging (79) | MACRO cat face | slow, unimpressed blink (gag beat) | - | slow push |

Checks: size/angle changes on every cut · macro shots: 9, 20 · gag beats: 11, 20 · green = reveal/how it
works, red = the threat · every shot maps to roster assets.

### Camcorder films

Use this style for a place or an object that someone seems to have really filmed: a hand-held 1999 tape camera, a
hand-cranked 1900 film camera, or a cut from one to the other. Default to 25 seconds, 1920x1080, 60 fps, with sound.

`media-film new PROJECT --style camcorder` copies a ten-second film that already uses both cameras. Replace its subject
and its keys, and keep its look. Everything in the motion guide below about working order, `createFilm`, cuts and stills
also holds here.

### The camera is a person

`createOperator` turns a few keys into a filmed move. Each key says when the operator decides something: where they
stand, what they point at, how far they zoom and, with `focus`, what the lens should find. Springs then carry the weight,
so the camera arrives late, overshoots and settles. Leave at least 1.4 seconds between keys. A key at every cut starts
the operator afresh. Use `kicks` when the operator is startled, and `focusStart` to open out of focus.

Move for a reason: find a thing, notice the next one, step back, zoom in. Motor zoom is slow, so give it a second.

### The two looks

`film.look` returns `tapeLook` or `crankLook` for a time. Tape takes `wear`, `tear` for a failing picture, `smear` and an
`overlay` from `createStamp`. Hand-cranked film takes `wear`, `gate` for its width, and `iris` with `irisCenter` to close
on a point. Pass scene time through `steppedTime` in hand-cranked shots, so the action steps at 16 pictures a second.

Set `grain` to 0 in `film.finish`, because each look has its own. Hand-cranked film is colour blind and adds a halo to
white, so light it about a third as bright as tape and check that paper still shows its texture.

### Sound comes from the scene

Take each sound's time, size and loudness from what the scene does. Keep event times, speeds and places in files that
both `film.js` and `score.js` import, with the operator in one of them. `aimCamera.motion(time)` returns how fast the
camera walks, turns and zooms, which drives handling noise and the zoom motor. `aimCamera.hear(place, time)` returns the
distance and side of anything that makes a sound.

### Drawing it

A long film can take the graphics chip for many minutes. `media-film render PROJECT --silent --start 0 --end 4` draws one
stretch without sound. Join the stretches, then add the sound with `rescore`.

### Light and detail

`shot.scatter(number)` gives each sub-frame its own point on a light. Pass it to `placeSpot` for soft shadows and to
`createSky` for the darkening where things touch. Use a different number for each light. These need 16 samples or more.
Strong blur shows separate ghosts below about 64, so `film.samples` may be a function of time that spends them there.

Put 1 unit at 10 cm, build from real sizes with `createKitbash`, and fill the frame: worn edges, labels, cables, paper,
something out of focus in front. One warm lamp against one cold source reads as a room at night.

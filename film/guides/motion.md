### Motion films

Use this style for type, shapes, diagrams and fast loops. Default to 20 seconds, vertical 1080x1920, 60 fps, with music.

### Working order

Work in this order: 1) read the subject's real material, so every claim on screen is true; 2) write the shot list; 3)
run `media-film new PROJECT --style motion` and read the three starter files, which show the whole contract; 4) build
one shot at a time and look at a `still` before starting the next; 5) write the score from the same `timeline.js`; 6)
render at full quality in the background, run `check`, then look at frames taken from the delivered film. After a change
to the sound alone, use `rescore`, which keeps the drawn frames.

### Contract

`createFilm` returns a function of time alone. Each frame averages several draws at shifted times, so state carried
between calls smears. Never use `Math.random`, `Date`, timers or a stepped simulation; use `seededRandom` and
closed-form motion, or compute a simulation into arrays before returning.

List every hard cut in `film.cuts`: averaging stops at a listed cut, while an unlisted one leaves a ghost of both
shots. List in `film.hits` only impacts that must be heard. Create scenes, lights and materials in the setup, because
allocating inside the frame function exhausts the GPU. Colors above 1 glow. Helpers are exported by `media-film/kit`,
`media-film/mixer` and `media-film/instruments`, with every instrument also taking `level`, `pan`, `wet` and `duck`.
Use `stream` for a steady pour, wind or hum, and `sweep` only for a rise or fall.

### Inspection

Draw a whole-film `sheet`, a `sheet --cuts`, then full-quality stills of the busiest moment and of every shot with
words. Ghosted edges in a draft come from its few samples; judge blur only at full quality.

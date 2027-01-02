"""What could serve a region with fewer satellites than one Walker shell (docs/regional_beyond_walker.md)?

The files, in the order to read them.

Two shells:

- `split_band.py`: two shells that slip past each other in their planes and along their orbits. Proven.
- `exact_coverage/planes_in_step.py`: two shells whose satellites slip and whose planes do not.
- `mixture_bound.py`: how few satellites any mixture of inclinations needs at least.
- `locked_room.py`: from that, an estimate of what two shells in full step could save.
- `locked_search.py`: a search for such pairs.

Irregular constellations, as a covering problem:

- `covering_problem.py`: the problem on a grid; `bands_and_tracks.py` sets it up for a band or a region.
- `choose_copies.py`: a first choice on the grid.
- `push_apart.py`: satellites moved freely until no gap is seen; `descent.py` is its optimiser.
- `check_and_repair.py`: the exact check, and small repairs.
- `irregular_search.py`: all of this for one number of satellites.
- `smallest_irregular.py`: one number after the other, for a region.
- `irregular_bands.py`: the same question for a whole band.

Around them: `flown_check.py` looks at a design again with other code and with SGP4, and `savings.py` says
what it is worth. `questions.py` lists what is asked, `tables.py` makes the rows, and `command.py` is
`walkersim synthesize beyond-walker`.
"""

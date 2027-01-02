# The website

`walkersim serve` runs a website, "Optimal Walker Constellation Synthesis", on which anybody can ask two questions about a part of the Earth: how many satellites it takes to cover it, and
how high so many satellites can always stand above it. The answer is a constellation with its pictures. When several people ask at once, they wait in a queue.

The website is the command line with a queue in front (decision D56). A job is one `walkersim` command in a process of its
own, `walkersim synthesize numerical` or `best-elevation` for a search (decision D60), followed by the commands that draw the result. The page of a result shows an ordinary result folder, which can be
downloaded and opened with the command line. The website itself computes, searches and plots nothing.

![The first page: the two questions, a place, a map with the latitude band that is covered and its mirror band, pictures of 10, 20 and 30 degrees, and the number of satellites that must be in view, the orbit height, and how the orbits are calculated: perfect circles, proven, or also with SGP4, tested](images/website_start.png)

## Start it

```bash
make                       # once, installs everything
uv run walkersim serve     # then open http://127.0.0.1:8000
```

| Option | Meaning |
|---|---|
| `--host 127.0.0.1` | The address to listen on. The default is reached from the same machine only; `0.0.0.0` from every network the machine is in |
| `--port 8000` | |
| `--data runs/website` | The folder with the queue (`jobs.sqlite`) and the results (`jobs/<id>/`). Only one server may use it |
| `--workers 1` | Jobs that run at the same time |
| `--public` | The limits of a site for everybody, in place of a laptop's ("The settings") |
| `--settings FILE` | Settings that differ from these, as TOML |

Stop it with Ctrl+C. Nothing is lost: what was running waits in its old place, and a search goes on from the orbit heights it
had finished. This also holds if the server is killed. Pages
that are still being sent after 5 seconds are cut off.

## Use it

1. Choose one place or several, the minimum elevation, how many satellites must always be in view, the orbit height, a Walker Delta, a Walker
   Star or both, and how many orbital planes at most. Every question has an answer already, so one click on "Find the smallest number" works.
   Common places are there to tap, a few letters find any other, and each chosen place is a button that takes it away again
   ("Choosing places"). If this website cannot finish a search in its time, it says so above the button, and what it will do instead.
2. Wait. The page says how many jobs are ahead and, once similar jobs have finished on this server, about how long that
   takes. As soon as a number of satellites is proven to be enough, it is the headline. Below it stands what is proven so far: up to how many
   satellites nothing is enough, for each kind of constellation, whether a smaller number may still come, and the choices with fewer
   planes as they are found. It also says how far the search is and where it ends at the latest (`how_far.py`): "Checked up to 349 satellites. The answer is the
   first number that is enough, 528 at the latest." It gives no remaining time, because the estimate can be wrong by a factor of two.
3. Read the result: the number of satellites, and the choice between fewer satellites and fewer orbital planes, a line for each. "Look at it" draws
   the pictures of any line, in a job of its own of about ten seconds; its page begins with what is proven of the line and whether its margin has room for real orbits, and then tells of the day that was followed.
   A star in the table marks a line that would leave gaps if all its satellites flew 7 km lower (`without_room` of the result, `real_orbits.py`). Then follow what is covered, what the other kind of constellation would need, every orbit height, and
   what was searched. The pictures come one after the other. "Why not fewer?" shows the smaller constellation that comes closest,
   at its worst moment.
4. "For engineers" opens the Walker notation with phasing, angles and margins, the configuration, the commands that repeat the job, and
   the files. "Why does a design fail?" judges any Walker constellation that somebody names. The figures with all symbols and settings are
   drawn when somebody asks for them there. "Advanced" on the first page is the same search as text. The questions and the text follow
   each other; the text can say more, for example the simulation of one constellation, or a grid search
   (`walkersim synthesize grid`) with ground stations. The page of a grid search says that it is one.

![The result for Greenland: 45 satellites in 9 orbital planes, the choice down to 68 satellites in 2 planes, a picture of them around the Earth, and the latitude bands that they cover](images/website_result.png)

**The second question.** "How good can N satellites be?" is a tab above the first page and a link above every page. Both questions are one
form (`question` in `form.py`): the number of satellites takes the place of the minimum elevation, everything else stays as it was answered. From
the result of each question the other is one tap away, with everything carried over and a round number filled in
(`other_question.py`): 45 satellites for 20° over Greenland, "How good can 60 be?", 24.99°, "How many satellites does it take for 30°?".

- The answer has two sides, both from the search itself: the elevation that the constellation guarantees, and one that is proven to be out of
  reach (`none_reaches_deg`), mostly a hundredth of a degree above. If fewer satellites do better than all, it also says what exactly so many do.
- The table shows what fewer orbital planes cost. The pictures take the guaranteed elevation for the minimum elevation.
- Too few satellites are an answer: "5 satellites are not enough", and how many it takes at least. If a limit was set, by the visitor or by this
  website, no page says what satellites cannot do, only what none "of those searched" does, and names the limit.
- While the search runs, the page says what is guaranteed so far, and up to how many planes nothing does better.

![The result on a phone: 24.99 degrees above the horizon with at most 60 satellites, the way back to the first question, a drawing of the angle, and what fewer orbital planes cost](images/website_best_elevation_phone.png)

"My searches" lists what was asked for from the same browser. Everybody who has the address of a result can open it; the
addresses cannot be guessed. A script uses the same jobs as JSON: the page `/scripts` has an example.
It names places with `"places": ["Denmark", "Norway"]` beside the `configuration`, whose `latitude_range_deg` they replace; `/api/places` lists the names.

**Several places.** One constellation serves them all. The search covers a band around the whole Earth, from the smallest to the
largest distance from the equator that any of the places has: Denmark (54.6° to 57.8° north) and New Zealand (34.4° to 52.6°
south) need 34.4° to 57.8°. The side of the equator makes no difference, because half an orbit later every satellite is at the opposite
point of the Earth (`src/walkersim/geometry/northern_image.py`). So:

- The configuration holds the northern band, whatever the places. Their names are kept with the job, for its title, for its pictures and for
  "Change the search". A band that a visitor sets by hand is searched as it is, in the south or across the equator too.
- The map shows the band that was asked for, and lighter its mirror image. The page says what lies there, from the list of places and
  the map's own share of land.
- The pictures show the side where the places are: the simulated day has its users in the south, or in both bands (the option `--side` of both searches). The globe is seen from above the middle of the places, or from above the first if they are far apart.
- What lies between the places is served as well. If two searches would probably need fewer satellites in all, the page says so. It compares
  the numbers that `search_cost.py` expects and speaks up below 80 %. Checked at 20°, one height at a time:

| Places | One search | Two searches | The page advises two |
|---|---|---|---|
| Kenya, Norway | 112 | 13 + 42 | yes |
| Kenya, Norway, 550 km | 252 | 22 + 95 | yes |
| Kenya, Northern Cyprus | 72 | 13 + 38 | yes |
| 4.2° to 13.9° (Nigeria), 47.2° to 55.1° (Germany) | 102 | 25 + 40 | yes |
| The same, 550 km | 252 | 66 + 92 | yes |
| Greece, Iceland | 75 | 42 + 32 | no |
| 24.0° to 45.6°, Greenland | 98 | 63 + 46 | no |
| Denmark, New Zealand | 63 | 39 + 60 | no |

**What a visitor waits for.** From the click, one job at a time on one processor with the public limits, on 31 December 2026, with nobody ahead. The machine
has four processors and had six to seven programs to run, so on one of its own everything is up to twice as fast:

| Search (first page, 1000 km and 20° unless said) | Smallest | A number that is enough | Proven that fewer are not | All choices with fewer planes | With all pictures |
|---|---|---|---|---|---|
| Greenland | 45 in 9 planes | 1 s | 2 s | 4 s | 10 s |
| Denmark | 35 in 35 | 1 s | 1 s | 2 s | 9 s |
| Kenya | 13 in 1 | 1 s | 1 s | 7 s | 13 s |
| Greenland, two in view | 74 in 37 | 1 s | 4 s | 7 s | 13 s |
| Greenland, eight heights | 33 in 33, from 1200 km | 1 s | 2 s | 61 s | 70 s |
| The whole Earth | 112 in 7 | 2 s | 9 s | 33 s | 39 s |
| The whole Earth, 550 km | 252 in 12 | 10 s | 63 s | 195 s | 203 s |
| The whole Earth, 550 km, blocked view (up to 25 planes) | 510 in 17 | 7 s | 14 s | 138 s | 147 s |

The first number comes so soon because the search looks for the smallest Walker Star first. A size has one layout of a Star for each number of planes, and
many of a Delta. Then follows the smallest Delta, and only then what fewer planes cost. The first number can therefore be larger than the final one: with
both kinds, the Delta can still be smaller. For one kind alone it cannot, because sizes are settled in their order. So the page says "are enough", and
"fewer are not enough" only once no kind is left that could be smaller. At a lower orbit height nothing smaller can come. The pages do not work
this out: the search says it in `answer_is` (`docs/api.md`). If some smaller constellation is too close to call, the result says so in a line of
its own.

The same for the second question, with 60 satellites from 1000 km unless said. The machine had about five programs to run:

| How good can they be? | Guaranteed | First design | Both sides of the answer | With all pictures |
|---|---|---|---|---|
| The paper's region (54.58° to 83.67° north), 56 satellites | 20.39° in 4 planes | 2 s | 9 s | 15 s |
| Greenland | 24.99° in 10 | 1 s | 10 s | 15 s |
| Greenland, 61 satellites, which is a prime number | 24.99° with 60 | 1 s | 18 s | 23 s |
| Greenland, two in view | 16.83° in 60 | 1 s | 7 s | 13 s |
| Greenland, eight heights | 29.36° in 10, from 1200 km | 1 s | 72 s | 78 s |
| Greenland, 200 satellites | 42.34° in 8 | 2 s | 102 s | 108 s |
| Denmark | 31.36° in 15 | 1 s | 8 s | 13 s |
| Kenya, 20 satellites | 33.02° in 1 | 7 s | 7 s | 12 s |
| The whole Earth, 66 satellites | 12.54° in 6 | 3 s | 21 s | 27 s |
| The whole Earth, 150 satellites | 25.52° in 10 | 9 s | 135 s | 143 s |
| The whole Earth, 240 satellites, 550 km (up to 25 planes) | 19.39° in 12 | 17 s | 243 s | 250 s |

The first design here is only the first: with one or two planes it guarantees little, and the number rises while the search goes on.

An open page looks again after a tenth of the time that it has waited, so a number is seen up to that much later than it is there. The
pictures take about six seconds for every search. Every command starts Python and its libraries anew, about 1 s; the globe is about
0.5 s of drawing and 1.5 s of preparing the scene and writing the file; a map is projected and laid out in 1 to 2 s.

**When the time is over.** A job may take 10 minutes on a public website. A search is told to end after 85 % of that, in whole minutes (`--max-minutes 8`), so that there is
time for the pictures. This shorter time is the one that every sentence about a search names: the warning on the first page, the page while it runs, and the result. Only the queue and jobs of
other kinds speak of the 10 minutes. The 2 minutes that are left are enough: of the largest search that was tried (the whole Earth from 550 km, two in view, 482 satellites) the
pictures took 8 s, and the last step of a search, which looks for larger margins and looks at the clock only between the two kinds, 28 s. Without the pictures a result is still shown. The search writes what is proven as it goes (`progress.py` in `src/walkersim/synthesis/smallest/` and `best_elevation/`), so it always leaves a result: the page shows
the number that is enough, whether fewer may be, up to which size nothing is, how many heights were finished, and what makes a search
quicker. If nothing was found, it says up to which size nothing is enough. A search that is stopped with the server continues where it was.

**The limit of planes.** The website sets none if it can do without. How long a search takes is estimated before it is queued (below). If it would not
finish without a limit, it gets one of 25 planes (`plane_limit.py`). The first page says so above the button, the result beside the number, and one
click searches again with more planes, if that will finish. A search for Walker Stars only gets no limit, because with fewer planes it is not
quicker. If it will probably not finish even so, the first page says that too, and what
will be shown. A visitor can set a limit for a reason of their own ("How many orbital planes at most?"); the result then says "you allowed".

What that means for the first page, by the estimate, for its eight common places and Greenland, both kinds of constellation, the three
minimum elevations, one, two and four in view, and the five answers about the height, 405 searches:

| With as many planes as it takes | Searches | Which |
|---|---|---|
| Finishes | 287 | Every single height with one in view, except the whole Earth from 550 km with a blocked view |
| Finishes with the 25 planes of the website | 70 | Mostly low orbits with two or four in view, and "Compare" for a wide band |
| Is stopped after 8 minutes and shows what it has | 48 | "Compare" with four in view or with a blocked view and two in view; 550 km with a blocked view and four in view; and the whole Earth in a few more |

The 25 are enough for an answer everywhere: with 12 planes nothing covers the whole Earth from 550 km with a blocked view. For Greenland or
Norway no choice comes near that limit.

**The limit of satellites.** The second question is refused if the search would not finish from a single orbit height even with the 25 planes, and the page
says so at once, with the number that this website can do for the region (`most_satellites` in `plane_limit.py`). A stopped search is no answer here: it has come to a few planes only, and
after 8.5 minutes knew 13° for 500 satellites over the whole Earth from 550 km, where a finished one has 19.5° for 250. If only several heights together take too long,
the search runs, begins with the greatest height, and the page says before that the lower ones may be missing.

| Region, both kinds of constellation, 10 minutes | Satellites at most |
|---|---|
| Denmark, Norway | 430, 400 |
| Greenland, the Nordic countries up to the North Pole | 390, 370 |
| Europe without Russia, India, Australia, Africa, United States of America | 320, 300, 290, 280, 280 |
| Kenya, the whole Earth, the tropics | 260, 240, 200 |

For Greenland and the eight common places, at the five answers about the height and one, two or four in view, 135 searches for each number:

| Satellites | Finish | Finish with the 25 planes of the website | Eight heights that are stopped | Refused |
|---|---|---|---|---|
| 24 | 135 | | | |
| 60 | 132 | | 3 | |
| 100 | 114 | 3 | 18 | |
| 150 | 108 | | 27 | |
| 200 | 96 | 12 | 27 | |
| 250 | 48 | 36 | 21 | 30 |

**The words.** The pages use the words of the field, such as orbital plane and inclination, and explain them in one place:
"Orbital mechanics 101", below every page and closed until somebody opens it or follows one of the words, which are links. Each word is
written once, in `Terms` in `src/walkersim/plotting/plain_words.py`; the entries are in `src/walkersim/web/orbital_mechanics.py`, and
`term_links.py` makes the links. A shell is all satellites with one orbit height and one inclination, which is the whole of a constellation
here; the circle of satellites that follow each other is an orbital plane. Tests fail if a word has no entry, leads nowhere, or if a number in
the text is wrong. Four entries have a moving picture
(`moving_pictures.py`), a stored file that a command makes: `docs/plotting.md`, "The moving pictures of the website".

A number of a proof is printed so that what is printed holds (D55): margins are rounded down by the function that the command line uses
(`margin_text`), what real orbits would cost is rounded up (`rounded_loss` in `lower_orbits.py`), and inclinations and distances between planes are not rounded (360°/7, not 51.43°). `tests/web/test_numbers_hold.py` reads them back.

Visitors see pictures drawn with `--plain`: the same commands and the same drawing, with titles and legends in the same words. Only the map of
the satellites in view has colours of its own. They are in the folder `pictures/` of a result. The pictures with all symbols and settings
are under "For engineers", once somebody has asked for them: a job of its own (`figures`) simulates the day again, with what
these figures need, and draws them all.

**More than one satellite in view.** With "At least two", the whole answer is about two: its sentences and titles, "Why not fewer?", the
legends and colours of the pictures, the commands and the table of designs. A configuration of a simulation cannot say how
many satellites are needed, so a job that follows a design of a search keeps the number in its request
(`JobRequest.min_satellites_in_view`), and the commands that draw get `--min-satellites-in-view`. The simulated day itself
counts all satellites in view, whatever is needed; its shares of coverage and its gaps count from one satellite on, so the page of
such a day speaks of the fewest that were in view instead.

**Orbits with SGP4.** "How are the orbits calculated?" has two answers: perfect circles, proven, which is the default, and "also with SGP4,
tested" (decision D64). The job is the same command with `test_with_sgp4 = true` in its configuration. When everything is proven for circles, it lays
a grid around the proven designs and searches it with SGP4 and sampled places (`sgp4_grid.py` and `sgp4_test.py` in
`src/walkersim/synthesis/smallest/` have the rule and its reasons):

| | The grid | Why |
|---|---|---|
| Satellites | from 10 % below the smallest proven number to 25 % above; the first size that passes ends the search | In the south SGP4 can need fewer: the most seen is 95 in place of 100. What lies above costs nothing |
| Planes | all up to 25, or up to those of the smallest proven design if the grid then stays below 100 000 designs | More planes make the grid of the Deltas large. The page says when the smallest proven one was left out |
| Inclination of a Delta | 5° to either side of the proven ones, in steps of 1/8° | A design with more than 0.0625° of margin cannot fall between two steps, if that is left over with SGP4, which takes 0.08° at 1000 km and 0.12° at 550 km. One with less can, and then the answer is larger. The page says that nothing between two steps was tested. In seven grids 10° to 18° wide, every layout that passed did so within 4.7° of the proven ones |
| Distance between the planes of a Star | a seam of 0.5 to 1.125 times the other distances, in steps of at most half a degree | The one open angle of a polar Star. It costs little |

Both kinds of constellation are searched, the second only for fewer satellites than the first has found. Designs pass two short stages from three start times. Of
the smallest size and its fewest planes, one design then has to pass two more tests. If a gap turns up in either, the next design is tested.

1. **The closer look** (`src/walkersim/synthesis/closer_look.py`). After a few minutes the satellites form the same pattern again, only turned about the Earth's axis. So it looks at one
   repeat of the pattern, at all latitudes and longitudes in steps of 0.2°, and then goes closer and closer to the lowest points of every half degree of latitude. The page names the lowest
   elevation that it found. It takes about 0.2 s.
2. **The long stage** from 3 start times: 2146 places at 6441 moments, over 16 days from each. The moments are random, one in every 11 minutes.

Every sampled search does the same (decision D66), with `walkersim synthesize grid` too and with links to ground stations as a requirement. Only, without `num_confirming_start_times` every design that passes the
short stages goes through both tests, and not only the one that is shown. Why there are two:

- **Random moments** find what even steps can never see. Even steps of 660 s can keep time with the pattern, and another start time begins with the same pattern over another side of the Earth. With SGP4, 110 satellites
  in 10 planes from 800 km repeat theirs every 550 s. At even steps, three such designs for 40° to 60° south passed the long stage from all of 20 start times, though the highest satellite stands 0.4° to 0.7° too low
  at the worst moment. At random moments each failed from every one of them.
- **The closer look** finds shallow gaps, which are so small that the long stage misses them however its moments are spread. `tools/known_gaps.py` counts designs with a shallow gap that the exact check knows, on
  perfect circles:

| How many pass | Designs | The short stages | and the long stage from 3 start times | or from 20 | Time for each |
|---|---|---|---|---|---|
| Chosen because they pass the short stages: even steps only | 121 | 121 | 41 | 14 | 0.51 s |
| The same designs: random moments and the closer look | 121 | 97 | 1 | 1 | 0.19 s |
| As they come: even steps only | 458 | 87 | 28 | 11 | 0.11 s |
| As they come: random moments and the closer look | 458 | 87 | 1 | 1 | 0.06 s |

A design that covers takes 0.1 to 0.2 s longer than before, 0.9 to 1.1 s in all. The long stage had 20 start times here until the closer look was there. They took 4 to 6 s and found nothing that the closer look had missed.

The result begins with the answer for SGP4 and what was tested, compares it with the proven one, and says what the exact check makes of the same design on
circles. Nothing about SGP4 is called proven. SGP4 is the usual model of real satellites and not a complete one, and the pages
say what it lacks: it has the Earth's J2, J3 and J4; no finer field and no sunlight; below 5900 km no Sun and Moon; and drag is set to 0 here. All orbits are frozen ones from the
start; circles that are left alone swing twice as far. It makes satellites fly about 7 km lower over the far north and higher over the far south, so the two
sides of the equator are not alike: places in the south are tested there, and for places on both sides the northern band is taken, the harder one. New
Zealand takes 55 satellites with SGP4; the same band in the north 60.

| From one orbit height, 20° | Proven for circles | With SGP4 | That design on circles | The proof | The test | Designs tested |
|---|---|---|---|---|---|---|
| Greenland, 1000 km | 45 in 9 planes | 45 in 9 | covers, margin 0.188° | 3.5 s | 7.8 s | 17 876 |
| The paper's region, 1000 km | 56 in 4 | 56 in 4 | covers, 0.124° | 2.7 s | 6.8 s | 12 136 |
| The whole Earth, 550 km | 252 in 12 | 252 in 12 | has a gap, 19.998° near the equator | 183 s | 27 s | 1 560 |
| Greenland, 550 km | 118 in 118 | 126 in 6 | covers, 0.136° | 18 s | 32 s | 71 089 |

Measured on one processor of a shared machine on 1 January 2027, with the command, when the long stage had 20 start times and there was no closer look. With the closer look and 3 start times, the test of Greenland took 5.8 and 6.2 s, and with it and 20 start times 10.0 and 10.2 s; of the paper's region 4.9 and 5.4 s against 8.9 and 9.6 s. The designs found are the same. On the website with its public limits, from the click to both answers: 11, 12, 75 and 56 s. The
whole Earth gets the limit of 25 planes there, which makes its proof quicker. Each of these designs was tested again with 10 007 other places every 43.7 seconds for 5
days from two other dates: no gap.

- **What would take too long.** The test is part of the estimate. If the search would not finish, it gets the limit of 25 planes, and if that is not enough, it is
  refused: the test comes last, so a search that is stopped says nothing of SGP4.
- **Several orbit heights.** The test is done at that of the answer only. The first page says so, and so does the result.
- **A search that is there already.** `--test-with-sgp4` on the folder of a finished search, with the same configuration, only adds the test.
- **Two or more in view** cannot be tested: a sampled search looks for places without any satellite. The page says to choose one of the two.
- **The second question** does not offer it. Its answer is an elevation to a hundredth of a degree, and each elevation would take a grid of its own. The page says so, and to ask the
  first question with the angle that was found.

**Choosing places.** Eight common places (`COMMON_PLACES` in `places.py`) are there to tap. The other 356 are shown only when something is typed,
at most five: names that begin with it, then those in which a later word does, then those that have it inside, then those that begin
with nearly the same letters, with one mistake for every four letters typed ("swizerland"). Other names count too, such as "Danmark" or "USA". Of
equals, the shorter name goes first. Towns are not in the list, but a capital leads to its country, after the places that fit as well by their own name: "Nuuk" finds "Greenland, all of
it, with Nuuk". The capitals are those of Natural Earth. Jerusalem is left out, because whose capital it is is disputed. For any other town the page says to type the country. A chosen place goes away only when somebody takes it away or sets a band of their own. The place that the page
opens with is marked as an example, and the first choice replaces it.

**Who is next:** the oldest job of the visitor who has waited longest. A visitor waits from the moment they asked or, if one of
their jobs has finished since, from then on; while a job of theirs runs, they come after everybody who is not being served. So
visitors take turns, and somebody with twenty jobs delays a newcomer by the running job only. Network addresses take turns by the
same rule, and the visitors at one address share its turns: many cookies give nobody more. Equal questions are one job, and
the second person gets the first one's result.

**What is kept:** results, until there are too many or they take too much room; then the oldest go. A job that is cancelled before
it started is forgotten at once.

## The settings

A TOML file with any of these. The defaults suit a laptop and its owner. `--public` changes the ones that have a value in the
third column (`src/walkersim/web/data/public.toml`, which comes with the program, so that no copy of it gets old on a server); a
file given with `--settings` goes before both.

| Setting | Default | `--public` | Meaning |
|---|---|---|---|
| `num_workers` | 1 | 3 | Jobs that run at the same time. `--workers` goes before it |
| `threads_per_job` | 0 | 1 | Processors that one job uses. 0 shares all but one of the machine's between the workers |
| `niceness` | 10 |  | How much a job stands back for other programs: 0 not at all, 19 the most |
| `device` | none |  | The GPU for simulations: `"gpu"` or its name ("A GPU") |
| `proxy_address` | none |  | The address from which the proxy connects, such as `"127.0.0.1"` ("On the internet") |
| `repository_address` | https://github.com/ElbergDenStore/Walker-Synthesis-Simulation-Visualisation |  | Where the program can be had, a link in "The same on your own computer". `""` for none: the page then says to ask the owner |
| `paper_address` | none |  | Where the paper can be read for which the program was written, a link on its title there, for example `"https://doi.org/..."`. Without it, the page gives the title only |
| `max_minutes` | 30.0 | 10 | A job that takes longer is stopped |
| `max_memory_GB` | 4.0 | 2 | A job whose processes together need more is stopped (on Linux; measured every second) |
| `max_file_GB` | 1.0 |  | The largest single file that a job may write (on Linux) |
| `max_stored_GB` | 20.0 |  | With more results than this, the oldest are deleted. The newest always stays |
| `max_stored_jobs` | 1000 |  | Of the finished jobs, the oldest beyond this number are deleted with their results |
| `max_failed_jobs` | 100 |  | The same for jobs that failed or were cancelled while they ran. They never push out a result |
| `min_free_disk_GB` | 2.0 | 5 | With less free space, the oldest results are deleted before a job starts. If that cannot be enough, because something else fills the disk, nothing is deleted and no job is taken |
| `max_waiting_per_visitor` | 20 | 5 | Jobs that one visitor, which is one cookie, may have in the queue |
| `max_waiting_per_address` | 200 | 10 | The same for one network address |
| `max_waiting` | 200 | 60 | Jobs in the queue, of all visitors together |
| `max_requests_per_address_per_hour` | 1000 | 30 | Jobs that can be asked for from one network address within an hour |
| `max_text_bytes` | 20_000 |  | The longest configuration. A request may have four times as much |
| `max_orbit_heights` | 100 |  | Orbit heights in one search |
| `max_designs_per_height` | 5_000_000 |  | Of a grid search: combinations of planes, satellites per plane, phasing and inclination. All are in memory at once: 0.9 GB for 4.5 million |
| `max_expected_minutes` | 120.0 |  | A search that will probably take longer than this on one processor is refused (below). A shorter one that does not finish in its share of `max_minutes` shows what it has proven |
| `max_satellites` | 5_000 |  | In the largest constellation that is searched or simulated |
| `max_users_times_steps` | 5_000_000 |  | Users times time steps of a simulation, or of one stage of a sampled search |
| `max_simulation_work` | 2_000_000_000 |  | Time steps times satellites times what each is compared with: users, ground stations, satellites it may link to |

**Why these public values.** They were measured on 31 December 2026 on a shared machine of four processors.

- *One processor per job, three jobs at once.* The search itself is a small part of most jobs; the rest is a simulated day and
  the pictures. With more processors, raise `--workers`, one less than there are.
- *10 minutes, 2 GB.* The largest search that is expected to finish needs about five minutes of a processor that it has for itself. The expectation can be too
  low by almost half, and the 8 minutes that a search has leave room for that. A machine that is twice as slow stops more of the
  large ones, which then show what they have proven.
- *Simulations.* The largest that is accepted (`max_simulation_work`) should take about five minutes with a link, by a measured one of half its
  size, and takes seconds without. A day with up to 2300 satellites of a search, for “Look at it”, stays below this limit.
- *The queue.* 60 jobs of at most 10 minutes, three at a time, are at most 200 minutes; ordinary ones are done in five. One address has
  at most 10 of them. 30 requests an hour are many for a person and few for a script, but an office or a mobile network behind one
  address shares them: raise that first if visitors complain.
- The room on the disk is the owner's to decide. A result takes about 2 MB, and the engineers' figures 20 MB where somebody asks for them, so 20 GB
  are enough for the 1000 results that are kept.

**How long a search takes** is estimated before it is queued (`search_cost.py`). It settles sizes from the fewest satellites upwards, so it takes long
when many satellites are needed. A closed formula, from the area of a footprint and of the band and the time that satellites spend over
it, says about how many. Sizes below 60 % of that are ruled out at once. Every size in between has about 1.6 layouts for each of its satellites, or as many as
planes are allowed if that is less; a layout is a number of planes, of satellites in each and a phasing. At 1.8 ms for each, more for a large one, plus the
proofs of those that cover, which grow with the square of the number of satellites, this gives the time. At a lower orbit height, the sizes that failed
at a greater one are not tried again. Searches for both kinds of constellation, processor time of one process on a machine with six to nine programs to run:

| Search (first page) | Satellites of the Delta from the lowest height, expected | found | Seconds, expected | measured | of which larger margins |
|---|---|---|---|---|---|
| Greenland, 10°, eight heights | 66 | 54 | 28 | 12 | 5 |
| Africa, 10°, 550 km | 85 | 78 | 15 | 12 | 4 |
| Europe without Russia, 20°, 800 km | 112 | 114 | 25 | 18 | 3 |
| The Nordic countries to the Pole, 20°, 550 km | 142 | 150 | 41 | 23 | 2 |
| The whole Earth, 10°, 550 km | 130 | 142 | 34 | 27 | 5 |
| The whole Earth, 20°, 1000 km | 118 | 131 | 28 | 32 | 7 |
| The tropics, 10°, eight heights | 67 | 60 | 27 | 49 | 31 |
| India, 20°, 550 km | 167 | 171 | 58 | 68 | 10 |
| Africa, 20°, 550 km | 182 | 191 | 70 | 88 | 14 |
| The whole Earth, 10°, eight heights | 147 | 160 | 85 | 110 | 41 |
| The whole Earth, 30°, 550 km, up to 25 planes | 569 | 646 | 188 | 148 | 26 |
| United States of America, 20°, 550 km | 238 | 270 | 127 | 148 | 5 |
| The whole Earth, 20°, 550 km | 284 | 314 | 191 | 162 | 14 |
| Europe without Russia, 20°, eight heights | 223 | 243 | 187 | 230 | 35 |
| The whole Earth, 30°, eight heights, up to 25 planes | 669 | 760 | 554 | 504 | 134 |

Of 75 searches that were measured, the estimate of small ones is up to five times too high, which does not matter; of those above 15 seconds it was between 0.55 and 1.8
times the measured time. The worst are at the equator, where dozens of designs have the smallest size and looking for a larger margin takes
most of the time. That is the last thing a search does, so one that is stopped there has all its numbers. `tests/web/test_search_cost.py` holds the
table. More planes than 25 rarely save much: the whole Earth from 1000 km takes 112 satellites either way, and the smallest Delta 131 in 131 planes in place of
135 in 5.

For more than one satellite in view, each further one adds 80 % of the number for the first: 1.8, 2.6 and 3.4 times as many.

**How long the second question takes** depends on the number of satellites, which is given, and not on the orbit height. The layouts of the Deltas grow with satellites times
planes; the proofs of the better designs, and the Stars, with the square and more. Both kinds of constellation, processor time on the same busy machine
(`tests/web/test_search_cost.py` has all 21):

| Search | Seconds, expected | measured |
|---|---|---|
| Greenland, 60 satellites | 15 | 10 |
| Greenland, 100 | 34 | 21 |
| Greenland, 200, up to 25 planes | 79 | 52 |
| Greenland, 200 | 133 | 107 |
| Greenland, 300 | 325 | 324 |
| Africa, 100 | 54 | 35 |
| The tropics, 100 | 113 | 108 |
| Kenya, 200, up to 25 planes | 184 | 308 |
| The whole Earth, 60 | 29 | 46 |
| The whole Earth, 150 | 151 | 135 |
| The whole Earth, 250, 550 km, up to 25 planes | 330 | 249 |

A grid search, which only
the text under "Advanced" can ask for, has an estimate of its own in the same file, and is refused if it is not expected to finish, because it says
nothing when it is stopped. A sampled one takes far longer than its estimate; the time limit stops it.

## What strangers can and cannot do

The website is made for the open internet, without accounts. Everything a visitor sends is treated as hostile.

| What somebody could try | What stops it |
|---|---|
| Name a file on the server, in a configuration or an address | Settings that name a file are refused. A download is looked up in the list of files of that one result; links are not in the list |
| Run a command through a field | A command is started from a list of arguments, never through a shell. Numbers are numbers before they get there, and a configuration is only ever a file with a fixed name |
| Put HTML or a script into a field that is shown again | Every value is escaped, and the browser is told to run and load nothing that does not come from the server's own files |
| Give enormous numbers (a count of a million million, 5000 brackets) or none (`inf`) | Every number has a range, in the form, in a configuration and in a script's request. Reading a configuration makes no list from a count, however large; the count is checked first. What then still overflows is refused with a sentence |
| Ask for a huge search or simulation | It is refused, with its size, the limit, and what to reduce. Links between satellites and ground stations count too |
| Ask for something that looks small and never ends, or fills memory or disk | Each job has a time limit and a memory limit (all its processes together), a limit on the size of a file, a low priority and a share of the processors. If the machine still runs out of memory, Linux ends a job and not the website |
| Fill the disk | The oldest results are deleted by number, by their size together, and when the disk is nearly full. The download of everything is made while it is sent and never stored |
| Push out the results of others | Jobs that never ran are forgotten at once, and failed ones have a limit of their own. Only real results replace older ones, and an address can ask for a limited number an hour |
| Queue very many jobs, also with a new cookie each | A limit for each visitor, for each network address and for the whole queue. Visitors and addresses take turns |
| Claim another network address | The address is that of the connection. A header that says otherwise is believed from the one proxy that the settings name, and from nobody else |
| Look at the queue very often | It is worked out once a second at most, however many look and however long it is (3 ms for 200 jobs). An open page looks every 2 to 30 seconds, less often the longer it waits, and not while it is hidden |
| Let another website send requests with a visitor's browser | Requests that come from a page of another website are refused, and the cookie is not sent along |
| Send an endless request | Its length must be stated and has a limit, and what comes is counted whatever was stated. At most 200 connections are open at once |
| Send a request very slowly, or only half | Nothing here, except that it cannot keep the server from stopping: 200 of these close the website for everybody. **The proxy stops it** |
| Read somebody's page from a cache on the way | The pages of jobs, the queue and the JSON are marked `private, no-store` |
| See what others do | The queue shows that others wait, not what they asked or where the result is. A person who was given an address can look, but not cancel |
| Learn about the server from an error | A visitor sees the sentence of the command, without folders, or that something went wrong. The rest is in `jobs/<id>/errors.txt` |

**What it cannot stop without accounts.** Somebody with many network addresses has many turns, and six of them can fill the public
queue; then others are told to come back later. In a day or two of asking, one address can also replace all stored results by
its own. Both take real computing time, and neither harms what is running.

The website sets one cookie, when a job has been queued, and none before. It keeps no log of who visits. A network address is
stored only as a name made with a secret that is forgotten when the server stops; for IPv6 it is the network of a household (the
first 56 bits), because one visitor has all addresses in it. After a restart the hourly count begins again.

## On the internet

The website speaks HTTP only and must not face the internet by itself. In front of it goes a proxy that speaks HTTPS, takes slow and
half-sent requests on itself, and limits how often one network asks, including requests that queue nothing, such as
`/two-views`, which the first page sends with every change.

`src/walkersim/web/data/nginx.conf` is a complete configuration for nginx. Caddy would do as well for HTTPS, but limits requests only
with a plugin.

```bash
echo 'proxy_address = "127.0.0.1"' > settings.toml
uv run walkersim serve --public --settings settings.toml        # listens on 127.0.0.1:8000, for the proxy only

sudo cp src/walkersim/web/data/nginx.conf /etc/nginx/conf.d/walkersim.conf     # and write your own server_name into it
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx                                            # HTTPS and the certificate
```

| What the proxy must do | In the file |
|---|---|
| Limit requests per network | 10 a second, a burst of 60; those that ask for something 1 a second, a burst of 15; 30 connections |
| Limit the size of a request | 80 000 bytes, as the website does |
| Cut off slow visitors | 10 s without a sign, 30 s for a visitor who does not read |
| Say where the visitor is, and forget what they claim | `X-Forwarded-For $remote_addr`, `X-Forwarded-Proto $scheme` |
| Pass on the name in the address bar | `Host $http_host`. Otherwise every form is refused as coming from another website |

`proxy_address` and `X-Forwarded-For` belong together. With the first and without the second, a visitor's own header would be
believed. With the second and without the first, all visitors share the limits of one address; `--public` says so when it starts.
If the proxy runs on another machine, `proxy_address` is that machine, `--host` is an address that only it can reach, and a firewall
makes sure of that.

**What was run, and what was not.** nginx 1.24 with this file in front of `walkersim serve --public`, on 31 December 2026 on one
machine. `tests/web/test_proxy.py` does it again wherever nginx is installed, with other ports and a limit of 1 s for slow visitors:

- a search is queued through the proxy, and a form from another website is refused;
- of 30 quick questions the first 16 are answered and later ones get 429, while pages can still be read;
- 80 001 bytes get 413, and so does an endless chunked request;
- with 230 half-sent requests open the website answers, and they are cut off;
- an invented `X-Forwarded-For` does not get past the limit per address.

Run once by hand, with a certificate of our own: HTTPS ("What was run of this page"). Not run: IPv6 visitors, a proxy on another machine, a flood from many addresses, and `limit_conn`. The number of
half-open connections that nginx itself can hold is `worker_connections` in `/etc/nginx/nginx.conf`; Ubuntu's 768 is little for the
internet.

The server should run as a user of its own that can write to the data folder only. Then a fault in one of the libraries reaches no
more than that. As a service of systemd it should also have a `MemoryMax`: a job is measured once a second and can grow in
between, and `max_memory_GB` times `num_workers`, plus about 0.5 GB for the website, must fit into the machine.
`deploy/walkersim-web.service` does all this; the next section uses it.

## On your own machine under your own domain

From a fresh Ubuntu 24.04 to a public website with HTTPS. It takes about an hour, most of it for the domain and the router. Type the
commands in this order, and go on only when a step did what is said below it. `satellites.example.org` stands for your domain.
Commands marked *not run* could not be tried before the machine and the domain were there.

**What you need:** the machine with at least 8 GB of memory and 40 GB of free disk, an account on it that may use `sudo`, and a
domain. If it is a desktop, turn off automatic suspend in its power settings.

**1. Programs.**

```bash
sudo apt update
sudo apt install -y git make g++ curl pipx nginx certbot python3-certbot-nginx ufw libosmesa6 libegl1 libgl1
```

**2. A user for the website.** Nobody can log in as this user from outside. Everything of the website belongs to them and is in
`/srv/walkersim`.

```bash
sudo adduser --system --group --home /srv/walkersim --shell /bin/bash walkersim
```

**3. The program.** This makes you the user `walkersim`. Enter it alone, because it may ask for your password:

```bash
sudo -iu walkersim
```

Then, as that user (`exit` at the end makes you yourself again):

```bash
pipx install uv
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.profile
. ~/.profile
git clone https://github.com/ElbergDenStore/Walker-Synthesis-Simulation-Visualisation.git app
cd app
make
uv run --no-sync python -m compileall -q src .venv
uv run --no-sync walkersim simulate default_walker_delta
uv run --no-sync walkersim figure run runs/default_walker_delta
uv run --no-sync walkersim view default_walker_delta --output runs/view.png
mkdir ~/data
exit
```

`make` takes about two minutes. The line with `compileall` prepares the Python files, which the service itself is not allowed to
do (without it, every job loses some seconds). The next two download the outline of the continents, which the service cannot do
either. All three commands after it must end with `Wrote ...`; messages about `Xcursor` and `DISPLAY` do not matter.

**4. The settings.** How many jobs run at once: one less than the machine has processors (`nproc` says how many), but at most one
for every 2 GB of memory after the first 4.

```bash
sudo -u walkersim tee /srv/walkersim/settings.toml <<'END'
proxy_address = "127.0.0.1"
num_workers = 3
END
```

**5. The service.** From now on the website starts with the machine, and again if it ends.

```bash
sudo cp /srv/walkersim/app/deploy/walkersim-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now walkersim-web
sleep 5
curl http://127.0.0.1:8000/health
```

The last line must answer `{"is_well":true, ...}`. The service and its jobs may use 8 GB of memory, which is right for 3 jobs at
once. For another number: 2 GB for each and 2 more, for example 32 GB for 15:

```bash
sudo systemctl set-property walkersim-web MemoryMax=32G
```

**6. The proxy.** Put your own domain into the first line.

```bash
DOMAIN=satellites.example.org
sudo cp /srv/walkersim/app/src/walkersim/web/data/nginx.conf /etc/nginx/conf.d/walkersim.conf
sudo sed -i "s/satellites.example.org/$DOMAIN/" /etc/nginx/conf.d/walkersim.conf
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
curl -H "Host: $DOMAIN" http://127.0.0.1/health
```

The answer must be the same as before.

**7. The firewall.** `ssh` comes first, or you lock yourself out if you are connected with ssh.

```bash
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

**8. The way in from the internet.** Compare what `curl -4 https://ifconfig.me` prints (*not run*) with the internet address (WAN) that
the page of your router shows.

- *They are equal:* in the router, forward the ports 80 and 443 (TCP) to the machine, and give the machine a fixed address there. Where
  you bought the domain, add a record of type A with your internet address. Add none of type AAAA: the proxy answers
  IPv4 only. If the address changes now and then, the record must follow; many routers and sellers of domains offer this as
  "dynamic DNS".
- *They differ, or the router is not yours:* nothing from outside gets in. Read "If nothing from outside gets in" below, and leave
  out step 9.

Then open `http://` and your domain on a phone that is not in your WLAN. Go on when you see the website.

**9. HTTPS.** *Not run with a real domain.* It asks for a mail address, and renews the certificate by itself from then on.

```bash
sudo certbot --nginx -d satellites.example.org --redirect
sudo certbot renew --dry-run
```

**10. Look at it as a visitor.** Open `https://` and your domain on the phone, and run one search to its last picture. Restart the machine
(`sudo reboot`) and see that the website comes back without you.

### If nothing from outside gets in

Then the machine has to open a connection to a computer that is on the internet, and visitors come through that. Prices are from
memory and from guides, not from an offer: check them.

| Way | Your own domain | Cost | What to know |
|---|---|---|---|
| Cloudflare Tunnel | yes; the domain must use Cloudflare's name servers | free | Cloudflare makes the HTTPS, and can read all that goes through it |
| Tailscale Funnel | **no**, only `https://<machine>.<your tailnet>.ts.net` | free | One command, since you have Tailscale. The speed is limited, and by how much is not published. Good for showing it to friends |
| A small rented server that passes everything on, connected with WireGuard or Tailscale | yes | about 5 euros a month | Nobody else reads along, but a second machine to look after |

For your own domain the first is the least work. All three connect to nginx on this machine, so steps 1 to 7 stay as they are.
`ufw` then needs no opening for nginx: leave `'Nginx Full'` out.

Through a tunnel every visitor seems to come from this machine, and all would share the limits of one. So nginx must
take the address from the tunnel. Only for a tunnel on this machine, and only if the router forwards no port:

```bash
sudo tee /etc/nginx/conf.d/tunnel.conf <<'END'
set_real_ip_from 127.0.0.1;
real_ip_header CF-Connecting-IP;
END
sudo nginx -t && sudo systemctl reload nginx
```

That is Cloudflare's header; for Tailscale Funnel write `X-Forwarded-For`. What nginx does with both was run, with headers written by
hand. The tunnels themselves were *not run*:

- **Cloudflare:** move the domain to Cloudflare, install `cloudflared`, create a tunnel on their website under Networking, Tunnels, run the
  one command that it shows, and add a "published application" with your domain and the service `http://localhost:80`.
- **Tailscale:** write the name `<machine>.<your tailnet>.ts.net` as `DOMAIN` in step 6, then `sudo tailscale funnel --bg 80`. It ends with
  `sudo tailscale funnel --https=443 off`.

**Only for yourself, before anybody else:** none of this is needed to try the website from your phone over Tailscale. Run
`uv run walkersim serve --host "$(tailscale ip -4)"` in any clone, and open the address that it prints. Only devices in your tailnet
reach it.

### Look after it

| | |
|---|---|
| Is it well? | `curl http://127.0.0.1:8000/health`, or `/health` under your domain. It answers with status 200 if it is, and 503 with a sentence if a worker has stopped, a job does not end, or the disk is full. A service that watches websites can ask it every few minutes and send you a message |
| How busy is it? | `/health` says how many jobs run and wait, and how long the oldest has waited. `systemctl status walkersim-web` shows memory and processes |
| What happened? | `journalctl -u walkersim-web -e`. One line for each job: how it ended, when it was asked for, how long it waited and ran. `-f` in place of `-e` follows it |
| Why did a job fail? | `sudo less /srv/walkersim/data/jobs/<job>/errors.txt`, with the name of the job from that line |
| Who was refused by the proxy? | `/var/log/nginx/error.log`. This is the one place with network addresses. Ubuntu deletes it after two weeks |
| Change a setting | Edit `/srv/walkersim/settings.toml`, then `sudo systemctl restart walkersim-web` |
| Stop it, start it | `sudo systemctl stop walkersim-web`, and `start`. Visitors see "502 Bad Gateway" in between |

**Update it.** The website must be stopped while its files change. That took a few seconds here, and two minutes if the C++ code is
new. Jobs in the queue and those that were running are done afterwards; results stay. The same question is worked out again, because the new version could answer
differently.

```bash
sudo systemctl stop walkersim-web
sudo -iu walkersim bash -c '. ~/.profile && cd app && git pull --ff-only && make && uv run --no-sync python -m compileall -q src .venv'
sudo cp /srv/walkersim/app/deploy/walkersim-web.service /etc/systemd/system/ && sudo systemctl daemon-reload
sudo systemctl start walkersim-web
```

If the new version is bad: the same with `git checkout <commit>` in place of `git pull --ff-only`; `git log` lists the commits. Before the
next update, `git checkout dev`. The proxy's file is not updated, because certbot has written into it.

**Take it down.** For a while: `sudo systemctl disable --now walkersim-web`. For ever, with all results:

```bash
sudo systemctl disable --now walkersim-web
sudo rm /etc/systemd/system/walkersim-web.service /etc/nginx/conf.d/walkersim.conf
sudo systemctl daemon-reload && sudo systemctl reload nginx
sudo deluser --remove-home walkersim
```

Then take the forwarded ports out of the router and the record out of the domain.

### What was run of this page

On 31 December 2026, on a new Ubuntu 24.04 made for this in a container, with the systemd, nginx and ufw of Ubuntu, and no connection to the
internet once the website ran:

| Step | Run? |
|---|---|
| 1 to 3 | yes, in 3 minutes; the version with the website came from a local copy, because it was not on GitHub yet |
| 4 to 6, `deploy/walkersim-web.service`, a start of the system without anybody | yes. `systemd-analyze verify` has nothing to say about the file, and `systemd-analyze security` rates it 1.4 (0 is best, 10 worst) |
| What the service may write, read and connect to | yes: only `data` can be written, homes cannot be read, other addresses cannot be reached |
| The service restarted with 3 jobs running and 2 waiting; the website killed with the same | yes: all 5 were finished afterwards |
| The memory ceiling | yes, set to 500 MB: Linux ended four commands of jobs, the website went on, and pictures were missing |
| 7, the firewall | yes: the rules are accepted. Nothing came from outside to test them |
| 8, the router and the domain | no |
| 9, HTTPS | in part: `certbot` built a certificate of our own into the proxy, and the website was used over HTTPS. Not run: getting a real one, renewing it |
| The proxy behind a tunnel | in part: with headers written by hand. No tunnel was run |
| Update, going back, take it down | yes |

**No container.** The service file is the supported way. The container in which this was written has the program `docker` but no
running Docker, so no image could be built, and an untested recipe would help nobody.

## What it can take

`tools/load_test.py` lets visitors come within a minute. Each opens the first page, chooses for 5 to 20 seconds, asks for a search,
waits as a browser does until the page says the number, and four of five also wait for the last picture. Half of the answers are those
that the first page opens with; since the second question came, one visitor in five asks it (not yet in the run below); one visitor in twenty asks for the whole Earth from 550 km with a blocked view, which takes the
search longest. All go through nginx, each from an address of their own (every address that begins with 127 is this machine), so
all limits are those of the real website.

Run on 31 December 2026 with `walkersim serve --public` behind nginx, 3 jobs at once, on a machine of four processors **that others were using at
the same time**, though less than usual: 1.9 programs wanted a processor before the test, and 4.1 at its end, the test included.

| | 20 visitors |
|---|---|
| Got a result | 20 |
| Refused, errors, requests without an answer | 0 |
| Different questions, each one job | 18 |
| Results a minute | 5.3 |
| From the click to a number that is enough: median, 90 % below, longest | 20 s, 61 s, 70 s |
| From the click to the last picture: median, 90 % below, longest | 20 s, 156 s, 180 s |
| One request: median, longest | 9, 121 ms |
| Memory of the website and its jobs, at most | 1.2 GB |
| Processors in use, the website itself | 1.96, 0.03 |

- **The wait gives way first.** Once a job runs, its number comes within seconds. The median of 20 s is mostly the wait for one of the three workers, behind
  jobs of two to three minutes such as the whole Earth from 550 km.
- (The pictures seem to come as soon as the number. The two rows are not about the same visitors: some leave at the number.)
- **More visitors** were tried with the grid search that the website asked before: 150 in one minute filled the queue of 60 jobs, 18 were
  told to try again later, and nothing broke. The website itself took a tenth of one processor for them. This was not run again with
  the search of today. Its small jobs are as short, its large ones longer.

**Pictures limit small jobs, the search limits large ones.** The pictures of a job take 6 to 9 seconds of a processor, 16 for the largest constellations, and the figures for engineers 5
to 9 more for those who ask. The search for Greenland takes 4, that for the whole Earth from 550 km 160.

**What to expect of a larger machine.** Each job at once needs one processor and adds 3 to 4 searches a minute, if the processors are as
fast as here and nobody else uses them. With 15 jobs at once that would be about 50 a minute, so 100 visitors in a minute would wait
about a minute. This is an estimate; jobs that share the memory of one machine slow each other down. The queue may then be longer too: `max_waiting = 300`
is still about six minutes.

To measure it there, stop the website for the visitors and give the service an empty folder for the time of the test:

```bash
sudo systemctl stop walkersim-web
sudo -u walkersim mv /srv/walkersim/data /srv/walkersim/data-of-visitors && sudo -u walkersim mkdir /srv/walkersim/data
sudo systemctl start walkersim-web
sleep 5
sudo -iu walkersim bash -c 'cd app && .venv/bin/python -m tools.load_test https://satellites.example.org --visitors 60'
```

The visitors of the test connect to this machine, wherever the domain leads. Behind a tunnel, or before step 9, write `http://`. Every run needs an empty
folder: a question that was answered before is answered at once. Then put the old one back:

```bash
sudo systemctl stop walkersim-web
sudo rm -r /srv/walkersim/data && sudo -u walkersim mv /srv/walkersim/data-of-visitors /srv/walkersim/data
sudo systemctl start walkersim-web
```

## A GPU

**Today the website gains nothing from one, so leave the setting out.** What a visitor waits for is the search and the pictures. A search
cannot use a GPU and would not be faster with one (decision D57), and the pictures are drawn by the processor. What a GPU can do is count the
satellites above each place in a simulation. For the largest simulation that the website accepts (`max_simulation_work`) that is about half
a second of one processor, going by the time in `docs/gpu.md`.

The setting is there for the day when this changes: `device = "gpu"` for the first GPU, or its name. Then

- the simulations without a link are done by it: the day after each search, and those that a visitor asks for;
- the figures for engineers are still made by the processor. Two of them show which satellite serves whom, which a GPU does not say: it
  counts satellites;
- the website does not start if there is no such GPU, and says which there are.

It takes `make gpu` in place of `make` and the driver (`docs/gpu.md`), and the line `PrivateDevices=yes` must go from the service file, because it hides
the GPU. The user `walkersim` must be in the group `render`: `sudo usermod -aG render walkersim`. This was run with OpenCL on the processor,
in a job of the website with its public limit of memory. It was not run on a GPU, nor in the service.

## How it is built

`src/walkersim/web/__init__.py` lists the files in the order in which a request passes through them. The queue (`jobs.py`,
`queue_order.py`, `queue_state.py`), the limits (`limits.py`, `search_cost.py`), the worker (`worker.py`) and the folders
(`storage.py`) are plain Python and know no web framework. The pages are
templates in `templates/`, with one stylesheet and four short scripts in `static/`. The pages work without the scripts, except
that a waiting page reloads as a whole, places are chosen from a plain list, the band on the map does not move, a link to "Orbital mechanics 101" leads to the closed section where the browser does not open it by
itself, and the questions and the text under "Advanced" do not
follow each other: each of the two buttons sends what belongs to it.

`docs/conventions.md` says how to add a question to the first page, and a kind of job.

The list of places and the latitudes between which they lie is `data/places.csv`, made from the borders, seas and capitals of Natural Earth;
`make_places.py` says how, and makes it again. What else people may type for a place is in `places.py`.

The tests are in `tests/web/`. `test_attacks.py` and `test_server.py` hold what a security review did to the
website. `test_in_browser.py` lets two people use the website in a real browser and is skipped where there is none. It also makes pictures like those of this page. `website_start_phone.png` is the first page on a phone, with three places, and `website_best_elevation_phone.png` the second question's result:

```bash
WALKERSIM_PICTURES=/tmp uv run pytest tests/web/test_in_browser.py
```

## Not built yet

- Accounts, an interactive 3D view, a message when a job has finished.

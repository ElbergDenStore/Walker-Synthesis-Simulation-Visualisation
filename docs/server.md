# The website

`walkersim serve` runs a website on which anybody can ask how many satellites it takes to cover a part of the Earth, and
gets the smallest constellation with its pictures. When several people ask at once, they wait in a queue.

The website is the command line with a queue in front (decision D56). A job is one `walkersim` command in a process of its
own, followed by the commands that draw its result. The page of a result shows an ordinary result folder, which can be
downloaded and opened with the command line. The website itself computes, searches and plots nothing.

![The first page: a list of places, a map with the band that is covered, and pictures of 10, 20 and 30 degrees](images/website_start.png)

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
| `--settings FILE` | The limits below, as TOML |

Stop it with Ctrl+C. Nothing is lost: what was running waits in its old place, and a search goes on from the orbit heights it
had finished. This also holds if the server is killed.

## Use it

1. Choose a place, how much of the sky can be seen there, and how high the satellites fly. Every question has an answer
   already, so one click on "Find the smallest constellation" works.
2. Wait. The page says how many jobs are ahead and, once similar jobs have finished on this server, about how long that
   takes. A search over several heights shows each height as it finishes.
3. Read the result: the number of satellites in words, the pictures, and "Why not fewer?", which shows the place that the
   next smaller constellation leaves without a satellite.
4. "For engineers" opens the Walker notation with phasing and margin, the configuration, the commands that repeat the job, and
   the files. "Advanced" on the first page is the search as text. The questions and the text follow each other; the text can
   say more, for example ground stations or the simulation of one constellation.

![The result: the number of satellites, how they fly, and a picture of them around the Earth](images/website_result.png)

"My searches" lists what was asked for from the same browser. Everybody who has the address of a result can open it; the
addresses cannot be guessed. A script uses the same jobs as JSON: the page `/scripts` has an example.

**Who is next:** the oldest job of the visitor who has waited longest. A visitor waits from the moment they asked or, if one of
their jobs has finished since, from then on; while a job of theirs runs, they come after everybody who is not being served. So
visitors take turns, and somebody with twenty jobs delays a newcomer by the running job only. Equal questions are one job, and
the second person gets the first one's result.

## The settings

A TOML file with any of these. The defaults suit a laptop.

| Setting | Default | Meaning |
|---|---|---|
| `num_workers` | 1 | Jobs that run at the same time. `--workers` goes before it |
| `threads_per_job` | 0 | Processors that one job uses. 0 shares all but one of the machine's between the workers |
| `niceness` | 10 | How much a job stands back for other programs: 0 not at all, 19 the most |
| `max_minutes` | 30.0 | A job that takes longer is stopped |
| `max_memory_GB` | 4.0 | A job of which one process needs more fails (on Linux). A search has a process per processor |
| `max_file_GB` | 1.0 | The largest single file that a job may write (on Linux) |
| `min_free_disk_GB` | 2.0 | With less free space, no new job is taken |
| `max_waiting_per_visitor` | 20 | Jobs that one visitor may have in the queue |
| `max_waiting` | 200 | Jobs in the queue, of all visitors together |
| `max_stored_jobs` | 1000 | Of the finished jobs, the oldest beyond this number are deleted with their results |
| `max_text_bytes` | 20_000 | The longest configuration. A request may have four times as much |
| `max_orbit_heights` | 100 | Orbit heights in one search |
| `max_designs_per_height` | 3_000_000 | Combinations of planes, satellites per plane, phasing and inclination |
| `max_designs` | 100_000_000 | The same times the orbit heights |
| `max_satellites` | 5_000 | In the largest constellation that is searched or simulated |
| `max_users_times_steps` | 5_000_000 | Users times time steps of a simulation, or of one stage of a sampled search |
| `max_simulation_work` | 2_000_000_000 | Users times time steps times satellites |

## What strangers can and cannot do

The website is made for the open internet, without accounts. Everything a visitor sends is treated as hostile.

| What somebody could try | What stops it |
|---|---|
| Name a file on the server, in a configuration or an address | Settings that name a file are refused. A download is looked up in the list of files of that one result; links are not in the list |
| Run a command through a field | A command is started from a list of arguments, never through a shell. Numbers are numbers before they get there, and a configuration is only ever a file with a fixed name |
| Put HTML or a script into a field that is shown again | Every value is escaped, and the browser is told to run and load nothing that does not come from the server's own files |
| Give enormous numbers (a count of a million million, 5000 brackets) | Counts are checked before the loader makes lists of that length; what then still overflows is refused with a sentence |
| Ask for a huge search or simulation | It is refused, with its size, the limit, and what to reduce |
| Ask for something that looks small and never ends, or fills memory or disk | Each job has a time limit (all its commands together), a memory limit, a limit on the size of a file, a low priority and a share of the processors. The oldest results are deleted beyond a number, and no job is taken when the disk is nearly full |
| Queue very many jobs | A limit for each visitor and one for the whole queue. Turns make sure that the others are still served |
| Let another website send requests with a visitor's browser | Requests that come from a page of another website are refused, and the cookie is not sent along |
| Send an endless request | Its length must be stated and has a limit; at most 200 connections are open at once |
| See what others do | The queue shows that others wait, not what they asked or where the result is. A person who was given an address can look, but not cancel |
| Learn about the server from an error | A visitor sees the sentence of the command, without folders, or that something went wrong. The rest is in `jobs/<id>/errors.txt` |

**What it cannot stop without accounts.** A visitor is a random cookie, so somebody who deletes the cookie is a new visitor. With
many cookies one person can take many turns and fill the whole queue, and then others are told to come back later. The
protection against that is a limit on requests per address, which belongs in front of this server.

**What it needs in front, before it is on the internet.** A reverse proxy such as Caddy or nginx, which

- speaks HTTPS and renews the certificate. The server itself speaks HTTP only. Behind a proxy that sends
  `X-Forwarded-Proto`, on the same machine, the cookie is marked for HTTPS only;
- limits requests per address, above all `POST`;
- limits how long a slow client may take;
- passes the `Host` header on unchanged. Otherwise every form is refused as coming from another website.

The server should run as a user of its own that can write to the data folder only. Then a fault in one of the libraries reaches
no more than that. It sets one cookie, when somebody asks for a job, and keeps no log of who visits.

## How it is built

`src/walkersim/web/__init__.py` lists the files in the order in which a request passes through them. The queue (`jobs.py`,
`queue_order.py`), the limits (`limits.py`) and the worker (`worker.py`) are plain Python and know no web framework. The pages are
templates in `templates/`, with one stylesheet and two short scripts in `static/`. The pages work without the scripts, except
that a waiting page reloads as a whole and the band on the map does not move.

The list of places and the latitudes between which they lie is `data/places.csv`, made from the borders of Natural Earth;
`places.py` says how, and how to make it again.

The tests are in `tests/web/`. `test_in_browser.py` lets two people use the website in a real browser and is skipped where there
is none. It also makes the pictures of this page, which are then cut and made smaller. `website_start_phone.png` is the first page on a phone:

```bash
WALKERSIM_PICTURES=/tmp uv run pytest tests/web/test_in_browser.py
```

## Not built yet

- The service on the tower: a service file or container, the proxy, a load test.
- Jobs on a GPU. A worker would then offer a device and a job ask for one: a setting of the server and a field of `JobRequest`.
- Accounts, an interactive 3D view, a message when a job has finished.
- A limit on requests per address (see above).

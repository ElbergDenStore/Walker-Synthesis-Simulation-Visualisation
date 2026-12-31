# The website

`walkersim serve` runs a website on which anybody can ask how many satellites it takes to cover a part of the Earth, and
gets the smallest constellation with its pictures. When several people ask at once, they wait in a queue.

The website is the command line with a queue in front (decision D56). A job is one `walkersim` command in a process of its
own, or two searches to compare, followed by the commands that draw the result. The page of a result shows an ordinary result folder, which can be
downloaded and opened with the command line. The website itself computes, searches and plots nothing.

![The first page: a list of places, a map with the strip that is served, and pictures of 10, 20 and 30 degrees](images/website_start.png)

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

1. Choose a place, how much of the sky can be seen there, and how high the satellites fly. Every question has an answer
   already, so one click on "Find the smallest number" works.
2. Wait. The page says how many jobs are ahead and, once similar jobs have finished on this server, about how long that
   takes. A search shows up to how many satellites nothing was enough, and each height as it finishes. One that takes longer than
   usual says so, and when it will be stopped.
3. Read the result: the number of satellites, what the other arrangement of the rings would need, and what was tried. The page
   opens as soon as the number is known; the pictures come one after the other. "Why not fewer?" shows the smaller
   constellation that comes closest, at its worst moment.
4. "For engineers" opens the Walker notation with phasing and margin, the configuration, the commands that repeat the job, and
   the files. "Advanced" on the first page is the search as text. The questions and the text follow each other; the text can
   say more, for example ground stations or the simulation of one constellation. It is one search, for tilted rings; the
   questions search rings over the poles as well.

![The result: the number of satellites, how they fly, and a picture of them around the Earth](images/website_result.png)

"My searches" lists what was asked for from the same browser. Everybody who has the address of a result can open it; the
addresses cannot be guessed. A script uses the same jobs as JSON: the page `/scripts` has an example.

**What a visitor waits for.** From the click, on one processor of a shared machine with four, on 31 December 2026, with nobody
ahead:

| Search (first page, 1000 km and 20° unless said) | The number | The globe | The map | Everything |
|---|---|---|---|---|
| Greenland | 1.7 s | 4.5 s | 7.3 s | 12 s |
| Denmark | 1.6 s | 4.3 s | 7.2 s | 12 s |
| Kenya | 5.6 s | 8.4 s | 12 s | 16 s |
| The whole Earth | 4.7 s | 7.9 s | 12 s | 18 s |
| The whole Earth, 550 km | 14 s | 18 s | 22 s | 28 s |
| Greenland, eight heights | 8.4 s | 11 s | 15 s | 19 s |
| The whole Earth, eight heights, blocked view: the most that the choices ask for | 56 s | 59 s | 64 s | 71 s |

The pictures take the same ten seconds for every search. Every command starts Python and its libraries anew, about 1 s; the globe is
about 0.5 s of drawing and 1.5 s of preparing the scene and writing the file; a map is projected and laid out in 1 to 2 s, and six more
pictures for engineers follow. Only a program that stays in memory, or fewer pictures, would change much.

**The words.** Visitors see pictures drawn with `--plain` (`src/walkersim/plotting/plain_words.py`): the same commands and the same
drawing, with other titles and legends. They are in the folder `pictures/` of a result. The pictures in the words of the trade
are under "For engineers". `tests/web/test_pages.py` looks for such words on the pages that everybody sees.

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
| `max_minutes` | 30.0 | 5 | A job that takes longer is stopped |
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
| `max_designs_per_height` | 3_000_000 | 1_000_000 | Combinations of planes, satellites per plane, phasing and inclination. All are in memory at once |
| `max_search_work` | 3_000_000 | 400_000 | Layouts that a search will probably try, large ones counted several times (below) |
| `max_satellites` | 5_000 | 2_000 | In the largest constellation that is searched or simulated |
| `max_users_times_steps` | 5_000_000 |  | Users times time steps of a simulation, or of one stage of a sampled search |
| `max_simulation_work` | 2_000_000_000 | 1_000_000_000 | Time steps times satellites times what each is compared with: users, ground stations, satellites it may link to |

**Why these public values.** They were measured on 31 December 2026 on a shared machine of four processors, with the search of
decision D57.

- *One processor per job, three jobs at once.* The search itself is now the smaller part of most jobs; the rest is a simulated day and
  the pictures ("What a visitor waits for"). A job for Greenland took 12.6 s with one processor and 11.9 s with three, when it
  searched tilted rings only. With more
  processors, raise `--workers`, one less than there are.
- *5 minutes, 2 GB.* These jobs needed at most 0.85 GB. 400 000 layouts are about three minutes, and nearly three times what the first
  page's choices need. The largest simulation with a link takes about two and a half minutes.
- *The queue.* 60 jobs of at most 5 minutes, three at a time, are at most 100 minutes; ordinary ones are done in five. One address has
  at most 10 of them. 30 requests an hour are many for a person and few for a script, but an office or a mobile network behind one
  address shares them: raise that first if visitors complain.
- The room on the disk is the owner's to decide. A result takes about 20 MB, so 20 GB are the 1000 results that are kept.

**How much work a search is** (`search_cost.py`). It tries designs from the fewest satellites upwards, so it takes long when many
satellites are needed. A closed formula, from the area of a footprint and of the band and the time that satellites spend over it,
estimates how many. The layouts up to that number are counted: a number of planes, of satellites per plane and a phasing, for which all
inclinations are decided together. Large ones count several times. A job for both arrangements counts both. At 0.4 ms for each, against searches of one arrangement with one process:

| Search (first page, 1000 km and 20° unless said) | Satellites, expected | found | Processor time, expected | measured |
|---|---|---|---|---|
| Greenland | 54 | 48 | 0.4 s | 0.6 s |
| Denmark | 40 | 39 | 0.3 s | 0.5 s |
| The tropics | 54 | 48 | 0.5 s | 0.6 s |
| Netherlands, 30° | 67 | 63 | 0.6 s | 0.8 s |
| The whole Earth, 1200 km, 10° | 51 | 55 | 0.4 s | 0.8 s |
| The whole Earth | 118 | 135 | 1.5 s | 2.7 s |
| Greenland, 550 km | 123 | 132 | 1.6 s | 2.1 s |
| Norway, 400 km | 181 | 165 | 2.9 s | 2.9 s |
| Europe without Russia, 550 km | 193 | 240 | 3.2 s | 6.3 s |
| Norway, 200 km (none found) | 558 | | 14 s | 20 s |
| The whole Earth, 550 km, 30° (none found) | 569 | | 14 s | 12 s |
| The whole Earth, 300 km, up to 30 rings of 66 | 759 | 861 | 88 s | 103 s |
| Kenya, 10° | 12 | 9 | 0.05 s | 14 s |
| The whole Earth, rings over the poles, 550 km | 284 | 252 | 0.2 s | 1.7 s |

It is right to a factor of two for tilted rings, over a range of 200. Two kinds do not fit. At the equator some designs take far
longer to decide; rings over the poles are few, and proving the last one is most of their time. Both are quick enough not to
matter for the limit, and waiting times are taken from finished jobs. A sampled search takes far longer than its estimate, which is good
only for comparing it with others; the time limit stops it.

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

Not run: HTTPS and certbot, IPv6 visitors, a proxy on another machine, a flood from many addresses, and `limit_conn`. The number of
half-open connections that nginx itself can hold is `worker_connections` in `/etc/nginx/nginx.conf`; Ubuntu's 768 is little for the
internet.

The server should run as a user of its own that can write to the data folder only. Then a fault in one of the libraries reaches no
more than that. As a service of systemd it should also have a `MemoryMax`: a job is measured once a second and can grow in
between, and `max_memory_GB` times `num_workers`, plus about 0.5 GB for the website, must fit into the machine. No service file
has been written or tried yet.

## How it is built

`src/walkersim/web/__init__.py` lists the files in the order in which a request passes through them. The queue (`jobs.py`,
`queue_order.py`, `queue_state.py`), the limits (`limits.py`, `search_cost.py`), the worker (`worker.py`) and the folders
(`storage.py`) are plain Python and know no web framework. The pages are
templates in `templates/`, with one stylesheet and two short scripts in `static/`. The pages work without the scripts, except
that a waiting page reloads as a whole, the strip on the map does not move, and the questions and the text under "Advanced" do not
follow each other: each of the two buttons sends what belongs to it.

`docs/conventions.md` says how to add a question to the first page, and a kind of job.

The list of places and the latitudes between which they lie is `data/places.csv`, made from the borders and seas of Natural Earth;
`places.py` says how, and how to make it again.

The tests are in `tests/web/`. `test_attacks.py` and `test_server.py` hold what a security review did to the
website. `test_in_browser.py` lets two people use the website in a real browser and is skipped where there is none. It also makes pictures like those of this page. `website_start_phone.png` is the first page on a phone:

```bash
WALKERSIM_PICTURES=/tmp uv run pytest tests/web/test_in_browser.py
```

## Not built yet

- The service on the tower: a service file or container, the proxy with HTTPS, a load test.
- Jobs on a GPU. A worker would then offer a device and a job ask for one: a setting of the server and a field of `JobRequest`.
- Accounts, an interactive 3D view, a message when a job has finished.

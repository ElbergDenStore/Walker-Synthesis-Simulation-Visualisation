"""The website: `walkersim serve` puts the command line behind a page and a queue (D56).

A job is one of the package's own commands, or two to compare, each run in a process of its own, followed by
the commands that draw the result. Nothing here computes, searches or plots.

What a visitor asks for passes through these files, in this order:

    choices.py        what the first page offers to choose from
    latitude_bands.py the one band that several places need, on either side of the equator
    form.py           the answers to its questions, and the configurations that they make
    limits.py         what a stranger may ask, and the sentence that says why not
    search_cost.py    how much work a search is, before it is run
    job_types.py      what a job is
    plane_limit.py     the largest number of orbital planes of a search, and one click that raises it
    about_limit.py    what the first page says about both
    real_orbits.py    for which orbits an answer is proven, and what real ones cost
    other_question.py from the result of one of the two questions to the other one
    addresses.py      from where a visitor comes, without keeping the address
    jobs.py           the jobs and who asked for them, kept in a database file (job_tables.py)
    queue_order.py    whose job is next, and about how long the others wait
    queue_state.py    the same for the whole queue at once, as the pages show it
    job_commands.py   the commands of a job
    worker.py         runs them, one job after the other
    job_log.py        a line in the server's log for each of them
    processes.py      one command as a process: its limits, and how it is stopped
    storage.py        the folders of the jobs, and which are deleted to make room
    job_folder.py     what is in the folder of a job: designs, pictures, files to download
    wording.py        numbers and results in words
    titles.py         what a job is called, so that two that differ have two names

    service.py        puts these together: ask, look, cancel

Only these files know the web framework:

    app.py            the application, and the pages about the website itself
    start_page.py     the first page
    job_pages.py      the pages of a job and of the queue
    results.py        what the page of a result needs from the folder of its job; search_words.py and
                      elevation_words.py say what a search has found, how_far.py how far it is
    api.py            the same as JSON, for scripts
    health.py         whether the website works, for a program that watches it
    page_setup.py     what all pages share: templates, the cookie, the size of a request, security headers
    command.py        `walkersim serve`

Beside them: settings.py (what the owner of the server can change), places.py (the latitudes of countries;
make_places.py makes the list), about_band.py (what is said below the map), world_map.py, orbital_mechanics.py
("Orbital mechanics 101"), drawings.py (its little drawings), term_links.py (the links that lead there),
configuration_text.py and field_notes.py (what every setting means, taken from the classes).
docs/server.md says how to run it and what strangers can and cannot do; docs/conventions.md, how to add a
question or a kind of job.
"""

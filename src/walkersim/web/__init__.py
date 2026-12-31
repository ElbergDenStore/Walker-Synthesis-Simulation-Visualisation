"""The website: `walkersim serve` puts the command line behind a page and a queue (D56).

A job is one of the package's own commands, run in a process of its own, followed by the commands that draw
its result. Nothing here computes, searches or plots.

What a visitor asks for passes through these files, in this order:

    form.py           the questions of the first page, and the configuration that the answers make
    limits.py         what a stranger may ask, and the sentence that says why not
    job_types.py      what a job is
    jobs.py           the jobs and who asked for them, kept in a database file
    queue_order.py    whose job is next, and about how long the others wait
    job_commands.py   the commands of a job
    worker.py         runs them, one job after the other
    job_folder.py     what is in the folder of a job: designs, pictures, files to download

    service.py        puts these together: ask, look, cancel

Only these files know the web framework:

    app.py            the application, and the pages about the website itself
    start_page.py     the first page
    job_pages.py      the pages of a job and of the queue
    api.py            the same as JSON, for scripts
    page_setup.py     what all pages share: templates, the cookie, security headers
    command.py        `walkersim serve`

Beside them: settings.py (what the owner of the server can change), places.py (the latitudes of countries),
world_map.py, configuration_text.py and field_notes.py (what every setting means, taken from the classes).
docs/server.md says how to run it and what strangers can and cannot do.
"""

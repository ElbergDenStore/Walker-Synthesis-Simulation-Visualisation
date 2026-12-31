"""The website: `walkersim serve` puts the command line behind a page and a queue (D56).

A job is one of the package's own commands, run in a process of its own, followed by the commands that draw its
result. Nothing here computes, searches or plots.

What a visitor asks for passes through these files, in this order:

    form.py           the questions of the first page, and the configuration that the answers make
    limits.py         what a stranger may ask, and the sentence that says why not
    jobs.py           the jobs and who asked for them, kept in a database file
    queue_order.py    whose job is next, and about how long the others wait
    job_commands.py   the commands of a job
    worker.py         runs them, one job after the other
    job_folder.py     what is in the folder of a job: designs, pictures, files to download

    service.py        puts these together: ask, look, cancel
    app.py, api.py    the pages and the JSON interface. Only these two, and page_setup.py, know the web framework.
    command.py        `walkersim serve`

Beside them: settings.py (what the owner of the server can change), places.py (the latitudes of countries),
world_map.py, configuration_text.py and field_notes.py (what every setting means, taken from the classes).
docs/server.md says how to run it and what strangers can and cannot do.
"""

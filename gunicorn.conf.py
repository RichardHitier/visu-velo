# Read by gunicorn from its working directory (the repo, locally and on
# the VPS): the « Update from intervals.icu » button runs deploy/update.sh
# during the request, which can take longer than the default 30 s.
timeout = 120

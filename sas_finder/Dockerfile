# Wrapper ONLY: upstream application's own pre-built public image is
# pulled by the user's Home Assistant OS installation. No upstream source
# code is copied into this repository.
# Upstream has not published a LICENSE; consult the author before
# redistributing binaries or source. This local image is for evaluation.
FROM ghcr.io/kcb064/sas-award-finder:latest

COPY bootstrap.py /usr/local/bin/eurobonus-ha-bootstrap.py
# Imports the original app and registers a read-only points-filter page.
# Upstream source stays unchanged; original pages remain at /search, /watches.
COPY ha_site.py /app/ha_site.py
COPY watch_center.py /app/watch_center.py
COPY watch_logic.py /app/watch_logic.py
COPY fare_catalog.py /app/fare_catalog.py
COPY skyteam_export.py /app/skyteam_export.py
COPY observed_points.py /app/observed_points.py
COPY observed_points_ui.py /app/observed_points_ui.py
ENTRYPOINT ["python", "/usr/local/bin/eurobonus-ha-bootstrap.py"]

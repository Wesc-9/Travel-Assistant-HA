# Wrapper ONLY: upstream application's own pre-built public image is
# pulled by the user's Home Assistant OS installation. No upstream source
# code is copied into this repository.
# Upstream has not published a LICENSE; consult the author before
# redistributing binaries or source. This local image is for evaluation.
FROM ghcr.io/kcb064/sas-award-finder:latest

COPY bootstrap.py /usr/local/bin/eurobonus-ha-bootstrap.py
ENTRYPOINT ["python", "/usr/local/bin/eurobonus-ha-bootstrap.py"]

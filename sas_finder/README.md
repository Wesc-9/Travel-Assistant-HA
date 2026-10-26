# EuroBonus – SAS Award Finder (experimental)

An optional **Home Assistant OS app** wrapping the independently published
[upstream SAS Award Finder](https://github.com/kcb064/SAS-Award-Finder)
container. It is an **actual local scanner/data source**, not a web-only link.

* Supported architecture: **amd64** only (upstream Chrome image).
* Runs on Home Assistant OS via Supervisor; you do **not** install Docker.
* An initial test requires **manual configuration of a unique password**.
* It intentionally **does not start automatic SAS queries** until you opt in.
* Uses the shared folder `/share/eurobonus/sas_finder/`, which EuroBonus HA
  can read without giving this third-party app access to your secrets.

The external project may require a full Google Chrome browser and substantial
memory. Upstream doesn't publish a source LICENSE. This app repository adds
only a startup/config wrapper; it does **not** copy upstream source or binaries.

Open the **Documentation** tab for installation and security guidance.

To install on Home Assistant OS, use **Innstillinger → Apper → Appbutikk → ⋮ → Repositories**, manually add `https://github.com/Wesc-9/Eurobonus_HA`, and refresh the store. Do not use HACS. The My Home Assistant auto-add redirect may silently fail on current versions.

App 0.1.3 has a **required password field** (12 characters minimum),
with an explicit startup error in the Logg tab if invalid options prevent
the service from starting. It has no preselected password.

- **Version 0.2.0:** points estimate search directly in the app's web UI
  and an [optional HA OS daily start/stop automation blueprint](../blueprints/automation/wesc9/sas_finder_daily_window.yaml)
  to keep the whole container off outside the chosen schedule.
- **Caution:** points are derived from the upstream local fare table, not
  quoted live by SAS. The original app still runs unchanged under `/search`.

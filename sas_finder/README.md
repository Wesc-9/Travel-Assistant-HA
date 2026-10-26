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

To install from Home Assistant OS rather than HACS, [add the app repository](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FWesc-9%2FEurobonus_HA) and install this app from **Innstillinger → Apper**.

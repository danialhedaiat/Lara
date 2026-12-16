# Lara

Lara's Docker Compose project combines the WordPress store and the Python service (`Lara_fastapi`: API, Rahkaran stock/price sync, order worker) as Git submodules. A separate Compose project in [`monitoring/`](monitoring/) runs Prometheus, Grafana and Alertmanager next to it.

## Repositories

- `lara_wordpress/` — WordPress site and image source.
- `Lara_fastapi/` — FastAPI service (health, manual sync trigger, WooCommerce order webhook), the Rahkaran sync worker, the order worker, and the `.env` template.
- `monitoring/` (in this repository) — monitoring stack, dashboards, alert rules and the daily sales report.

Clone with the submodules initialized:

```powershell
git clone --recurse-submodules https://github.com/danialhedaiat/Lara.git
```

Configure `Lara_fastapi/.env` using its `.env.example`, then start the full stack from this directory:

```powershell
docker compose --env-file .\Lara_fastapi\.env up -d --build
```

To start WordPress and its MySQL dependency only:

```powershell
docker compose --env-file .\Lara_fastapi\.env up -d --build wordpress
```

WordPress is published on `127.0.0.1:8080` by default (`http://localhost:8080`). Set `WORDPRESS_PUBLISHED_PORT` in `Lara_fastapi/.env` to change the port, or `WORDPRESS_BIND` to change the interface. On the server the public entry point is Nginx Proxy Manager on ports 80/443.

PHP's memory limit for WordPress defaults to `1024M`; override it with `WORDPRESS_MEMORY_LIMIT`.

## Documentation

Docs are in [`docs/`](docs/) (Persian):

- [VPS setup](docs/vps-setup.md): every service and its current state, domains and proxy hosts (and fixing SSL errors), ports, why ufw doesn't cover Docker ports, setup steps, problems we hit, the final move from the current host, moving to `larastores.ir`, open tasks.
- [Blank WordPress page on the VPS](docs/wordpress-blank-page.md): the causes (missing `font_list.php`, PHP memory, the RTL-CareUnit license) and how to diagnose it.
- [Backdoor report](docs/backdoor-8528-report.md): the webshell found in `wp-admin/network/8528/`, its analysis, exposure and removal.
- [Rahkaran stock/price sync](docs/rahkaran-sync.md): how the `lara_sync` service works (currently switched off), stock from Doman + Sana, prices from Rahkaran, open-order reservation, manual runs through `api.new.larastores.ir`, dry-run results and enabling writes.
- [Rahkaran endpoints in Lara FastAPI](docs/lara-fastapi-rahkaran-endpoints.md): `POST /rahkaran/prices`, `POST /rahkaran/stock` and `GET /rahkaran/products/skus`, which the `lara_rahkaran_sync` worker calls instead of `lara_sync` polling Rahkaran.
- [Rahkaran change-feed request](docs/rahkaran-change-feed-request.md): the fields we read from Rahkaran today and the "changed since" service we asked the Rahkaran team for.
- [Monitoring](docs/monitoring.md): Prometheus + Grafana + Alertmanager in `monitoring/`, what each exporter measures, the Lara overview and sales dashboards, alert rules, sales-only Grafana users, setup, and alerts plus the daily sales report in Bale.
- [Guest page cache](docs/page-cache.md): the Nginx Proxy Manager cache for public pages and APIs, what is never cached, how fast changes show up, purging and turning it off.
- [WordPress speed](docs/wordpress-optimization.md): why the homepage took 25 s, every speed change (cache, image URLs, BBR, lighter images, font gzip, Brotli) with where it lives and how to undo it, results, what was left out, rules to keep the site fast, and the theme license status.

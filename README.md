# Lara

Lara's Docker Compose project combines the WordPress store and webhook service as Git submodules.

## Repositories

- `lara_wordpress/` — WordPress site and image source.
- `Lara_webhook/` — WooCommerce webhook service, worker, and configuration template.

Clone with the submodules initialized:

```powershell
git clone --recurse-submodules https://github.com/danialhedaiat/Lara.git
```

Configure `Lara_webhook/.env` using its `.env.example`, then start the full stack from this directory:

```powershell
docker compose --env-file .\Lara_webhook\.env up -d --build
```

To start WordPress and its MySQL dependency only:

```powershell
docker compose --env-file .\Lara_webhook\.env up -d --build wordpress
```

WordPress is published on `127.0.0.1:8080` by default (`http://localhost:8080`). Set `WORDPRESS_PUBLISHED_PORT` in `Lara_webhook/.env` to change the port, or `WORDPRESS_BIND` to change the interface. On the server the public entry point is Nginx Proxy Manager on ports 80/443.

PHP's memory limit for WordPress defaults to `1024M`; override it with `WORDPRESS_MEMORY_LIMIT`.

## Documentation

Docs are in [`docs/`](docs/) (Persian):

- [VPS setup](docs/vps-setup.md): services and ports, why ufw doesn't cover Docker ports, setup steps, Nginx Proxy Manager and SSL, problems we hit and their fixes, moving to `larastores.ir`, open tasks.
- [Blank WordPress page on the VPS](docs/wordpress-blank-page.md): the causes (missing `font_list.php`, PHP memory, the RTL-CareUnit license) and how to diagnose it.
- [Backdoor report](docs/backdoor-8528-report.md): the webshell found in `wp-admin/network/8528/`, its analysis, exposure and removal.
- [Rahkaran stock/price sync](docs/rahkaran-sync.md): how the `lara_sync` service works, stock from Doman + Sana, prices from Rahkaran, dry-run results on live data and enabling writes.
- [Rahkaran change-feed request](docs/rahkaran-change-feed-request.md): the fields we read from Rahkaran today and the "changed since" service we asked the Rahkaran team for.
- [Monitoring](docs/monitoring.md): Prometheus + Grafana + Alertmanager in `monitoring/`, what each exporter measures, the Lara overview and sales dashboards, alert rules, setup and Telegram alerts.

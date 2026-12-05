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

WordPress is exposed on port `8080` by default. Set `WORDPRESS_PUBLISHED_PORT` in `Lara_webhook/.env` to change it.
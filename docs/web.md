# `web` — Nginx + the Next.js website

## Why we use it

The website is built with **Next.js** (pages router) and exported as plain static files (HTML, JS, CSS). Static files don't need a Node server to run, only a simple web server.

**Nginx** does two jobs:

1. Serves the static website files.
2. Forwards every `/api/...` request to the `api` container.

Because the site and the API share one address (`http://localhost:8080`), the browser has **no CORS problems**.

> بالعربي: الـ proxy معناه إن Nginx بياخد الطلب من المتصفّح ويبعته للـ api ويرجّع الرد. المتصفّح فاكر إن كل حاجة جاية من نفس المكان.

## Configuration in `docker-compose.yml`

```yaml
web:
  build:
    context: .
    dockerfile: nginx/Dockerfile
  ports:
    - "127.0.0.1:8080:80"
  depends_on:
    - api
```

| Setting | Why |
|---|---|
| `context: .` (the project root) | The build needs **both** `frontend/` (the site code) and `nginx/` (the config). The context must contain both folders |
| `dockerfile: nginx/Dockerfile` | The Dockerfile isn't in the root, so we point to it |
| `ports: 8080:80` | Nginx listens on 80 inside the container. We use 8080 on Windows because port 80 is often used already |
| `depends_on: api` | `/api` is forwarded to the api, so it should start first |

## The Dockerfile ([nginx/Dockerfile](../nginx/Dockerfile)): a two-stage build

```dockerfile
FROM node:20-alpine AS build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
RUN npm run build          # writes static files into /app/out

FROM nginx:1.27-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/out /usr/share/nginx/html
```

| Part | Why |
|---|---|
| Stage 1 (`node:20-alpine`) | Node is needed only to **build** the site |
| `package.json` first, then `npm install` | Layer cache: packages are re-installed only when `package.json` changes |
| `npm run build` | With `output: "export"` in `next.config`, Next.js writes the site into `out/` |
| Stage 2 (`nginx:1.27-alpine`) | The final image has only Nginx and the built files, **no Node**, so it's small (about 50 MB) |
| `COPY --from=build` | Takes only the `out/` folder from stage 1 |

> بالعربي: الـ multi-stage build معناه إننا بنستخدم image كبيرة علشان نعمل build، وبعدين ناخد الناتج بس ونحطّه في image صغيرة.

## Nginx config ([nginx/nginx.conf](../nginx/nginx.conf))

```nginx
location /api/ {
    proxy_pass http://api:8000;
    proxy_set_header Host $host;
    proxy_read_timeout 120s;
}

location ~ ^/accounts/[^/]+$ {
    try_files $uri $uri.html /accounts/[id].html;
}

location / {
    try_files $uri $uri.html $uri/ /index.html;
}
```

| Rule | Why |
|---|---|
| `location /api/` → `proxy_pass http://api:8000` | Sends API calls to the api container by its service name |
| `proxy_set_header Host $host` | Keeps the original host name for the api |
| `proxy_read_timeout 120s` | Some calls (like starting research) can take longer than Nginx's default 60 s |
| `/accounts/<id>` → `/accounts/[id].html` | A static export has **one** HTML file for all account pages, named `[id].html`. The page reads the id from the URL in the browser |
| `try_files $uri $uri.html ...` | `/dashboard` is served from `dashboard.html`. Static export makes `.html` files, but we want clean URLs |
| Last fallback `/index.html` | Unknown paths open the home page instead of a raw Nginx error |

## How the website finds the API ([frontend/lib/config.ts](../frontend/lib/config.ts))

| Where you open the site | API address used | Why |
|---|---|---|
| `http://localhost:8080` (Nginx, normal use) | Relative `/api/...` | Nginx forwards it, same origin |
| `http://localhost:3000` (`npm run dev`, while coding) | `http://localhost:8000` | The dev server has no Nginx, so it calls the api directly |

## Other frontend choices

| Choice | Why |
|---|---|
| Tailwind v4 | Fast styling with classes |
| Recharts | The charts (allocation, value history, retirement range) |
| lucide-react icons | Professional icons instead of emojis |
| react-markdown | Shows the reporter's markdown report |
| `lib/i18n.tsx` + `dir="rtl"` | Arabic and English UI. Numbers use `ar-EG-u-nu-latn` so Arabic text keeps Western digits (1, 2, 3) |
| Fonts Inter + IBM Plex Sans Arabic | Clear Latin and Arabic letters |

## After changing frontend code

The site is built inside the image, so rebuild it:

```
docker compose up -d --build web
```

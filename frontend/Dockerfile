# ==============================================================================
# SAI ANALYSIS — Frontend Multi-Stage Docker Image (React/Vite + Nginx)
# ==============================================================================

# Stage 1: Build production static bundle
FROM node:22-alpine AS builder

WORKDIR /app

# Install dependencies strictly from lockfile for reproducible builds
COPY package.json package-lock.json ./
RUN npm ci

# Copy application source (development secrets excluded via .dockerignore)
COPY index.html postcss.config.js tailwind.config.js vite.config.js ./
COPY public ./public
COPY src ./src

# Build static production assets (no dev secrets baked into bundle)
RUN npm run build

# Stage 2: Serve production assets with lightweight Nginx
FROM nginx:1.27-alpine AS runtime

ENV PORT=80 \
    BACKEND_URL=http://backend:8000 \
    NGINX_ENVSUBST_FILTER="^(PORT|BACKEND_URL)$"

# Remove default site config and install envsubst template for dynamic PORT & BACKEND_URL
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

# Copy compiled Vite bundle
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD sh -c "wget -qO- http://127.0.0.1:${PORT:-80}/healthz >/dev/null 2>&1" || exit 1

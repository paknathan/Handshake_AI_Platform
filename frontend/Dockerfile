# p05-frontend: the React app and the API gateway (nginx). Build context: frontend/
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# The app calls /api on its own origin; nginx forwards it to the services (see nginx.conf).
RUN npm run build

FROM nginx:1.27-alpine
# nginx fills in ${NGINX_RESOLVER} from the environment at start (templates/*.template -> conf.d/*.conf)
ENV NGINX_RESOLVER=127.0.0.11 \
    P05_DNS_SUFFIX=""
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
  CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/health"]

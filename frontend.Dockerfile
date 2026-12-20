FROM nginx:1.27.4-alpine

COPY frontend/ /usr/share/nginx/html/
COPY frontend.nginx.conf /etc/nginx/conf.d/default.conf

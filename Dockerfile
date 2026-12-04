FROM php:8.2-apache
RUN a2enmod headers && mkdir -p /var/lib/news && chown www-data:www-data /var/lib/news
COPY app/ /var/www/html/

FROM mysql:8.4

COPY database/01_init.sql /docker-entrypoint-initdb.d/01_init.sql
COPY database/02_seed_test_data.sql /docker-entrypoint-initdb.d/02_seed_test_data.sql

EXPOSE 3306

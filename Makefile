.PHONY: up down migrate import-data test shell

up:
	docker compose up --build

down:
	docker compose down

migrate:
	docker compose exec web python manage.py migrate

import-data:
	docker compose exec web python manage.py import_fuel_prices data/fuel-prices-for-be-assessment.csv

test:
	docker compose exec web pytest

shell:
	docker compose exec web python manage.py shell

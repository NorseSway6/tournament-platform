ENV_FILE := .env
ifneq (,$(wildcard $(ENV_FILE)))
    include $(ENV_FILE)
    export
endif

.PHONY: piplock makemigrations migrate createsuperuser up down \
	lint lint-fix format format-check run test

run:
	@test -f .env || { echo "Создайте .env по примеру .env.example"; exit 1; }
	docker compose up --build -d
	docker compose exec -T backend python manage.py migrate

piplock:
	pipenv install
	sudo chown -R $(USER) Pipfile.lock

lint:
	$(RUN) ruff check ./backend

lint-fix:
	$(RUN) ruff check ./backend --fix

format:
	$(RUN) ruff format ./backend

format-check:
	$(RUN) ruff format --check ./backend

test:
	@set -e; \
	if [ "$$POSTGRES_HOST" = "postgres" ]; then \
		postgres_id=$$(docker compose ps -q postgres); \
		if [ -z "$$postgres_id" ]; then \
			echo "Запустите PostgreSQL: docker compose up -d postgres"; exit 1; \
		fi; \
		POSTGRES_HOST=$$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$$postgres_id"); \
		test -n "$$POSTGRES_HOST" || { echo "Не удалось определить IP PostgreSQL"; exit 1; }; \
		export POSTGRES_HOST; \
	fi; \
	cd backend && pipenv run pytest $(PYTEST_ARGS)

makemigrations:
	docker compose exec --user "$(id -u):$(id -g)" backend python manage.py makemigrations

migrate:
	docker compose exec -T backend python manage.py migrate

createsuperuser:
	docker compose exec backend python manage.py createsuperuser

up:
	docker compose up -d

down:
	docker compose down

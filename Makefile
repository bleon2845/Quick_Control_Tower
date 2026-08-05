restart: # Restart all containers
	docker compose down && docker compose up -d

up: # Start all containers
	docker compose up -d

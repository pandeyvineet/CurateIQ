.PHONY: demo test clean setup setup-couchdb setup-postgresql setup-pgvector setup-chroma

demo: setup
	@echo "Creating sample data..."
	python scripts/generate_sample_data.py
	@echo "Demo setup complete!"
	@echo "Access Streamlit UI at: http://localhost:8501"
	@echo "Access FastAPI docs at: http://localhost:8000/docs"
	@echo "Access CouchDB Fauxton at: http://localhost:5984/_utils (admin/admin)"

setup:
	@echo "Setting up database..."
	python scripts/create_tables.py
	@echo "Creating default admin user..."
	python scripts/create_admin_user.py

setup-couchdb:
	@echo "Starting CouchDB-only deployment with FAISS..."
	docker-compose -f docker-compose.couchdb-only.yml up --build -d
	@echo "Waiting for services to start..."
	sleep 10
	@echo "Setting up database..."
	python scripts/create_tables.py
	@echo "Creating default admin user..."
	python scripts/create_admin_user.py

setup-postgresql:
	@echo "Starting PostgreSQL deployment with FAISS..."
	docker-compose -f docker-compose.yml -f docker-compose.postgresql.yml up --build -d
	@echo "Waiting for services to start..."
	sleep 10
	@echo "Setting up database..."
	python scripts/create_tables.py
	@echo "Creating default admin user..."
	python scripts/create_admin_user.py

setup-pgvector:
	@echo "Starting CouchDB + pgvector deployment..."
	docker-compose -f docker-compose.yml -f docker-compose.pgvector.yml up --build -d
	@echo "Waiting for services to start..."
	sleep 15
	@echo "Setting up database..."
	python scripts/create_tables.py
	@echo "Creating default admin user..."
	python scripts/create_admin_user.py

setup-chroma:
	@echo "Starting CouchDB + Chroma deployment..."
	docker-compose -f docker-compose.yml -f docker-compose.chroma.yml up --build -d
	@echo "Waiting for services to start..."
	sleep 15
	@echo "Setting up database..."
	python scripts/create_tables.py
	@echo "Creating default admin user..."
	python scripts/create_admin_user.py

test:
	pytest tests/ -v

clean:
	docker-compose down -v
	docker-compose -f docker-compose.couchdb-only.yml down -v
	docker-compose -f docker-compose.yml -f docker-compose.postgresql.yml down -v
	docker-compose -f docker-compose.yml -f docker-compose.pgvector.yml down -v
	docker-compose -f docker-compose.yml -f docker-compose.chroma.yml down -v
	docker system prune -f
	rm -rf data/* faiss_indexes/*

dev-setup:
	pip install -r requirements.txt
	python scripts/create_tables.py

dev-run:
	uvicorn app.main:app --reload &
	celery -A app.tasks worker --loglevel=info &
	streamlit run streamlit_app.py
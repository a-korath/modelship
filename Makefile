REGISTRY      := us-central1-docker.pkg.dev
PROJECT       := modelship-ak-prod
REPO          := modelship
IMAGE_TAG     := $(shell git rev-parse --short=7 HEAD)
IMAGE_URI     := $(REGISTRY)/$(PROJECT)/$(REPO)/api

.PHONY: help lint test build run push deploy

help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "  lint    Run ruff linter"
	@echo "  test    Run pytest"
	@echo "  build   Build Docker image (tag: git SHA)"
	@echo "  run     Start full stack via docker-compose"
	@echo "  push    Build and push image to Artifact Registry"
	@echo "  deploy  Rolling update on GKE (requires kubectl context)"

lint:
	ruff check src/ tests/

test:
	pytest tests/ -v -m "not integration"

build:
	docker build -t $(IMAGE_URI):$(IMAGE_TAG) -f docker/Dockerfile .

run:
	docker-compose up

push: build
	gcloud auth configure-docker $(REGISTRY) --quiet
	docker push $(IMAGE_URI):$(IMAGE_TAG)
	@echo "Pushed → $(IMAGE_URI):$(IMAGE_TAG)"

deploy:
	kubectl set image deployment/modelship-api \
		modelship-api=$(IMAGE_URI):$(IMAGE_TAG)
	kubectl rollout status deployment/modelship-api

# RAG and Docker

## The RAG Pipeline

RAG stands for Retrieval-Augmented Generation. Instead of relying only on what a language model learned in training, a RAG system first retrieves the most relevant chunks from a knowledge base and gives them to the model as context. The steps are: embed the question, retrieve the closest chunks from the vector database, build a prompt with a system message plus the retrieved context plus the question, and send it to the model to generate an answer. Because the answer is grounded in real documents, it can cite its sources, and the knowledge can be updated by changing documents instead of retraining the model.

## Guardrails

A confidence threshold drops retrieved chunks whose distance is too high, so loosely related text never reaches the model. If nothing passes the threshold, the system answers that it doesn't have that information instead of guessing. The system prompt should tell the model to answer only from the context, to say "I don't know" when the context is not enough, and to cite sources. Returning a structured response with the answer, the sources, and a confidence level lets the frontend show warnings for weak answers.

## Running Models Locally with Ollama

Ollama runs open-source language models on your own machine and exposes them as a REST API on port 11434. Your code sends a POST request to /api/chat with the model name and a list of messages. Small models with 1 to 8 billion parameters are fast enough for development and work well for RAG, because the retrieved context does most of the work. A low temperature like 0.1 makes answers more consistent.

## Docker Images and Containers

Docker packages an application with all of its dependencies so it runs the same on any machine. A Dockerfile is the recipe: a base image like python:3.11-slim, the packages to install, the files to copy, and the command to start the app. Building a Dockerfile creates an image, and running an image creates a container. Copying requirements.txt and installing packages before copying the code lets Docker cache the slow install step when only the code changes. An app inside a container must listen on 0.0.0.0, and the -p flag maps a port on your machine to a port in the container, like -p 8000:8000.

## Docker Compose

Docker Compose runs several containers together from one docker-compose.yml file. Inside the Compose network, services reach each other by service name, so a frontend calls http://backend:8000 instead of localhost. Named volumes keep data like databases and downloaded models after containers are removed. Environment variables, often loaded with env_file from a .env file, keep configuration out of the code so the same image works in development and production. docker compose up --build rebuilds the images and starts everything with one command.

## Continuous Integration

GitHub Actions runs workflows from .github/workflows when code is pushed. A typical pipeline installs dependencies and runs the tests, builds the Docker images to catch build errors, and runs a linter. If any job fails, the problem is caught before it reaches the main branch.

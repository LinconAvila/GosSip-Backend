# GosSip Backend

GosSip is a real-time web chat application focused on high availability, load balancing, and optimized thread management for WebSocket connections. Developed as an academic project for the Distributed Systems course (FURG).

This repository contains the backend infrastructure, exposing a RESTful API and a dedicated WebSocket server.

## Architecture and Technologies

The system adopts a layered architecture focused on horizontal scalability and fault tolerance.

- **Language and Framework:** Python 3.12, FastAPI, Uvicorn
- **Real-Time Communication:** WebSockets (`websockets.sync.server`)
- **Relational Database:** PostgreSQL 16 with SQLAlchemy (`asyncpg` driver) and Alembic for migrations
- **Cache and Message Broker:** Redis 7 (Pub/Sub for distributed messaging and Key-Value for sessions/presence)
- **Proxy and Load Balancer:** Nginx (`least_conn` routing for HTTP and `ip_hash` for WebSockets)
- **Orchestration:** Docker and Docker Compose

## Key Features

- **Real-Time Messaging:** Message exchange in public rooms, private rooms, and direct messages (DM).
- **Custom Thread Management:** Manual control of the WebSocket connection lifecycle using a proprietary scheduler (`WSScheduler`) based on FIFO queues and `threading.Event`, preventing the *thundering herd* problem.
- **Fault Tolerance and Load Balancing:** Traffic is distributed by Nginx between *Primary* and *Replica* servers. In case of a node failure, traffic is automatically redirected without loss of consistency.
- **Distributed Synchronization:** Redis acts as the central bus (Pub/Sub). A message received on one server is published to Redis and delivered transparently to users connected to any node of the application.
- **Decoupled Asynchronous Persistence:** Message recording in PostgreSQL occurs in isolated *daemon threads*, ensuring that real-time message delivery is not bottlenecked by I/O operations in the relational database.
- **Presence System:** Online/offline status control using TTL in Redis and heartbeat mechanisms (ping/pong).
- **Authentication and Security:** Stateless system based on JWT (JSON Web Tokens), with secure credential storage via `bcrypt`.

## How to Run the Project

The application is containerized, allowing for rapid provisioning of the development environment.

### Prerequisites

- Docker and Docker Compose (v2) installed.

### Execution Steps

1. Clone the repository:
   ```bash
   git clone git@github.com:LinconAvila/GosSip-Backend.git
   cd GosSip-Backend
   ```

2. Environment Configuration:
   Create a `.env` file in the `backend/` folder with the necessary variables (refer to the project files for all supported configurations):
   ```env
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/chatdb
   REDIS_HOST=redis
   SECRET_KEY=your_secure_secret_key
   ALGORITHM=HS256
   WS_MAX_WORKERS=100
   ```

3. Start the infrastructure using the Makefile:
   ```bash
   cd backend
   make build-detach
   ```

4. Verify service status:
   ```bash
   make ps
   make logs-all
   ```

The REST API will be available through Nginx at `http://localhost`, and WebSockets at `ws://localhost/ws/...`. The interactive API documentation (Swagger UI) can be accessed at `http://localhost/docs` (depending on the configured routing).

## Directory Structure

- `/backend/app`: Main application source code (routes, models, repositories, services).
- `/backend/app/websocket`: Implementation of the WebSocket server and the thread scheduler (`WSScheduler`).
- `/backend/alembic`: Database migration scripts.
- `/backend/nginx`: Reverse proxy and load balancer configurations.
- `/backend/docker-compose.yml`: Definition of infrastructure services (database, redis, proxy, and API instances).

Center of Computational Sciences – Federal University of Rio Grande (FURG)

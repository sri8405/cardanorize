# Privacy & Zero-Knowledge Service

A secure, privacy-focused microservice using Redis for encrypted memory and zero-knowledge proofs for budget compliance.

## Features

- **Privacy-First Storage**: Encrypted data storage in Redis with user-specific keys (AES-GCM).
- **Zero-Knowledge Proofs**: Generate and verify ZK proofs for budget compliance checks (Circom/SnarkJS).
- **Campaign Management**: Store and manage campaign data with privacy guarantees.
- **Secure Storage**: Generic endpoint to store any sensitive JSON data encrypted.

## Prerequisites

- Docker & Docker Compose
- *Or for local dev*: Python 3.9+, Redis, Node.js 18+

## Configuration

Create a `.env` file (see `.env.example`):

```env
# Security Keys (Must be 32 bytes / 64 hex chars)
ENC_KEY=your_64_char_hex_key
HMAC_KEY=your_64_char_hex_key

# Redis
REDIS_URL=redis://redis:6379/0

# CORS (Comma-separated origins)
ALLOWED_ORIGINS=http://localhost:3000,https://myapp.com
```

## Deployment

### Using Docker Compose (Recommended)

1.  **Build and Start**:
    ```bash
    docker-compose up --build -d
    ```

2.  **Verify Status**:
    ```bash
    curl http://localhost:8000/health
    ```

### Local Development

1.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    npm install -g circom snarkjs
    ```

2.  **Start Redis**:
    Ensure Redis is running locally.

3.  **Run Server**:
    ```bash
    uvicorn app:app --reload --port 8000
    ```

4.  **Open Swagger UI**:
    Visit [http://localhost:8000/docs](http://localhost:8000/docs) in your browser.

## Testing via Swagger UI

1.  **Authorize (Optional)**:
    Most endpoints require a `X-User-Id` header.
    *   Click an endpoint (e.g., `POST /secure/storage`).
    *   Click **Try it out**.
    *   Fill in `x_user_id` with any string (e.g., `user1`).

2.  **Send Request**:
    *   Edit the Request Body JSON.
    *   Click **Execute**.
    *   Check the **Server response** section below for the result.

## API Usage

### 1. Secure Storage (Generic)
Store any JSON data securely.

```bash
curl -X POST "http://localhost:8000/secure/storage" \
  -H "X-User-Id: user123" \
  -H "Content-Type: application/json" \
  -d '{
    "key": "my_secret_notes",
    "value": {"note": "This is encrypted"}
  }'
```

### 2. Retrieve Secure Data
```bash
curl "http://localhost:8000/secure/storage/my_secret_notes" \
  -H "X-User-Id: user123"
```

### 2. Create Campaign
```bash
curl -X POST "http://localhost:8000/campaign" \
  -H "X-User-Id: user123" \
  -H "Content-Type: application/json" \
  -d '{
    "campaign_id": "camp1",
    "name": "Summer Sale",
    "actual_spend": 5000
  }'
```

### 3. Generate ZK Proof (Budget Check)
Generates a proof that `actual_spend <= budget_limit`.

```bash
curl -X POST "http://localhost:8000/zk/proof/generate" \
  -H "X-User-Id: user123" \
  -H "Content-Type: application/json" \
  -d '{
    "actual_spend": 5000,
    "budget_limit": 10000
  }'
```

### 4. Verify ZK Proof
```bash
curl -X POST "http://localhost:8000/zk/proof/verify" \
  -H "Content-Type: application/json" \
  -d '{
    "proof": {...},
    "public_signals": [...]
  }'
```

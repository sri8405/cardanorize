# Integration Guide

This service is designed to be integrated as a secure microservice within your larger architecture.

## Architecture Overview

The **Privacy ZK Service** acts as a sidecar or dedicated microservice that handles:
1.  **Encrypted Storage**: Storing sensitive user data (campaigns, chat history) securely in Redis.
2.  **Zero-Knowledge Proofs**: Generating and verifying proofs for budget compliance off-chain or off-main-app.

Your **Main Application** (e.g., Next.js, Django, Node.js) communicates with this service via **REST API** over a private network.

## Integration Methods

### 1. Docker Compose (Recommended)

Add this service to your existing `docker-compose.yml`. Ensure they share a network so they can talk internally without exposing ports to the public internet.

```yaml
services:
  # Your Main Application
  main-app:
    image: my-main-app
    environment:
      - PRIVACY_SERVICE_URL=http://privacy-api:8000
    networks:
      - app-net

  # This Privacy Service
  privacy-api:
    build: ./path/to/privacy-zk-service
    expose:
      - "8000" # Only expose to internal network
    environment:
      - REDIS_URL=redis://redis:6379/0
      - ALLOWED_ORIGINS=http://main-app:3000
    depends_on:
      - redis
    networks:
      - app-net

  redis:
    image: "redis:alpine"
    volumes:
      - redis_data:/data
    networks:
      - app-net

networks:
  app-net:
    driver: bridge

volumes:
  redis_data:
```

    *   Receive `proof` and `publicSignals`.
2.  **Verify Proof**:
    *   Send the `proof` to the verifier (or call `POST /zk/proof/verify` to check it yourself).

### 3. Security Best Practices

*   **Internal Network**: Do not expose port `8000` to the public internet. Only your main app should be able to reach it.
*   **User IDs**: Use a consistent, hashed User ID (e.g., `SHA256(db_user_id + salt)`) when calling this service. Do not send PII (email, name) as the User ID.
*   **Error Handling**: Wrap API calls in try/catch blocks. If the privacy service is down, decide if your app should fail open (allow action) or fail closed (block action).

## Example Client Code (Node.js)

```javascript
const PRIVACY_URL = process.env.PRIVACY_SERVICE_URL;

async function createSecureCampaign(userId, campaignData) {
  const response = await fetch(`${PRIVACY_URL}/campaign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Id': userId
    },
    body: JSON.stringify(campaignData)
  });
  
  if (!response.ok) throw new Error('Privacy service failed');
  return response.json();
}
```

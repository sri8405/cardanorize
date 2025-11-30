# Zero-Knowledge Proof Setup Guide

This service implements zero-knowledge proofs using Circom circuits. To use the ZK functionality, you need to install the following dependencies:

## Required Dependencies

### 1. Circom Compiler

Circom is a domain-specific language for writing arithmetic circuits.

**Installation:**

```bash
# Using npm
npm install -g circom

# Or using cargo (Rust)
cargo install circom
```

**Verify installation:**
```bash
circom --version
```

### 2. SnarkJS

SnarkJS is a JavaScript implementation of zk-SNARK and zk-STARK proof systems.

**Installation:**

```bash
npm install -g snarkjs
```

**Verify installation:**
```bash
snarkjs --version
```

### 3. Node.js

SnarkJS requires Node.js to be installed.

**Installation:**

- Download from [nodejs.org](https://nodejs.org/)
- Or use a package manager:
  ```bash
  # Ubuntu/Debian
  sudo apt-get install nodejs npm
  
  # macOS
  brew install node
  
  # Windows
  # Download installer from nodejs.org
  ```

**Verify installation:**
```bash
node --version
npm --version
```

### 4. Circomlib

Circomlib contains useful circuit templates.

**Installation:**

```bash
# In the project root directory
npm install circomlib
```

Or set the `CIRCOMLIB_PATH` environment variable to point to your circomlib installation.

## Docker Setup

If you're using Docker, you can add these dependencies to your Dockerfile:

```dockerfile
# Install Node.js
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - && \
    apt-get install -y nodejs

# Install Circom and SnarkJS
RUN npm install -g circom snarkjs

# Install Circomlib
RUN npm install circomlib
```

## Testing the Setup

Once all dependencies are installed, you can test the ZK functionality:

1. Start the service:
   ```bash
   uvicorn app:app --reload
   ```

2. Test proof generation:
   ```bash
   curl -X POST "http://localhost:8000/zk/proof/generate" \
     -H "X-User-Id: test-user" \
     -H "Content-Type: application/json" \
     -d '{
       "actual_spend": 5000,
       "budget_limit": 10000
     }'
   ```

## Circuit Files

The service uses the `budget.circom` circuit located in the project root. Make sure this file exists and is accessible.

## Troubleshooting

### "ZK dependencies not available" error

- Ensure `circom` and `snarkjs` are installed and in your PATH
- Verify with `circom --version` and `snarkjs --version`

### Circuit compilation errors

- Check that `budget.circom` exists in the project root
- Ensure circomlib is installed or `CIRCOMLIB_PATH` is set correctly
- Check circuit syntax for errors

### Node.js errors

- Ensure Node.js is installed and accessible
- Check that npm packages are installed correctly


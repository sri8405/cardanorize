# Zero-Knowledge Proofs Quick Start

This guide will help you quickly get started with the ZK proof functionality.

## Prerequisites

Make sure you have installed:
- Node.js 18+
- Circom compiler
- SnarkJS

See [ZK_SETUP.md](ZK_SETUP.md) for detailed installation instructions.

## Quick Test

1. **Start the service:**
   ```bash
   uvicorn app:app --reload
   ```

2. **Generate a proof:**
   ```bash
   curl -X POST "http://localhost:8000/zk/proof/generate" \
     -H "X-User-Id: test-user" \
     -H "Content-Type: application/json" \
     -d '{
       "actual_spend": 5000,
       "budget_limit": 10000
     }'
   ```

   This will return a proof that demonstrates `actual_spend <= budget_limit` without revealing the actual spending amount.

3. **Verify the proof:**
   ```bash
   curl -X POST "http://localhost:8000/zk/proof/verify" \
     -H "Content-Type: application/json" \
     -d '{
       "proof": {
         "pi_a": [...],
         "pi_b": [...],
         "pi_c": [...]
       },
       "public_signals": [...]
     }'
   ```

4. **Budget check with proof:**
   ```bash
   # First create a campaign
   curl -X POST "http://localhost:8000/campaign" \
     -H "X-User-Id: test-user" \
     -H "Content-Type: application/json" \
     -d '{
       "campaign_id": "camp1",
       "name": "Test Campaign",
       "actual_spend": 5000
     }'
   
   # Then check budget with ZK proof
   curl -X POST "http://localhost:8000/zk/budget/check" \
     -H "X-User-Id: test-user" \
     -H "Content-Type: application/json" \
     -d '{
       "campaign_id": "camp1",
       "budget_limit": 10000
     }'
   ```

## Using the Test Client

The `test_client.py` script provides an interactive interface:

```bash
python test_client.py
```

Select option 4 to generate a proof, option 5 to verify it, and option 6 for budget checks.

## How It Works

1. **Circuit**: The `budget.circom` circuit defines the constraint: `actualSpend <= budgetLimit`
2. **Proof Generation**: 
   - Compiles the circuit
   - Generates a trusted setup (powers of tau)
   - Creates a witness from the inputs
   - Generates a Groth16 zk-SNARK proof
3. **Verification**: 
   - Uses the verification key to check the proof
   - Verifies that the public signals match the proof

## Privacy Guarantees

- The `actual_spend` value is **never revealed** in the proof
- Only the `budget_limit` and `campaign_hash` are public
- The verifier can confirm compliance without learning the actual spending amount

## Troubleshooting

### "ZK dependencies not available"
- Install Circom: `npm install -g circom`
- Install SnarkJS: `npm install -g snarkjs`
- Verify: `circom --version` and `snarkjs --version`

### Circuit compilation errors
- Ensure `budget.circom` exists in the project root
- Check that circomlib is installed: `npm install circomlib`
- Verify circuit syntax is correct

### Slow proof generation
- First-time setup generates trusted setup (powers of tau) - this is normal and takes time
- Subsequent proofs will be faster as setup is cached


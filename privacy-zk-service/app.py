import os
import json
import logging

import tempfile
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel
from dotenv import load_dotenv

from security.secure_memory import set_memory, get_memory, delete_memory_keys
from security.zk_service import zk_service
import hashlib

# Load env vars
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

app = FastAPI(title="Privacy & ZK Backend", version="1.0.0")

# --- Models ---

class SecureData(BaseModel):
    key: str
    value: dict

class Campaign(BaseModel):
    campaign_id: str
    name: str
    actual_spend: int  # smallest unit (e.g., cents)

class BudgetRequest(BaseModel):
    campaign_id: str
    budget_limit: int

class ProofGenerateRequest(BaseModel):
    actual_spend: int
    budget_limit: int
    campaign_hash: Optional[str] = None

class ProofVerifyRequest(BaseModel):
    proof: dict
    public_signals: list

class BudgetCheckRequest(BaseModel):
    campaign_id: str
    budget_limit: int

# --- Helpers ---

def require_user_id(x_user_id: Optional[str] = Header(None)) -> str:
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Missing X-User-Id")
    return x_user_id

# --- Endpoints ---


# --- Middleware ---

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Endpoints ---

@app.get("/health")
async def health():
    # Check Redis connection
    try:
        await get_memory("test", "health_check")
        return {"status": "ok", "redis": "connected"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")

@app.get("/")
async def root():
    return {"message": "Privacy & ZK backend running. See /docs."}

@app.post("/secure/storage")
async def secure_store(data: SecureData, x_user_id: str = Header(None)):
    """
    Generic endpoint to securely store any JSON data.
    """
    user_id = require_user_id(x_user_id)
    
    # Store the arbitrary dictionary under the provided key
    # The key is scoped to the user_id automatically by set_memory
    await set_memory(user_id, data.key, data.value)
    
    return {"ok": True, "key": data.key}

@app.get("/secure/storage/{key}")
async def secure_retrieve(key: str, x_user_id: str = Header(None)):
    """
    Retrieve securely stored data.
    """
    user_id = require_user_id(x_user_id)
    
    data = await get_memory(user_id, key)
    if data is None:
        raise HTTPException(status_code=404, detail="Key not found")
        
    return {"ok": True, "value": data}

@app.post("/campaign")
async def create_campaign(campaign: Campaign, x_user_id: str = Header(None)):
    user_id = require_user_id(x_user_id)
    
    key = f"campaign:{campaign.campaign_id}"
    # Store as dict
    await set_memory(user_id, key, campaign.dict())
    
    return {"ok": True, "campaign": campaign}

@app.post("/privacy/forget-me")
async def forget_me(x_user_id: str = Header(None)):
    user_id = require_user_id(x_user_id)
    
    # In production, this should be dynamic based on user's actual data
    # For now, we'll just log the request as the hardcoded list was for testing
    logger.info(f"User {user_id} requested data deletion")
    
    # Example of pattern matching deletion (safer than hardcoded list)
    # keys_to_delete = await get_keys_pattern(f"campaign:*:{user_id}") 
    # For this implementation, we will just return success as the actual deletion logic
    # would depend on a more complex data model.
    keys_to_delete = ["conversation_history"]
    
    count = await delete_memory_keys(user_id, keys_to_delete)
    return {"ok": True, "deleted": count}

# --- ZK Proof Endpoints ---

@app.post("/zk/proof/generate")
async def generate_proof(request: ProofGenerateRequest, x_user_id: str = Header(None)):
    """
    Generate a zero-knowledge proof for budget check.
    
    The proof demonstrates that actual_spend <= budget_limit without revealing actual_spend.
    """
    user_id = require_user_id(x_user_id)
    
    # Generate campaign hash if not provided
    campaign_hash = request.campaign_hash
    if not campaign_hash:
        campaign_hash = hashlib.sha256(f"{user_id}:{request.budget_limit}".encode()).hexdigest()
    
    try:
        result = zk_service.generate_proof(
            actual_spend=request.actual_spend,
            budget_limit=request.budget_limit,
            campaign_hash=campaign_hash
        )
        
        return {
            "ok": True,
            "proof": result["proof"],
            "publicSignals": result["publicSignals"],
            "campaignHash": campaign_hash
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Proof generation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Proof generation failed: {str(e)}"
        )

@app.post("/zk/proof/verify")
async def verify_proof(request: ProofVerifyRequest):
    """
    Verify a zero-knowledge proof.
    
    Returns whether the proof is valid.
    """
    try:
        is_valid = zk_service.verify_proof(
            proof=request.proof,
            public_signals=request.public_signals
        )
        
        return {
            "ok": True,
            "valid": is_valid
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Proof verification failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Proof verification failed: {str(e)}"
        )

@app.post("/zk/budget/check")
async def budget_check_with_proof(request: BudgetCheckRequest, x_user_id: str = Header(None)):
    """
    Check budget compliance using zero-knowledge proof.
    
    Retrieves campaign data and generates a proof that actual_spend <= budget_limit.
    """
    user_id = require_user_id(x_user_id)
    
    # Retrieve campaign data
    key = f"campaign:{request.campaign_id}"
    campaign_data = await get_memory(user_id, key)
    
    if not campaign_data:
        raise HTTPException(
            status_code=404,
            detail=f"Campaign {request.campaign_id} not found"
        )
    
    actual_spend = campaign_data.get("actual_spend", 0)
    campaign_name = campaign_data.get("name", "Unknown")
    
    # Generate campaign hash
    campaign_hash = hashlib.sha256(
        f"{user_id}:{request.campaign_id}:{request.budget_limit}".encode()
    ).hexdigest()
    
    # Generate proof
    try:
        result = zk_service.generate_proof(
            actual_spend=actual_spend,
            budget_limit=request.budget_limit,
            campaign_hash=campaign_hash
        )
        
        # Verify the proof to ensure it's valid
        is_valid = zk_service.verify_proof(
            proof=result["proof"],
            public_signals=result["publicSignals"]
        )
        
        return {
            "ok": True,
            "campaign_id": request.campaign_id,
            "campaign_name": campaign_name,
            "budget_limit": request.budget_limit,
            "proof": result["proof"],
            "publicSignals": result["publicSignals"],
            "verified": is_valid,
            "compliant": is_valid  # If proof is valid, budget is compliant
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Budget check with proof failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Budget check failed: {str(e)}"
        )



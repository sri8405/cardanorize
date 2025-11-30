import os
import logging
import redis.asyncio as redis
from typing import Any, List, Optional
from .crypto import encrypt_json, decrypt_json, hash_key

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Global redis client (to be initialized/used)
# In a real app, you might manage lifecycle better (e.g., startup/shutdown events)
redis_client = redis.from_url(REDIS_URL, decode_responses=False) # We store bytes (encrypted)

async def set_memory(user_id: str, key: str, value: Any, ttl_seconds: int = 3600) -> None:
    """
    Encrypts and stores a value in Redis with a TTL.
    """
    try:
        r_key = hash_key(user_id, key)
        payload = {"value": value}
        encrypted_str = encrypt_json(payload)
        # Store as bytes
        await redis_client.setex(r_key, ttl_seconds, encrypted_str.encode("utf-8"))
    except Exception as e:
        logger.error(f"Failed to set memory for user {user_id}: {e}")
        raise

async def get_memory(user_id: str, key: str) -> Optional[Any]:
    """
    Retrieves and decrypts a value from Redis.
    Returns None if not found.
    """
    try:
        r_key = hash_key(user_id, key)
        data = await redis_client.get(r_key)
        if not data:
            return None
        
        # data is bytes, decode to str for decrypt_json
        encrypted_str = data.decode("utf-8")
        obj = decrypt_json(encrypted_str)
        return obj.get("value")
    except Exception as e:
        logger.error(f"Failed to get memory for user {user_id}: {e}")
        return None

async def delete_memory_keys(user_id: str, logical_keys: List[str]) -> int:
    """
    Deletes multiple keys for a user.
    Returns the number of keys deleted.
    """
    try:
        if not logical_keys:
            return 0
            
        r_keys = [hash_key(user_id, k) for k in logical_keys]
        count = await redis_client.delete(*r_keys)
        return count
    except Exception as e:
        logger.error(f"Failed to delete keys for user {user_id}: {e}")
        return 0

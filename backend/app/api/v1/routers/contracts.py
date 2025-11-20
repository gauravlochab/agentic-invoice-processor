"""
Contract lookup and upload router.
TODO(ai): Implement contract endpoints (Phase 4).
"""
from fastapi import APIRouter, File, UploadFile
from typing import List, Optional

# TODO(ai): Import schemas from db.schemas
# TODO(ai): Import dependencies from api.deps

router = APIRouter()


@router.post("/contracts/upload")
async def upload_contract(file: UploadFile = File(...)):
    """
    Upload contract file.
    TODO(ai): Implement contract storage and parsing (Phase 4).
    """
    raise NotImplementedError("Contract upload not implemented")


@router.get("/contracts")
async def list_contracts(vendor_name: Optional[str] = None):
    """
    List contracts with optional vendor filter.
    TODO(ai): Implement contract listing (Phase 4).
    """
    raise NotImplementedError("List contracts not implemented")


@router.get("/contracts/{contract_id}")
async def get_contract(contract_id: str):
    """
    Get contract details including parsed terms.
    TODO(ai): Implement contract detail fetch (Phase 4).
    """
    raise NotImplementedError("Get contract not implemented")

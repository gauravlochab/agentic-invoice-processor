from typing import Dict, Any, Optional
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import json
from datetime import datetime

from app.services.ocr.ocr import ocr_service
from app.services.extraction.extractor import invoice_extractor
from app.services.contracts.match import contract_matcher
from app.services.storage import minio_client
from app.db.base import SessionLocal
from app.db.models import InvoiceDocument, Invoice, InvoiceLineItem, InvoiceStatusLog
from app.core.logging import get_logger

logger = get_logger(__name__)

class ExtractInvoiceToolInput(BaseModel):
    document_id: str = Field(..., description="The UUID of the document to extract data from.")

class ExtractInvoiceTool(BaseTool):
    name: str = "Extract Invoice Data"
    description: str = "Extracts text and structured data from an invoice document using OCR and LLM."
    args_schema: type[BaseModel] = ExtractInvoiceToolInput

    def _run(self, document_id: str) -> str:
        logger.info("crew_tool_extract_started", document_id=document_id)
        db = SessionLocal()
        try:
            document = db.query(InvoiceDocument).filter(InvoiceDocument.id == document_id).first()
            if not document:
                return json.dumps({"error": "Document not found", "status": "ERROR"})

            # Download file
            file_data = minio_client.download_file(document.file_key)
            
            # Run OCR
            ocr_result = ocr_service.extract_text(file_data, document.content_type or "application/pdf")
            raw_text = ocr_result["raw_text"]
            
            # Run LLM extraction
            extract_result = invoice_extractor.extract(raw_text)
            extracted_data = extract_result["extracted"]
            
            # Helper to clean decimals for JSON
            from decimal import Decimal
            def clean_data(obj):
                if isinstance(obj, dict):
                    return {k: clean_data(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [clean_data(item) for item in obj]
                elif isinstance(obj, Decimal):
                    return float(obj)
                elif hasattr(obj, 'isoformat'):
                    return obj.isoformat()
                return obj

            cleaned_data = clean_data(extracted_data)

            # Update document
            document.extracted_json = {
                "raw_text": raw_text,
                "extraction": cleaned_data,
                "ocr_confidence": ocr_result["ocr_confidence"],
                "extraction_confidence": extract_result["confidence"]
            }
            document.status = "EXTRACTED"
            document.updated_at = datetime.utcnow()
            db.commit()
            
            return json.dumps({
                "raw_text": raw_text,
                "extracted_data": cleaned_data,
                "status": "SUCCESS"
            })
            
        except Exception as e:
            logger.error("crew_tool_extract_failed", error=str(e))
            return json.dumps({"error": str(e), "status": "FAILED"})
        finally:
            db.close()

class ValidateContractToolInput(BaseModel):
    document_id: str = Field(..., description="The UUID of the document to validate.")
    extracted_data: str = Field(..., description="JSON string of the extracted invoice data.")

class ValidateContractTool(BaseTool):
    name: str = "Validate Contract"
    description: str = "Validates the extracted invoice data against existing contracts."
    args_schema: type[BaseModel] = ValidateContractToolInput

    def _run(self, document_id: str, extracted_data: str) -> str:
        logger.info("crew_tool_validate_started", document_id=document_id)
        try:
            data = json.loads(extracted_data)
            # Logic similar to validate_contract_node
            # For brevity, reusing the core logic via imports would be ideal, 
            # but here we wrap the service call.
            
            # ... (Implementation similar to graph.py but adapted for tool)
            # For now, let's assume we can call the service directly if we reconstruct the inputs
            
            # TODO: Refactor graph.py logic into a reusable service function to avoid duplication
            # For this plan, I will implement a simplified version that calls the matcher
            
            db = SessionLocal()
            try:
                from app.services.contracts.store import contract_store
                
                vendor_name = data.get("vendor_name", "")
                currency = data.get("currency")
                invoice_date_str = data.get("invoice_date")
                invoice_date = datetime.strptime(invoice_date_str, "%Y-%m-%d").date() if invoice_date_str else None
                
                contract = contract_store.get_contract_by_vendor(
                    db=db,
                    vendor_name=vendor_name,
                    currency=currency,
                    invoice_date=invoice_date
                )
                
                if not contract:
                    return json.dumps({
                        "contract_id": None,
                        "match_score": 0.0,
                        "status": "NO_CONTRACT"
                    })
                
                # Prepare data for matcher
                invoice_data = {
                    "vendor_name": vendor_name,
                    "currency": currency,
                    "total": data.get("total"),
                    "invoice_date": invoice_date_str,
                    "payment_terms": data.get("payment_terms"),
                    "line_items": data.get("line_items", [])
                }
                
                contract_data = {
                    "vendor_name": contract.vendor_name,
                    "currency": contract.currency,
                    "start_date": contract.start_date.isoformat() if contract.start_date else None,
                    "end_date": contract.end_date.isoformat() if contract.end_date else None,
                    "parsed_terms": contract.parsed_terms or {}
                }
                
                match_result = contract_matcher.match_invoice_to_contract(
                    invoice_data=invoice_data,
                    contract_data=contract_data,
                    use_llm=True,
                    previous_invoice_dates=[] # Simplified for tool
                )
                
                # Helper to clean decimals for JSON
                from decimal import Decimal
                def clean_data(obj):
                    if isinstance(obj, dict):
                        return {k: clean_data(v) for k, v in obj.items()}
                    elif isinstance(obj, list):
                        return [clean_data(item) for item in obj]
                    elif isinstance(obj, Decimal):
                        return float(obj)
                    elif hasattr(obj, 'isoformat'):
                        return obj.isoformat()
                    return obj

                result = {
                    "contract_id": str(contract.id),
                    "match_score": match_result["match_score"],
                    "discrepancies": match_result["discrepancies"],
                    "status": match_result["status"]
                }
                logger.info("crew_tool_validate_success", document_id=document_id)
                return json.dumps(clean_data(result))
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error("crew_tool_validate_failed", error=str(e))
            return json.dumps({"error": str(e), "status": "FAILED"})

class PersistInvoiceToolInput(BaseModel):
    document_id: str = Field(..., description="The UUID of the document.")
    extracted_data: str = Field(..., description="JSON string of the extracted data.")
    validation_result: str = Field(..., description="JSON string of the validation result.")

class PersistInvoiceTool(BaseTool):
    name: str = "Persist Invoice"
    description: str = "Saves the invoice to the database and sets status to PENDING_ACCURACY."
    args_schema: type[BaseModel] = PersistInvoiceToolInput

    def _run(self, document_id: str, extracted_data: str, validation_result: str) -> str:
        logger.info("crew_tool_persist_started", document_id=document_id)
        db = SessionLocal()
        try:
            import uuid
            data = json.loads(extracted_data)
            val_res = json.loads(validation_result)
            
            # Parse dates and numbers
            invoice_date = None
            if data.get("invoice_date"):
                try:
                    invoice_date = datetime.strptime(data["invoice_date"], "%Y-%m-%d").date()
                except ValueError:
                    pass

            due_date = None
            if data.get("due_date"):
                try:
                    due_date = datetime.strptime(data["due_date"], "%Y-%m-%d").date()
                except ValueError:
                    pass

            total = None
            if data.get("total") is not None:
                try:
                    total = float(data["total"])
                except (ValueError, TypeError):
                    pass
            
            subtotal = None
            if data.get("subtotal") is not None:
                try:
                    subtotal = float(data["subtotal"])
                except (ValueError, TypeError):
                    pass
            
            tax = None
            if data.get("tax") is not None:
                try:
                    tax = float(data["tax"])
                except (ValueError, TypeError):
                    pass

            # Create Invoice
            invoice = Invoice(
                id=uuid.uuid4(),
                document_id=document_id,
                vendor_name=data.get("vendor_name") or "Unknown Vendor",
                invoice_number=data.get("invoice_number"),
                invoice_date=invoice_date,
                due_date=due_date,
                total=total,
                currency=data.get("currency") or "USD",
                status="PENDING_ACCURACY",
                subtotal=subtotal,
                tax=tax,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            # Simplified for brevity in this plan artifact
            # In real implementation, we map all fields
            
            db.add(invoice)
            db.commit()
            
            return json.dumps({"invoice_id": str(invoice.id), "status": "SUCCESS"})
            
        except Exception as e:
            db.rollback()
            return json.dumps({"error": str(e), "status": "FAILED"})
        finally:
            db.close()

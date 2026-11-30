
from datetime import datetime, timezone
import logging
import time
from typing import Any

from bson import ObjectId
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

if __package__:
    from .agents import BuyerAgent, SellerAgent
    from .evaluator import RuleBasedEvaluator
    from .orchestrator import NegotiationOrchestrator
    from .database import client, negotiations_collection, history_collection, evaluations_collection
else:
    from agents import BuyerAgent, SellerAgent
    from evaluator import RuleBasedEvaluator
    from orchestrator import NegotiationOrchestrator
    from database import client, negotiations_collection, history_collection, evaluations_collection


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Pactora API",
    description="AI Multi-Agent Negotiation Platform",
    version="1.0.0"
)

logger = logging.getLogger("uvicorn.error")


# ==================================================
# CORS CONFIGURATION
# ==================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_negotiation_request(request, call_next):
    if request.url.path != "/api/negotiation/run":
        return await call_next(request)
    started = time.monotonic()
    logger.info(
        "Negotiation HTTP start method=%s origin=%r preflight_method=%r",
        request.method, request.headers.get("origin"),
        request.headers.get("access-control-request-method"),
    )
    try:
        response = await call_next(request)
    except Exception as error:
        logger.error("Negotiation HTTP failed method=%s error_type=%s elapsed=%.2fs",
                     request.method, type(error).__name__, time.monotonic() - started)
        raise
    logger.info(
        "Negotiation HTTP complete method=%s status=%s cors_origin=%r elapsed=%.2fs",
        request.method, response.status_code,
        response.headers.get("access-control-allow-origin"), time.monotonic() - started,
    )
    return response


# ==================================================
# REQUEST MODEL
# ==================================================

class NegotiationRequest(BaseModel):

    scenario: str = Field(
        default="Laptop price negotiation",
        min_length=1
    )

    target_price: float = Field(default=40000, gt=0, allow_inf_nan=False)
    max_budget: float = Field(default=45000, gt=0, allow_inf_nan=False)

    asking_price: float = Field(default=60000, gt=0, allow_inf_nan=False)
    min_price: float = Field(default=40000, gt=0, allow_inf_nan=False)

    max_rounds: int = Field(default=5, ge=1, le=20)


# ==================================================
# SERIALIZATION HELPER
# ==================================================

def serialize_data(data: Any) -> Any:

    if isinstance(data, ObjectId):
        return str(data)

    if isinstance(data, datetime):
        return data.isoformat()

    if isinstance(data, dict):
        return {
            key: serialize_data(value)
            for key, value in data.items()
        }

    if isinstance(data, (list, tuple)):
        return [
            serialize_data(item)
            for item in data
        ]

    if isinstance(data, set):
        return [
            serialize_data(item)
            for item in data
        ]

    return data


# ==================================================
# HOME ENDPOINT
# ==================================================

@app.get("/")
def home():

    return {
        "message": "Welcome to Pactora API",
        "application": "Pactora",
        "status": "running"
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
def health():

    try:

        client.admin.command("ping")

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )


# ==================================================
# RUN NEGOTIATION AND SAVE DATA
# ==================================================

@app.post("/api/negotiation/run")
def run_negotiation(request: NegotiationRequest):

    logger.info("Negotiation starting max_rounds=%s", request.max_rounds)
    # Validate buyer prices

    if request.target_price > request.max_budget:

        raise HTTPException(
            status_code=400,
            detail="Target price cannot exceed buyer budget"
        )

    # Validate seller prices

    if request.min_price > request.asking_price:

        raise HTTPException(
            status_code=400,
            detail="Seller minimum price cannot exceed asking price"
        )

    negotiation_id = None

    try:

        # ------------------------------------------
        # CREATE BUYER AGENT
        # ------------------------------------------

        buyer = BuyerAgent(
            scenario=request.scenario,
            target_price=request.target_price,
            max_budget=request.max_budget,
            personality="balanced",
            communication_style="Professional",
            name="Buyer"
        )

        # ------------------------------------------
        # CREATE SELLER AGENT
        # ------------------------------------------

        seller = SellerAgent(
            scenario=request.scenario,
            asking_price=request.asking_price,
            min_price=request.min_price,
            personality="balanced",
            communication_style="Professional",
            name="Seller"
        )

        # ------------------------------------------
        # CREATE EVALUATOR
        # ------------------------------------------

        evaluator = RuleBasedEvaluator(
            buyer_max_budget=request.max_budget,
            seller_min_price=request.min_price,
        )

        # ------------------------------------------
        # CREATE ORCHESTRATOR
        # ------------------------------------------

        orchestrator = NegotiationOrchestrator(
            buyer=buyer,
            seller=seller,
            evaluator=evaluator,
            max_rounds=request.max_rounds,
            starting_speaker="buyer"
        )

        # ------------------------------------------
        # EXECUTE NEGOTIATION
        # ------------------------------------------

        result = orchestrator.run_negotiation()
        logger.info("Negotiation finished status=%s turns=%s; starting MongoDB writes",
                    result["status"], result["turns"])
        if buyer.fallback_used or seller.fallback_used:
            result["warnings"] = ["Gemini failed or returned invalid data; fallback negotiation was used."]

        created_at = datetime.now(timezone.utc)

        # ==========================================
        # 1. SAVE MAIN NEGOTIATION
        # ==========================================

        negotiation_document = {

            "scenario": request.scenario,

            "buyer": {
                "target_price": request.target_price,
                "max_budget": request.max_budget
            },

            "seller": {
                "asking_price": request.asking_price,
                "min_price": request.min_price
            },

            "max_rounds": request.max_rounds,

            "status": result["status"],

            "final_offer": result["final_offer"],

            "last_offer": result["last_offer"],

            "current_round": result["current_round"],

            "rounds_completed": result["rounds_completed"],

            "turns": result["turns"],

            "termination_reason": result["termination_reason"],

            "created_at": created_at
        }

        insert_result = negotiations_collection.insert_one(
            negotiation_document
        )

        negotiation_id = insert_result.inserted_id

        # ==========================================
        # 2. SAVE NEGOTIATION HISTORY
        # ==========================================

        history_documents = []

        for turn in result["history"]:

            history_documents.append({

                **turn,

                "negotiation_id": negotiation_id,

                "created_at": created_at

            })

        if history_documents:

            history_collection.insert_many(
                history_documents
            )

        # ==========================================
        # 3. SAVE EVALUATION RECORDS
        # ==========================================

        evaluation_documents = []

        for evaluation in result["evaluations"]:

            evaluation_documents.append({

                **evaluation,

                "negotiation_id": negotiation_id,

                "created_at": created_at

            })

        if evaluation_documents:

            evaluations_collection.insert_many(
                evaluation_documents
            )

        # ==========================================
        # 4. RETURN NEGOTIATION RESULT
        # ==========================================

        result["negotiation_id"] = str(negotiation_id)

        result["message"] = "Negotiation completed and saved successfully"

        logger.info("Negotiation MongoDB writes complete")
        return serialize_data(result)

    except Exception as error:

        # ------------------------------------------
        # CLEAN UP PARTIAL DATABASE WRITES
        # ------------------------------------------

        if negotiation_id is not None:

            try:

                history_collection.delete_many({
                    "negotiation_id": negotiation_id
                })

                evaluations_collection.delete_many({
                    "negotiation_id": negotiation_id
                })

                negotiations_collection.delete_one({
                    "_id": negotiation_id
                })

            except Exception as cleanup_error:

                print("Database cleanup failed:", cleanup_error)

        print("Negotiation error:", error)

        raise HTTPException(
            status_code=500,
            detail="Negotiation failed. Check backend logs."
        )


# ==================================================
# GET ALL NEGOTIATIONS
# ==================================================

@app.get("/api/negotiations")
def get_all_negotiations():

    try:

        negotiations = list(
            negotiations_collection.find().sort(
                "created_at", -1
            ).limit(50)
        )

        return {

            "count": len(negotiations),

            "negotiations": serialize_data(negotiations)

        }

    except Exception as error:

        print("Fetch negotiations error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve negotiations"
        )


# ==================================================
# GET SINGLE NEGOTIATION
# ==================================================

@app.get("/api/negotiation/{negotiation_id}")
def get_negotiation(negotiation_id: str):

    if not ObjectId.is_valid(negotiation_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid negotiation ID"
        )

    object_id = ObjectId(negotiation_id)

    try:

        negotiation = negotiations_collection.find_one({
            "_id": object_id
        })

        if negotiation is None:

            raise HTTPException(
                status_code=404,
                detail="Negotiation not found"
            )

        history = list(
            history_collection.find({
                "negotiation_id": object_id
            }).sort("turn", 1)
        )

        evaluations = list(
            evaluations_collection.find({
                "negotiation_id": object_id
            }).sort("turn", 1)
        )

        return serialize_data({

            "negotiation": negotiation,

            "history": history,

            "evaluations": evaluations

        })

    except HTTPException:
        raise

    except Exception as error:

        print("Get negotiation error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve negotiation"
        )


# ==================================================
# GET NEGOTIATION HISTORY
# ==================================================

@app.get("/api/negotiation/{negotiation_id}/history")
def get_negotiation_history(negotiation_id: str):

    if not ObjectId.is_valid(negotiation_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid negotiation ID"
        )

    object_id = ObjectId(negotiation_id)

    try:

        history = list(
            history_collection.find({
                "negotiation_id": object_id
            }).sort("turn", 1)
        )

        return {

            "negotiation_id": negotiation_id,

            "count": len(history),

            "history": serialize_data(history)

        }

    except Exception as error:

        print("History error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve negotiation history"
        )


# ==================================================
# GET NEGOTIATION EVALUATIONS
# ==================================================

@app.get("/api/negotiation/{negotiation_id}/evaluations")
def get_negotiation_evaluations(negotiation_id: str):

    if not ObjectId.is_valid(negotiation_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid negotiation ID"
        )

    object_id = ObjectId(negotiation_id)

    try:

        evaluations = list(
            evaluations_collection.find({
                "negotiation_id": object_id
            }).sort("turn", 1)
        )

        return {

            "negotiation_id": negotiation_id,

            "count": len(evaluations),

            "evaluations": serialize_data(evaluations)

        }

    except Exception as error:

        print("Evaluation retrieval error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve evaluations"
        )

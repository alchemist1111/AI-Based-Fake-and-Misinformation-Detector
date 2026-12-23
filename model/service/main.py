import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

app = FastAPI(title="Model service")


def require_key(x_api_key: str = Header(default="")):
    """Only the Django server may call the model. It sends the shared secret in a header."""
    expected = os.environ.get("MODEL_API_KEY", "")
    if not expected or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class EmbedIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/classify", dependencies=[Depends(require_key)])
def classify(body: TextIn):
    # To build: load the fine-tuned DistilRoBERTa and return {"score": 0.0 to 1.0}
    raise HTTPException(status_code=501, detail="Classifier not trained yet")


@app.post("/embed", dependencies=[Depends(require_key)])
def embed(body: EmbedIn):
    # To build: sentence-transformers all-MiniLM-L6-v2 -> list of 384-number vectors
    raise HTTPException(status_code=501, detail="Embeddings not built yet")


@app.post("/ocr", dependencies=[Depends(require_key)])
async def ocr(file: UploadFile):
    # To build: EasyOCR on the uploaded image -> {"text": "..."}
    raise HTTPException(status_code=501, detail="OCR not built yet")
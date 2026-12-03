from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="SecureVault Pay Wallet API", version="0.1.0")

# In-memory starter store; moves to PostgreSQL in the next step
WALLETS: dict[str, float] = {
    "acc_alice": 1000.0,
    "acc_bob": 250.0,
}


class TransferRequest(BaseModel):
    from_account: str = Field(..., min_length=3)
    to_account: str = Field(..., min_length=3)
    amount: float = Field(..., gt=0)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/wallets/{account_id}")
def get_wallet(account_id: str) -> dict[str, object]:
    if account_id not in WALLETS:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return {"account_id": account_id, "balance": WALLETS[account_id]}


@app.post("/transfers")
def transfer_funds(req: TransferRequest) -> dict[str, object]:
    if req.from_account == req.to_account:
        raise HTTPException(status_code=400, detail="Cannot transfer to same account")
    if req.from_account not in WALLETS or req.to_account not in WALLETS:
        raise HTTPException(status_code=404, detail="Account not found")
    if WALLETS[req.from_account] < req.amount:
        raise HTTPException(status_code=400, detail="Insufficient balance")

    WALLETS[req.from_account] = round(WALLETS[req.from_account] - req.amount, 2)
    WALLETS[req.to_account] = round(WALLETS[req.to_account] + req.amount, 2)
    return {
        "status": "completed",
        "from_account": req.from_account,
        "to_account": req.to_account,
        "amount": req.amount,
        "from_balance": WALLETS[req.from_account],
    }

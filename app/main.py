import os
from fastapi import FastAPI, HTTPException
import psycopg
from pydantic import BaseModel, Field
import redis

app = FastAPI(title="SecureVault Pay Wallet API", version="0.2.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://vault_user:vault_dev_pass@vault-postgres:5432/securevault",
)
REDIS_HOST = os.getenv("REDIS_HOST", "vault-redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

cache = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def get_conn():
    return psycopg.connect(DATABASE_URL)


@app.on_event("startup")
def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS wallets (
                    account_id TEXT PRIMARY KEY,
                    balance NUMERIC(12, 2) NOT NULL CHECK (balance >= 0)
                );
                INSERT INTO wallets (account_id, balance)
                VALUES ('acc_alice', 1000.00), ('acc_bob', 250.00)
                ON CONFLICT (account_id) DO NOTHING;
                """
            )
        conn.commit()


class TransferRequest(BaseModel):
    from_account: str = Field(..., min_length=3)
    to_account: str = Field(..., min_length=3)
    amount: float = Field(..., gt=0)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
    cache.ping()
    return {"status": "ok", "postgres": "connected", "redis": "connected"}


@app.get("/wallets/{account_id}")
def get_wallet(account_id: str) -> dict[str, object]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT account_id, balance FROM wallets WHERE account_id = %s",
                (account_id,),
            )
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return {"account_id": row[0], "balance": float(row[1])}


@app.post("/transfers")
def transfer_funds(req: TransferRequest) -> dict[str, object]:
    if req.from_account == req.to_account:
        raise HTTPException(status_code=400, detail="Cannot transfer to same account")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT balance FROM wallets WHERE account_id = %s FOR UPDATE",
                (req.from_account,),
            )
            sender = cur.fetchone()
            cur.execute(
                "SELECT balance FROM wallets WHERE account_id = %s FOR UPDATE",
                (req.to_account,),
            )
            receiver = cur.fetchone()

            if not sender or not receiver:
                raise HTTPException(status_code=404, detail="Account not found")
            if float(sender[0]) < req.amount:
                raise HTTPException(status_code=400, detail="Insufficient balance")

            cur.execute(
                "UPDATE wallets SET balance = balance - %s WHERE account_id = %s",
                (req.amount, req.from_account),
            )
            cur.execute(
                "UPDATE wallets SET balance = balance + %s WHERE account_id = %s",
                (req.amount, req.to_account),
            )
            cur.execute(
                "SELECT balance FROM wallets WHERE account_id = %s",
                (req.from_account,),
            )
            new_balance = float(cur.fetchone()[0])
        conn.commit()

    tx_count = cache.incr(f"tx_count:{req.from_account}")
    return {
        "status": "completed",
        "from_account": req.from_account,
        "to_account": req.to_account,
        "amount": req.amount,
        "from_balance": new_balance,
        "sender_transfer_count": tx_count,
    }

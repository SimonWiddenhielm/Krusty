from __future__ import annotations
import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import yfinance as yf

from config import CONFIG
from models import PaperPosition, Recommendation


class PaperPortfolio:
    def __init__(self, filepath: str = CONFIG.paper_trading_file):
        self._path = Path(filepath)

    def open_position(
        self, rec: Recommendation, quantity: int = 1, entry_price: float = 0.0
    ) -> PaperPosition:
        positions = self._load()
        pos = PaperPosition(
            id=str(uuid.uuid4())[:8],
            ticker=rec.ticker,
            option_type=rec.option_type,
            strike=rec.strike,
            expiry=rec.expiry,
            quantity=quantity,
            entry_price=entry_price,
            entry_date=date.today().isoformat(),
            status="open",
        )
        positions.append(pos)
        self._save(positions)
        return pos

    def close_position(self, position_id: str, exit_price: float) -> PaperPosition | None:
        positions = self._load()
        for pos in positions:
            if pos.id == position_id and pos.status == "open":
                pos.status = "closed"
                pos.exit_price = exit_price
                pos.exit_date = date.today().isoformat()
                self._save(positions)
                return pos
        return None

    def list_positions(self) -> list[PaperPosition]:
        return self._load()

    def get_pnl_summary(self) -> dict:
        positions = self._load()
        open_positions = [p for p in positions if p.status == "open"]
        closed_positions = [p for p in positions if p.status == "closed"]

        realized_pnl = sum(
            (p.exit_price - p.entry_price) * p.quantity * 100
            for p in closed_positions
            if p.exit_price is not None
        )

        total_invested = sum(
            p.entry_price * p.quantity * 100 for p in open_positions
        )

        unrealized = 0.0
        for pos in open_positions:
            try:
                stock = yf.Ticker(pos.ticker)
                chain = stock.option_chain(pos.expiry)
                df = chain.calls if pos.option_type == "call" else chain.puts
                row = df[df["strike"] == pos.strike]
                if not row.empty:
                    current_price = float(row.iloc[0]["lastPrice"])
                    unrealized += (current_price - pos.entry_price) * pos.quantity * 100
            except Exception:
                pass

        return {
            "open_positions": len(open_positions),
            "closed_positions": len(closed_positions),
            "total_invested": total_invested,
            "realized_pnl": realized_pnl,
            "unrealized_pnl": unrealized,
        }

    def _load(self) -> list[PaperPosition]:
        if not self._path.exists():
            return []
        try:
            data = json.loads(self._path.read_text())
            return [PaperPosition(**item) for item in data]
        except Exception:
            return []

    def _save(self, positions: list[PaperPosition]) -> None:
        data = [
            {k: v for k, v in p.__dict__.items()} for p in positions
        ]
        self._path.write_text(json.dumps(data, indent=2))

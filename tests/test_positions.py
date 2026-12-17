"""Position / PositionBook 单元测试。"""
import unittest
from datetime import date

from bigoption.costs import FlatCostModel
from bigoption.model import Leg
from bigoption.positions import Position, PositionBook


def _leg(code: str, side: int = 1, qty: int = 1) -> Leg:
    return Leg(code, "C", 2500.0, date(2026, 12, 18), side, qty)


class TestPosition(unittest.TestCase):
    def test_mark_pnl(self):
        p = Position(_leg("ho2612C2500"), open_price=100.0, market_price=100.0,
                     qty=1, entry_volume=500, open_date=date(2026, 11, 20), mult=100)
        self.assertEqual(p.mark_pnl(110.0), 1000.0)
        self.assertEqual(p.mark_pnl(90.0), -1000.0)
        self.assertFalse(p.closed)

    def test_mark_pnl_partial_qty(self):
        p = Position(_leg("ho2612C2500"), open_price=100.0, market_price=100.0,
                     qty=2, entry_volume=500, open_date=date(2026, 11, 20), mult=100)
        self.assertEqual(p.mark_pnl(110.0, qty=1), 1000.0)

    def test_close_at_partial_then_full(self):
        cost = FlatCostModel()
        p = Position(_leg("ho2612C2500"), open_price=100.0, market_price=100.0,
                     qty=2, entry_volume=500, open_date=date(2026, 11, 20), mult=100)
        got = p.close_at(120.0, cost, qty=1)
        self.assertEqual(got, (120.0 - 100.0) * 100 - 15.0)
        self.assertEqual(p.qty, 1)
        self.assertFalse(p.closed)
        got = p.close_at(130.0, cost)
        self.assertEqual(got, (130.0 - 100.0) * 100 - 15.0)
        self.assertTrue(p.closed)
        self.assertEqual(p.close_at(130.0, cost), 0.0)

    def test_add_weighted_average_price(self):
        cost = FlatCostModel()
        p = Position(_leg("ho2612C2500"), open_price=100.0, market_price=100.0,
                     qty=1, entry_volume=500, open_date=date(2026, 11, 20), mult=100)
        fee = p.add(1, 140.0, cost)
        self.assertEqual(fee, -15.0)
        self.assertEqual(p.qty, 2)
        self.assertAlmostEqual(p.open_price, 120.0)


class TestPositionBook(unittest.TestCase):
    def test_open_fee_and_fills(self):
        cost = FlatCostModel()
        book = PositionBook(100.0, cost)
        leg1 = _leg("ho2612C2500", side=-1)
        leg2 = _leg("ho2612P2500")
        book.open([(leg1, 52.0, 50.0), (leg2, 48.0, 50.0)], {}, date(2026, 11, 20))
        self.assertEqual(book.realized, -30.0)          # 2 张 × 15 元开仓手续费
        self.assertEqual(book.fills,
                         {"ho2612C2500": 50.0, "ho2612P2500": 50.0})
        self.assertEqual(book.open_qty, 2)

    def test_mark_and_close_all(self):
        cost = FlatCostModel()
        book = PositionBook(100.0, cost)
        leg = _leg("ho2612C2500", side=1)
        book.open([(leg, 100.0, 100.0)], {}, date(2026, 11, 20))
        fl = book.mark(lambda p: 110.0, carry_accrual=5.0)
        self.assertEqual(fl, 1000.0 - 5.0)
        got = book.close_all(lambda p: 105.0)
        self.assertEqual(got, 500.0 - 15.0)
        self.assertEqual(book.realized, -15.0 + got)    # 开仓费 + 平仓净盈亏
        self.assertEqual(book.open_qty, 0)

    def test_close_partial_by_code(self):
        cost = FlatCostModel()
        book = PositionBook(100.0, cost)
        leg = _leg("ho2612C2500", qty=2)
        book.open([(leg, 100.0, 100.0)], {}, date(2026, 11, 20))
        got = book.close_partial("ho2612C2500", 1, lambda p: 120.0)
        self.assertEqual(got, 2000.0 - 15.0)
        self.assertEqual(book.open_qty, 1)
        self.assertEqual(book.realized, -30.0 + got)

    def test_close_partial_unknown_code(self):
        cost = FlatCostModel()
        book = PositionBook(100.0, cost)
        book.open([(_leg("ho2612C2500"), 100.0, 100.0)], {}, date(2026, 11, 20))
        self.assertEqual(book.close_partial("io2612C4000", 1, lambda p: 0.0), 0.0)


if __name__ == "__main__":
    unittest.main()

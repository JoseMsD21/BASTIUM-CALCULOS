from decimal import Decimal

from app.engine.financial.rate import Rate
from app.engine.interest.daily_interest import DailyInterest


def test_daily_interest_calculation():
    # Escenario: Capital de $1,000,000 a una tasa diaria del 0.1% durante 15 días.
    capital = Decimal("1000000.00")
    rate = Rate.from_percent(Decimal("0.1")) # 0.1%
    days = 15
    
    interest = DailyInterest.calculate(capital, rate, days)
    
    # Matemáticas: 1,000,000 * 0.001 * 15 = 15,000.00
    assert interest == Decimal("15000.00")

def test_interest_with_zero_or_negative_time_returns_zero():
    capital = Decimal("1000000.00")
    rate = Rate.from_percent(Decimal("1.0"))
    
    assert DailyInterest.calculate(capital, rate, 0) == Decimal("0.00")
    assert DailyInterest.calculate(capital, rate, -5) == Decimal("0.00")
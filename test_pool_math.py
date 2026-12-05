import pytest

from pool_math import (get_amount_out, implied_price, price_impact_percent, to_human, to_raw)

# Real reserves I read from Etherscan's "Read Contract" tab on Dec 5, 2026
REAL_USDC = 7464267528222
REAL_WETH = 5613952142434423877551


# ---------- main behavior ----------

def test_decimal_conversion():
    assert to_human(1_500_000, 6) == 1.5
    assert to_raw(1.5, 18) == 1_500_000_000_000_000_000


def test_implied_price_from_real_reserves():
    # 7,464,267.53 USDC / 5,613.95 WETH is about 1,329.59 USDC per WETH
    assert implied_price(REAL_USDC, REAL_WETH) == pytest.approx(1329.59, abs=0.01)


def test_get_amount_out_matches_hand_calculation():
    # 10 in, 1000/1000 pool: (10*997*1000) // (1000*1000 + 10*997) = 9970000 // 1009970 = 9
    assert get_amount_out(10, 1000, 1000) == 9


def test_fee_makes_output_smaller_than_no_fee_swap():
    amount_in, r_in, r_out = 10**18, 5_000 * 10**18, 7_000_000 * 10**6
    no_fee_output = amount_in * r_out // (r_in + amount_in)
    assert get_amount_out(amount_in, r_in, r_out) < no_fee_output


def test_pool_value_k_never_goes_down_after_a_swap():
    # Uniswap's rule: reserve_in * reserve_out (called k) can't shrink after a trade
    r_in, r_out = REAL_WETH, REAL_USDC
    amount_in = 50 * 10**18
    amount_out = get_amount_out(amount_in, r_in, r_out)
    assert (r_in + amount_in) * (r_out - amount_out) >= r_in * r_out


def test_tiny_trade_impact_is_about_the_fee():
    # A very small trade barely moves the price, so the "impact" is basically the 0.3% fee
    impact = price_impact_percent(10**15, REAL_WETH, REAL_USDC)  # 0.001 WETH
    assert impact == pytest.approx(0.3, abs=0.01)


def test_bigger_trades_have_bigger_price_impact():
    small = price_impact_percent(1 * 10**18, REAL_WETH, REAL_USDC)
    medium = price_impact_percent(10 * 10**18, REAL_WETH, REAL_USDC)
    large = price_impact_percent(100 * 10**18, REAL_WETH, REAL_USDC)
    assert small < medium < large


# ---------- failure / edge cases ----------

@pytest.mark.parametrize("bad_amount", [0, -5])
def test_zero_or_negative_trade_is_rejected(bad_amount):
    with pytest.raises(ValueError, match="INSUFFICIENT_INPUT_AMOUNT"):
        get_amount_out(bad_amount, 1000, 1000)


def test_empty_pool_is_rejected():
    with pytest.raises(ValueError, match="INSUFFICIENT_LIQUIDITY"):
        get_amount_out(10, 0, 1000)


def test_price_with_empty_reserve_is_rejected():
    with pytest.raises(ValueError):
        implied_price(REAL_USDC, 0)

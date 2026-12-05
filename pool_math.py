"""
Pure math for a Uniswap V2 pool. No blockchain calls happen in this file,
so everything here can be tested offline.
"""

USDC_DECIMALS = 6
WETH_DECIMALS = 18

# Uniswap V2 charges a 0.3% fee, written in the contract as 997 / 1000
FEE_NUMERATOR = 997
FEE_DENOMINATOR = 1000


def to_human(raw_amount, decimals):
    """Turn a raw on-chain token amount into a normal number (e.g. 1500000 USDC units -> 1.5)."""
    return raw_amount / 10**decimals


def to_raw(human_amount, decimals):
    """Turn a normal number into the raw integer amount the contract expects."""
    return int(round(human_amount * 10**decimals))


def implied_price(reserve_usdc_raw, reserve_weth_raw):
    """Price of 1 WETH in USDC, based only on the pool's reserves."""
    if reserve_usdc_raw <= 0 or reserve_weth_raw <= 0:
        raise ValueError("Reserves must be greater than zero")
    usdc = to_human(reserve_usdc_raw, USDC_DECIMALS)
    weth = to_human(reserve_weth_raw, WETH_DECIMALS)
    return usdc / weth


def get_amount_out(amount_in, reserve_in, reserve_out):
    """
    How many tokens you get out of a swap. This copies Uniswap's own
    UniswapV2Library.getAmountOut, including the 0.3% fee and integer division.
    All amounts are raw integers.
    """
    if amount_in <= 0:
        raise ValueError("INSUFFICIENT_INPUT_AMOUNT: amount in must be greater than zero")
    if reserve_in <= 0 or reserve_out <= 0:
        raise ValueError("INSUFFICIENT_LIQUIDITY: reserves must be greater than zero")
    amount_in_with_fee = amount_in * FEE_NUMERATOR
    numerator = amount_in_with_fee * reserve_out
    denominator = reserve_in * FEE_DENOMINATOR + amount_in_with_fee
    return numerator // denominator


def price_impact_percent(amount_in, reserve_in, reserve_out):
    """
    How much worse the price you actually get is compared to the pool's current
    price, as a percent. This number includes the 0.3% fee.
    """
    amount_out = get_amount_out(amount_in, reserve_in, reserve_out)
    spot_rate = reserve_out / reserve_in        # tokens out per token in, before the trade
    actual_rate = amount_out / amount_in        # tokens out per token in that you really get
    return (1 - actual_rate / spot_rate) * 100

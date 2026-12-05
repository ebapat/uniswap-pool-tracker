import argparse

import pytest

import chain
import tracker
from pool_math import get_amount_out
from tests.fakes import FakeContract, FakeWeb3

REAL_USDC = 7464267528222
REAL_WETH = 5613952142434423877551


def good_pair():
    return FakeContract(token0=chain.USDC_ADDRESS, token1=chain.WETH_ADDRESS,
                        getReserves=[REAL_USDC, REAL_WETH, 1796510951])


# ---------- main workflow ----------

def test_read_reserves_returns_contract_values():
    assert chain.read_reserves(good_pair(), block=1) == (REAL_USDC, REAL_WETH, 1796510951)


def test_full_reading_when_router_agrees():
    trade_raw = 10 * 10**18
    correct_quote = get_amount_out(trade_raw, REAL_WETH, REAL_USDC)
    router = FakeContract(getAmountsOut=[trade_raw, correct_quote])

    row = tracker.take_reading(FakeWeb3(), good_pair(), router, trade_weth=10)

    assert row["block"] == 24_000_000 - 1  # reads one block behind the newest block
    assert row["price_usdc_per_weth"] == pytest.approx(1329.59, abs=0.01)
    assert row["quotes_match"] is True
    # The router must be asked about the WETH -> USDC direction
    name, args = router.functions.calls[0]
    assert name == "getAmountsOut"
    assert args[1] == [chain.WETH_ADDRESS, chain.USDC_ADDRESS]


# ---------- failure / edge cases ----------

def test_not_connected_gives_clear_error():
    with pytest.raises(chain.ChainError, match="Could not connect"):
        chain.check_connection(FakeWeb3(connected=False))


def test_wrong_network_is_rejected():
    # chain id 11155111 is the Sepolia testnet, where this pool doesn't exist
    with pytest.raises(chain.ChainError, match="Wrong network"):
        chain.check_connection(FakeWeb3(chain_id=11155111))


def test_wrong_pool_address_is_caught():
    # If the tokens are swapped or different, the price math would be wrong, so stop
    wrong_pair = FakeContract(token0=chain.WETH_ADDRESS, token1=chain.USDC_ADDRESS)
    with pytest.raises(chain.ChainError, match="not the USDC/WETH pool"):
        chain.check_pair_tokens(wrong_pair, block=1)


def test_empty_pool_is_caught():
    empty_pair = FakeContract(getReserves=[0, 0, 0])
    with pytest.raises(chain.ChainError, match="no liquidity"):
        chain.read_reserves(empty_pair, block=1)


def test_mismatch_with_router_is_flagged():
    router = FakeContract(getAmountsOut=[10 * 10**18, 1])  # a clearly wrong quote
    row = tracker.take_reading(FakeWeb3(), good_pair(), router, trade_weth=10)
    assert row["quotes_match"] is False


@pytest.mark.parametrize("readings, interval, trade", [(0, 15, 10), (5, -1, 10), (5, 15, 0)])
def test_bad_command_line_input_is_rejected(readings, interval, trade):
    args = argparse.Namespace(readings=readings, interval=interval, trade=trade)
    with pytest.raises(ValueError):
        tracker.validate_args(args)


def test_main_returns_error_code_on_bad_input(capsys):
    assert tracker.main(["--trade", "0"]) == 1
    assert "Error: --trade must be greater than 0" in capsys.readouterr().out

# Uniswap V2 Pool Tracker

**Final Project – Technical Track | BoilerBlockchain Intro to Blockchain, Fall 2026**

A read-only Python tool that watches the Uniswap V2 USDC/WETH pool on Ethereum mainnet. Every few seconds it reads the pool's reserves, works out the price, and calculates how much USDC you'd get for selling some WETH. It then checks that quote against Uniswap's own Router contract and saves every reading to a CSV file and an optional chart.

No wallet, private key, or real money is used.

## The problem

When you swap on Uniswap, the price you get isn't fixed. It depends on how much of each token the pool holds, and bigger trades get worse prices (this is called **price impact**).

Uniswap's app and SDK already calculate this, and sites like DexScreener and Etherscan show the pool's data, but using them means trusting their code. This project doesn't replace those tools. Its goal is independent verification and learning how the pool actually works. I wanted to:

1. Read the pool's state straight from the blockchain myself,
2. Recreate Uniswap's swap math in my own code, and
3. Prove my math is right by comparing it to Uniswap's own contract at the same block.

## How it works (architecture)

```
tracker.py  (command line: --readings, --interval, --trade, --chart)
   │
   ├── chain.py ── web3 ── RPC node ── Ethereum mainnet
   │      │                              ├─ Pair contract:   token0(), token1(), getReserves()
   │      │                              └─ Router contract: getAmountsOut()
   │      └── safety checks: right network? right pool? pool not empty?
   │
   ├── pool_math.py  (no internet needed)
   │      price = USDC reserve ÷ WETH reserve
   │      my quote = Uniswap's getAmountOut formula (with 0.3% fee)
   │      price impact %
   │
   └── output: table in the terminal + readings.csv + price_chart.png
```

**Data flow for one reading:**

1. Get the latest block number, then use one block behind it so every call reads the same moment.
2. Check that the pool's `token0` is USDC and `token1` is WETH (catches a wrong address).
3. Call `getReserves()` to get how much USDC and WETH the pool holds.
4. Calculate the price and my own swap quote with `pool_math.py`.
5. Ask the Router's `getAmountsOut()` for its quote at the same block.
6. Compare the two quotes. They should be exactly equal. Then save the row.

## Contracts used (Ethereum mainnet, chain id 1)

| Contract | Address | Link |
|---|---|---|
| Uniswap V2 USDC/WETH Pair | `0xB4e16d0168e52d35CaCD2c6185b44281Ec28C9Dc` | [Etherscan](https://etherscan.io/address/0xB4e16d0168e52d35CaCD2c6185b44281Ec28C9Dc) |
| Uniswap V2 Router02 | `0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D` | [Etherscan](https://etherscan.io/address/0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D) |
| USDC | `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48` | [Etherscan](https://etherscan.io/token/0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48) |
| WETH | `0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2` | [Etherscan](https://etherscan.io/token/0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2) |

Sources: [UniswapV2Pair.sol](https://github.com/Uniswap/v2-core/blob/master/contracts/UniswapV2Pair.sol), [UniswapV2Library.sol (getAmountOut)](https://github.com/Uniswap/v2-periphery/blob/master/contracts/libraries/UniswapV2Library.sol), [Uniswap V2 deployments](https://docs.uniswap.org/contracts/v2/reference/smart-contracts/v2-deployments).

## Files

| File | What it does |
|---|---|
| `tracker.py` | The command-line tool. Takes readings, prints a table, saves the CSV and chart. |
| `chain.py` | Everything that talks to the blockchain, plus the safety checks. |
| `pool_math.py` | The math: decimals, price, swap quote, price impact. No internet needed. |
| `tests/` | 22 automated tests that run offline using fake contracts. |

## Setup

Needs Python 3.9 or newer.

```
pip install -r requirements.txt
```

(On a Mac, use `python3 -m pip install --user -r requirements.txt`.)

**Configuration:** The tool uses the free public RPC `https://ethereum-rpc.publicnode.com` by default. To use a different one, set the `RPC_URL` environment variable:

```
RPC_URL=https://eth.llamarpc.com python3 tracker.py
```

## Run the tests

```
python3 -m pytest -v
```

The tests don't need internet. They use fake contracts (in `tests/fakes.py`) so they give the same result every time.

**What they cover:**

- **Main workflow:** decimal conversion, price from real reserves I read on Etherscan, swap math matching a hand calculation, the 0.3% fee, Uniswap's rule that reserve × reserve (k) never goes down, bigger trades having bigger price impact, and a full reading where my quote matches the Router.
- **Failure and edge cases:** zero or negative trade, empty pool, not connected to the RPC, wrong network (Sepolia testnet), wrong pool address or token order, my quote not matching the Router, and bad command-line input.

## Reproduce the demo

```
python3 tracker.py --readings 5 --interval 15 --trade 10 --chart
```

This takes 5 readings, 15 seconds apart, and quotes selling 10 WETH each time. The output is a table in the terminal, `readings.csv`, and `price_chart.png`. The `match` column should say `True` on every row.

To see the error handling, try `python3 tracker.py --trade 0`.

## Design decision: check my math against Uniswap's Router

I could have just printed my own quote, but then there'd be no proof it's right. So for every reading, the tool also asks Uniswap's Router contract for its quote **at the same block** and compares the two. Since both use the same reserves and the same formula, they should match exactly, down to the last unit. If they ever don't, the tool prints a warning. Pinning every call to one block number matters here, because otherwise a trade could happen between calls and the numbers wouldn't line up.

## Security risks and trust assumptions

**1. Trusting the RPC provider (main risk).** Everything the tool shows comes from one RPC node. If that node were down, out of date, or dishonest, the tool would show wrong numbers.
- *Handled:* The tool checks that it's connected and that the chain id is 1 (Ethereum mainnet). It fails with a clear error instead of printing garbage.
- *Remaining limitation:* The Router cross-check uses the same RPC, so it catches mistakes in my math, but it can't catch a lying RPC. A fix would be to compare results from two different RPC providers, or to run my own node.

**2. Using the correct contract address.** If the pool address were wrong (a typo, or a fake pool someone made), the price would be wrong.
- *Handled:* Before every reading, the tool checks that `token0` is real USDC and `token1` is real WETH, and stops if not. There's a test for this.

**3. Spot price can be manipulated.** The price from one pool at one block can be pushed around by a big trade or a flash loan. This is fine for watching a pool, but this price should **not** be used as an oracle to decide things like loans or liquidations. A safer price would use a time-weighted average (TWAP) or an oracle like Chainlink.

## Limitations

- It only tracks one pool (USDC/WETH on Uniswap V2). ETH also trades in Uniswap V3 and V4 pools and on other exchanges, so this is just this pool's price, not "the" market price.
- Price impact here includes the 0.3% fee and assumes nobody else trades in the same block.
- The free public RPC can be slow or rate-limited.

## AI and sources acknowledgment

I used Claude (AI) to help write the code, tests, and this README. I checked the swap formula against Uniswap's own `getAmountOut` code, checked the contract addresses on Etherscan and Uniswap's docs, checked real reserve values on Etherscan, and ran the tests and the tracker myself. Libraries used: web3.py, matplotlib, pytest.

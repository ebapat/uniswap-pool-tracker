"""
Everything that talks to the blockchain. Each function takes the web3 object or
a contract as an input, so the tests can pass in fake versions instead.
"""

from web3 import Web3

ETHEREUM_MAINNET_CHAIN_ID = 1

# Uniswap V2 USDC/WETH pool, the Uniswap V2 Router, and the two tokens (Ethereum mainnet)
PAIR_ADDRESS = "0xB4e16d0168e52d35CaCD2c6185b44281Ec28C9Dc"
ROUTER_ADDRESS = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"
USDC_ADDRESS = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
WETH_ADDRESS = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"

# Only the functions this project uses
PAIR_ABI = [
    {"name": "getReserves", "type": "function", "stateMutability": "view", "inputs": [],
     "outputs": [{"name": "_reserve0", "type": "uint112"},
                 {"name": "_reserve1", "type": "uint112"},
                 {"name": "_blockTimestampLast", "type": "uint32"}]},
    {"name": "token0", "type": "function", "stateMutability": "view", "inputs": [],
     "outputs": [{"name": "", "type": "address"}]},
    {"name": "token1", "type": "function", "stateMutability": "view", "inputs": [],
     "outputs": [{"name": "", "type": "address"}]},
]

ROUTER_ABI = [
    {"name": "getAmountsOut", "type": "function", "stateMutability": "view",
     "inputs": [{"name": "amountIn", "type": "uint256"},
                {"name": "path", "type": "address[]"}],
     "outputs": [{"name": "amounts", "type": "uint256[]"}]},
]


class ChainError(Exception):
    """Raised when something about the chain or contract isn't what we expect."""


def connect(rpc_url):
    """Connect to an Ethereum node and make sure it's really Ethereum mainnet."""
    w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 20}))
    check_connection(w3)
    return w3


def check_connection(w3):
    if not w3.is_connected():
        raise ChainError("Could not connect to the RPC. Try another RPC_URL.")
    chain_id = w3.eth.chain_id
    if chain_id != ETHEREUM_MAINNET_CHAIN_ID:
        raise ChainError(f"Wrong network: chain id {chain_id}, expected 1 (Ethereum mainnet).")


def get_contracts(w3):
    pair = w3.eth.contract(address=PAIR_ADDRESS, abi=PAIR_ABI)
    router = w3.eth.contract(address=ROUTER_ADDRESS, abi=ROUTER_ABI)
    return pair, router


def check_pair_tokens(pair, block):
    """Make sure the pool really is USDC/WETH, in the order the rest of the code assumes."""
    token0 = pair.functions.token0().call(block_identifier=block)
    token1 = pair.functions.token1().call(block_identifier=block)
    if token0.lower() != USDC_ADDRESS.lower() or token1.lower() != WETH_ADDRESS.lower():
        raise ChainError(f"This is not the USDC/WETH pool: token0={token0}, token1={token1}")


def read_reserves(pair, block):
    """Returns (usdc_reserve_raw, weth_reserve_raw, last_update_timestamp) at one block."""
    reserve_usdc, reserve_weth, last_update = pair.functions.getReserves().call(block_identifier=block)
    if reserve_usdc <= 0 or reserve_weth <= 0:
        raise ChainError("Pool has no liquidity (a reserve is zero).")
    return reserve_usdc, reserve_weth, last_update


def router_quote_weth_to_usdc(router, weth_in_raw, block):
    """Ask Uniswap's own Router how much USDC you'd get for weth_in_raw WETH."""
    amounts = router.functions.getAmountsOut(weth_in_raw, [WETH_ADDRESS, USDC_ADDRESS]).call(
        block_identifier=block)
    return amounts[-1]

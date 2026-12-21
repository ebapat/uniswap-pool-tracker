"""
Fake versions of web3 and contracts, so the tests run offline and give
the same result every time.
"""


class FakeCall:
    def __init__(self, value):
        self.value = value

    def call(self, block_identifier=None):
        return self.value


class FakeFunctions:
    """fake.functions.getReserves().call() returns whatever was set for 'getReserves'."""

    def __init__(self, returns):
        self.returns = returns
        self.calls = []

    def __getattr__(self, name):
        def function(*args):
            self.calls.append((name, args))
            return FakeCall(self.returns[name])
        return function


class FakeContract:
    def __init__(self, **returns):
        self.functions = FakeFunctions(returns)


class FakeEth:
    def __init__(self, chain_id=1, block_number=24_000_000):
        self.chain_id = chain_id
        self.block_number = block_number


class FakeWeb3:
    def __init__(self, connected=True, chain_id=1, block_number=24_000_000):
        self.connected = connected
        self.eth = FakeEth(chain_id, block_number)

    def is_connected(self):
        return self.connected

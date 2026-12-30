
from services.peer_discovery_service import (
    discover_peer_candidates,
)

# Disable international fallback for deterministic cache-only tests.
import services.peer_discovery_service as peer_service

peer_service.discover_international_peers = (
    lambda **kwargs: ([], 0, 0)
)

TEST_TICKERS = [
    "TCS.NS",
    "INFY.NS",
    "ZAGGLE.BO",
    "AAPL",
    "ORCL",
]


def main():

    failed = []

    print("\n========== PEER DISCOVERY TEST ==========")

    for ticker in TEST_TICKERS:

        print("\n" + "=" * 55)
        print("TESTING:", ticker)
        print("=" * 55)

        try:

            result = discover_peer_candidates(
                ticker=ticker,
                max_new_lookups=0,
            )

            print("Exchange:", result.get("exchange"))
            print("Industry:", result.get("industry"))
            print("Sector:", result.get("sector"))
            print("Cached profiles:", result.get("cached_profiles_available"))
            print("New profiles checked:", result.get("new_profiles_checked"))
            print("Peer count:", result.get("peer_count"))
            print("Direct peers:", result.get("direct_peer_count"))
            print("Extended peers:", result.get("extended_peer_count"))
            print("Available:", result.get("available"))
            print("Message:", result.get("message"))

            assert result.get("target_profile"), (
                f"{ticker}: Target profile unavailable."
            )

            assert result.get("new_profiles_checked") == 0, (
                f"{ticker}: Unexpected new profile lookups."
            )

            assert result.get("exchange") in {
                "NSE", "BSE", "NASDAQ", "NYSE"
            }, (
                f"{ticker}: Unsupported exchange."
            )

            peers = result.get("peers", [])

            assert isinstance(peers, list), (
                f"{ticker}: Peers must be a list."
            )

            peer_tickers = [
                peer.get("ticker")
                for peer in peers
            ]

            assert ticker not in peer_tickers, (
                f"{ticker}: Target company included as its own peer."
            )

            for peer in peers:
                assert peer.get("peer_tier") in {
                    "direct", "extended", "international"
                }, (
                    f"{ticker}: Invalid peer tier."
                )

            # BSE currently has insufficient cached companies.
            if ticker == "ZAGGLE.BO":
                assert not result.get("available"), (
                    "BSE unexpectedly met the minimum peer requirement."
                )
            else:
                assert result.get("available"), (
                    f"{ticker}: Expected at least three compatible peers."
                )

            print("\nPASS:", ticker)

        except Exception as error:

            failed.append(ticker)

            print("\nFAIL:", ticker)
            print(type(error).__name__, str(error))

    print("\n" + "=" * 55)
    print("FINAL SUMMARY")
    print("=" * 55)

    print("Companies tested:", len(TEST_TICKERS))
    print("Passed:", len(TEST_TICKERS) - len(failed))
    print("Failed:", len(failed))

    if failed:
        print("Failures:", ", ".join(failed))
        raise SystemExit(1)

    print("ALL PEER DISCOVERY TESTS PASSED")


if __name__ == "__main__":
    main()

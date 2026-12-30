
from services.company_universe_service import (
    get_company_universe,
    SUPPORTED_EXCHANGES,
    EXPECTED_COLUMNS,
)


def main():

    failed = []

    for exchange in sorted(SUPPORTED_EXCHANGES):

        print("\n================================")
        print(f"TESTING {exchange}")
        print("================================")

        try:

            companies = get_company_universe(
                exchange,
                force_refresh=True,
            )

            assert not companies.empty, (
                f"{exchange} returned an empty universe."
            )

            assert list(companies.columns) == EXPECTED_COLUMNS, (
                f"Unexpected columns for {exchange}."
            )

            assert not companies["symbol"].duplicated().any(), (
                f"Duplicate symbols found for {exchange}."
            )

            assert companies["symbol"].notna().all(), (
                f"Missing symbols found for {exchange}."
            )

            assert companies["company_name"].notna().all(), (
                f"Missing company names found for {exchange}."
            )

            print("Total companies:", len(companies))

            print("\nFirst 5 companies:")

            print(
                companies.head(5).to_string(
                    index=False
                )
            )

            print("\nMissing values:")
            print(companies.isnull().sum())

            print("\nPASS:", exchange)

        except Exception as error:

            failed.append(exchange)

            print("\nFAIL:", exchange)
            print(type(error).__name__, str(error))

    print("\n================================")
    print("FINAL TEST SUMMARY")
    print("================================")

    print("Exchanges tested:", len(SUPPORTED_EXCHANGES))
    print("Passed:", len(SUPPORTED_EXCHANGES) - len(failed))
    print("Failed:", len(failed))

    if failed:
        print("Failed exchanges:", ", ".join(failed))
        raise SystemExit(1)

    print("ALL EXCHANGE TESTS PASSED")


if __name__ == "__main__":
    main()

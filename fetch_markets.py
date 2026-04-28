# =============================================================
# Polymarket API Fetcher
# Fetches and displays market data from the Polymarket CLOB API
# =============================================================

import requests  # HTTP library for making API calls
import json      # For pretty-printing JSON (used in debug mode)
import time      # For sleeping between polling cycles

# --- Configuration ---
# We use the Gamma API because it supports server-side filtering for active markets.
# Note: The original CLOB endpoint returns all historical markets first and ignores filters.
API_URL = "https://gamma-api.polymarket.com/markets"  # Polymarket Gamma API endpoint
REQUEST_TIMEOUT = 30  # Timeout in seconds to avoid hanging indefinitely
MARKETS_TO_SHOW = 5   # Number of markets to display
FETCH_LIMIT = 100     # Number of markets to fetch from the API before filtering
POLL_INTERVAL = 300   # Seconds between each fetch cycle (5 minutes)
MAX_RETRIES = 3       # Number of retry attempts if a request fails

# --- HTTP Headers to mimic a real browser and specify expected response format ---
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json"
}

# --- Sample data used as fallback when the API is unreachable ---
# Each market includes 'active' and 'closed' fields to mimic real API data
SAMPLE_DATA = [
    {
        "question": "Will Bitcoin exceed $100,000 by end of 2026?",
        "active": True, "closed": False,
        "tokens": [
            {"outcome": "Yes", "price": "0.62"},
            {"outcome": "No", "price": "0.38"}
        ]
    },
    {
        "question": "Will the US enter a recession in 2026?",
        "active": True, "closed": False,
        "tokens": [
            {"outcome": "Yes", "price": "0.35"},
            {"outcome": "No", "price": "0.65"}
        ]
    },
    {
        "question": "Will AI pass the Turing Test by 2027?",
        "active": True, "closed": False,
        "tokens": [
            {"outcome": "Yes", "price": "0.45"},
            {"outcome": "No", "price": "0.55"}
        ]
    },
    {
        "question": "Will SpaceX land humans on Mars by 2030?",
        "active": True, "closed": False,
        "tokens": [
            {"outcome": "Yes", "price": "0.12"},
            {"outcome": "No", "price": "0.88"}
        ]
    },
    {
        "question": "Will global temperatures rise 1.5°C above pre-industrial levels by 2030?",
        "active": True, "closed": False,
        "tokens": [
            {"outcome": "Yes", "price": "0.72"},
            {"outcome": "No", "price": "0.28"}
        ]
    },
    {
        "question": "[RESOLVED] Did it rain in NYC on March 1, 2026?",
        "active": False, "closed": True,
        "tokens": [
            {"outcome": "Yes", "price": "1.00"},
            {"outcome": "No", "price": "0.00"}
        ]
    },
]


def fetch_markets():
    """
    Fetches market data from the Polymarket API.
    Retries up to MAX_RETRIES times if the request fails.
    Returns the JSON response as a Python list/dict, or None on failure.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            # Send a GET request with custom headers and timeout
            # We fetch more markets than we show to ensure we find enough active ones
            response = requests.get(
                API_URL,
                params={
                    "limit": FETCH_LIMIT,
                    "active": "true",
                    "closed": "false"
                },
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT
            )

            # Raise an exception if the request returned an error status code (4xx/5xx)
            response.raise_for_status()

            # Parse the JSON response body into a Python object
            data = response.json()
            
            # DEBUG: Save first few elements to a file to inspect locally
            if isinstance(data, dict):
                markets_list = data.get("data", data.get("markets", []))
            elif isinstance(data, list):
                markets_list = data
            else:
                markets_list = []
                
            with open("debug_api.json", "w") as f:
                json.dump({"total": len(markets_list), "sample": markets_list[:2], "next_cursor": data.get("next_cursor") if isinstance(data, dict) else None}, f, indent=2)

            return data

        except requests.exceptions.ConnectionError:
            print(f"❌ Connection error (attempt {attempt}/{MAX_RETRIES})")
        except requests.exceptions.Timeout:
            print(f"❌ Timeout: Request exceeded {REQUEST_TIMEOUT}s (attempt {attempt}/{MAX_RETRIES})")
        except requests.exceptions.HTTPError as http_err:
            print(f"❌ HTTP error: {http_err} (attempt {attempt}/{MAX_RETRIES})")
        except requests.exceptions.RequestException as err:
            print(f"❌ Request failed: {err} (attempt {attempt}/{MAX_RETRIES})")

        # If we still have retries left, wait briefly then try again
        if attempt < MAX_RETRIES:
            wait_time = attempt * 2  # Exponential backoff: 2s, 4s
            print(f"🔁 Retrying in {wait_time}s...")
            time.sleep(wait_time)

    # All retries exhausted
    print(f"❌ All {MAX_RETRIES} attempts failed.")
    return None


def filter_active_markets(markets):
    """
    Filters out resolved, inactive, or closed markets.
    Only keeps markets where active=True and closed=False.
    Markets without these fields are included by default (assumed active).
    """
    active_markets = []
    skipped = 0

    for market in markets:
        is_active = market.get("active", True)    # Default to True if field missing
        is_closed = market.get("closed", False)   # Default to False if field missing

        # Keep only markets that are active AND not closed
        if is_active and not is_closed:
            active_markets.append(market)
        else:
            skipped += 1

    if skipped > 0:
        print(f"  🔍 Filtered out {skipped} resolved/inactive market(s)")

    return active_markets


def display_markets(markets, count=5):
    """
    Displays the first `count` markets.
    For each market, prints the question and token prices (Yes/No).
    """
    if not markets:
        print("⚠️  No markets found in the response.")
        return

    # Limit to the requested number of markets
    markets_to_show = markets[:count]

    print("=" * 60)
    print(f"  📊 POLYMARKET — Top {len(markets_to_show)} Markets")
    print("=" * 60)

    for i, market in enumerate(markets_to_show, start=1):
        # Extract the market question (title)
        question = market.get("question", "N/A")

        print(f"\n  [{i}] {question}")
        print("  " + "-" * 56)

        # Support both CLOB API format ('tokens') and Gamma API format ('outcomes')
        tokens = market.get("tokens", [])
        outcomes = market.get("outcomes", [])
        outcome_prices = market.get("outcomePrices", [])

        if tokens:
            # CLOB Format
            for token in tokens:
                outcome = token.get("outcome", "Unknown")
                price = token.get("price", "N/A")
                _print_price_line(outcome, price)
        elif outcomes and outcome_prices:
            # Gamma Format
            # Make sure we don't crash if lengths mismatch
            try:
                # Load prices list; Gamma often returns it as a stringified list like '["0.65","0.35"]'
                if isinstance(outcome_prices, str):
                    import ast
                    try:
                        parsed_prices = ast.literal_eval(outcome_prices)
                    except:
                        # As a fallback, try json parse
                        parsed_prices = json.loads(outcome_prices)
                else:
                    parsed_prices = outcome_prices

                for out, price in zip(outcomes, parsed_prices):
                    _print_price_line(out, str(price))
            except Exception:
                print("      Could not parse outcome prices.")
        else:
            print("      No price data available.")

    print("\n" + "=" * 60)

def _print_price_line(outcome, price_str):
    """Helper formatting for price strings."""
    try:
        price_pct = f"{float(price_str) * 100:.1f}%"
    except (ValueError, TypeError):
        price_pct = str(price_str)
    print(f"      {outcome:<6}  →  {price_pct}")



def compare_prices(markets, previous_prices):
    """
    Compares current market prices with previously stored prices.
    Prints whether each price increased, decreased, or stayed the same.
    Updates previous_prices dict in-place with the latest values.
    """
    if not markets:
        return

    print("\n" + "=" * 60)
    print("  📋 PRICE CHANGE TRACKER")
    print("=" * 60)

    for market in markets[:MARKETS_TO_SHOW]:
        question = market.get("question", "N/A")

        print(f"\n  {question}")
        print("  " + "-" * 56)

        # Support both CLOB and Gamma formats for extracting outcomes and prices
        tokens = market.get("tokens", [])
        outcomes = market.get("outcomes", [])
        outcome_prices = market.get("outcomePrices", [])
        
        extracted_data = []
        if tokens:
            for token in tokens:
                extracted_data.append({
                    "outcome": token.get("outcome", "Unknown"),
                    "price_str": token.get("price", "0")
                })
        elif outcomes and outcome_prices:
            try:
                if isinstance(outcome_prices, str):
                    if outcome_prices.startswith('[') and outcome_prices.endswith(']'):
                        import ast
                        try:
                            parsed_prices = ast.literal_eval(outcome_prices)
                        except:
                            parsed_prices = json.loads(outcome_prices)
                    else:
                        parsed_prices = []
                else:
                    parsed_prices = outcome_prices
                    
                for out, price in zip(outcomes, parsed_prices):
                    extracted_data.append({
                        "outcome": out,
                        "price_str": str(price)
                    })
            except Exception:
                pass


        for data_point in extracted_data:
            outcome = data_point["outcome"]
            price_str = data_point["price_str"]

            # Convert price string to float for comparison
            try:
                current_price = float(price_str)
            except (ValueError, TypeError):
                current_price = 0.0

            # Build a unique key: "question | outcome" (e.g. "Will BTC...? | Yes")
            key = f"{question} | {outcome}"

            # Format current price as percentage
            current_pct = f"{current_price * 100:.1f}%"

            # Compare with previous price if it exists
            if key in previous_prices:
                prev_price = previous_prices[key]
                prev_pct = f"{prev_price * 100:.1f}%"
                diff = current_price - prev_price

                if diff > 0:
                    indicator = f"Price Increased 📈 (+{abs(diff) * 100:.2f}%)"
                elif diff < 0:
                    indicator = f"Price Decreased 📉 (-{abs(diff) * 100:.2f}%)"
                else:
                    indicator = "No Change"

                print(f"      {outcome:<6}  {prev_pct} → {current_pct}  {indicator}")
            else:
                # First time seeing this market — no previous data to compare
                print(f"      {outcome:<6}  {current_pct}  (first reading)")

            # Update stored price for next cycle
            previous_prices[key] = current_price

    print("\n" + "=" * 60)


def fetch_and_display(previous_prices):
    """Fetches market data, displays it, and tracks price changes."""
    # Step 1: Fetch market data from the API
    data = fetch_markets()

    # Step 2: Extract the list of markets from the response
    if data is not None:
        # The API may return a dict with a key like "data" or a raw list
        if isinstance(data, list):
            markets = data
        elif isinstance(data, dict):
            markets = data.get("data", data.get("markets", []))
        else:
            markets = []

        print("✅ Successfully fetched live data!\n")

        # Step 3: Filter to only active, non-closed markets
        active_markets = filter_active_markets(markets)

        if not active_markets:
            print("⚠️  No active markets found after filtering.")
            return

        display_markets(active_markets, count=MARKETS_TO_SHOW)
        # Compare prices with the previous cycle
        compare_prices(active_markets, previous_prices)
    else:
        # Fallback — show sample data so the user can see the output format
        print("⚠️  API unreachable. Showing sample data instead.\n")

        # Filter sample data too (to demonstrate filtering)
        active_samples = filter_active_markets(SAMPLE_DATA)
        display_markets(active_samples, count=MARKETS_TO_SHOW)
        # Track prices even for sample data (useful for demo)
        compare_prices(active_samples, previous_prices)


def main():
    """Main entry point — runs a continuous loop, polling every 5 minutes."""
    print("\n🚀 Polymarket Monitor started. Press Ctrl+C to stop.\n")

    # Dictionary to store previous prices across cycles
    # Key: "question | outcome" → Value: price as float
    previous_prices = {}

    try:
        while True:
            # Print status message before each fetch cycle
            print("\n🔄 Checking markets...\n")

            # Fetch, display, and compare prices with the previous cycle
            fetch_and_display(previous_prices)

            # Wait 5 minutes (300 seconds) before the next cycle
            print(f"\n⏳ Next check in {POLL_INTERVAL} seconds...")
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        # Gracefully handle Ctrl+C so the script exits cleanly
        print("\n\n👋 Monitor stopped. Goodbye!")


# Standard Python idiom: run main() only when the script is executed directly
if __name__ == "__main__":
    main()

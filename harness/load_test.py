import os
import time
import json
import urllib.request
import urllib.error
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configuration
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
TOTAL_REQUESTS = int(os.getenv("TOTAL_REQUESTS", "200"))
TARGET_RPS = int(os.getenv("TARGET_RPS", "20"))
CART_SIZE = int(os.getenv("CART_SIZE", "30"))
PRODUCT_ID = int(os.getenv("PRODUCT_ID", "1"))
UNIT_PRICE = int(os.getenv("UNIT_PRICE", "1000"))

results = []


def send_quote(request_number):
    customer_id = f"load_test_customer_{request_number}"

    cart = [
        {
            "product_id": PRODUCT_ID,
            "quantity": 1,
            "unit_price_minor": UNIT_PRICE
        }
        for _ in range(CART_SIZE)
    ]

    payload = {
        "customer_id": customer_id,
        "cart": cart
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        f"{BASE_URL}/quotes",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    start = time.perf_counter()

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()
            elapsed = (time.perf_counter() - start) * 1000

            return {
                "success": 200 <= response.status < 300,
                "latency": elapsed,
                "status": response.status
            }

    except urllib.error.HTTPError as error:
        return {
            "success": False,
            "latency": (time.perf_counter() - start) * 1000,
            "status": error.code
        }

    except Exception as error:
        return {
            "success": False,
            "latency": (time.perf_counter() - start) * 1000,
            "status": str(error)
        }


def percentile(values, percentage):
    if not values:
        return 0

    values = sorted(values)
    index = round((percentage / 100) * (len(values) - 1))
    return values[index]


def main():
    print("\nSMARTPROMO PERFORMANCE TEST")
    print("=" * 45)
    print(f"Target requests/sec : {TARGET_RPS}")
    print(f"Total requests      : {TOTAL_REQUESTS}")
    print(f"Cart size           : {CART_SIZE}")
    print(f"Product ID          : {PRODUCT_ID}")
    print("=" * 45)

    start_time = time.perf_counter()

    with ThreadPoolExecutor(max_workers=TARGET_RPS) as executor:

        futures = []

        for i in range(TOTAL_REQUESTS):
            scheduled_time = start_time + (i / TARGET_RPS)

            delay = scheduled_time - time.perf_counter()

            if delay > 0:
                time.sleep(delay)

            futures.append(executor.submit(send_quote, i))

        for future in as_completed(futures):
            results.append(future.result())

    total_time = time.perf_counter() - start_time

    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]

    latencies = [r["latency"] for r in successful]

    print("\nPERFORMANCE RESULTS")
    print("=" * 45)
    print(f"Total requests       : {len(results)}")
    print(f"Successful requests  : {len(successful)}")
    print(f"Failed requests      : {len(failed)}")
    print(f"Actual throughput   : {len(results) / total_time:.2f} req/sec")

    if latencies:
        print(f"Average latency      : {statistics.mean(latencies):.2f} ms")
        print(f"P95 latency          : {percentile(latencies, 95):.2f} ms")
        print(f"Maximum latency      : {max(latencies):.2f} ms")

    print(f"Total execution time : {total_time:.2f} seconds")
    print("=" * 45)

    if failed:
        print("\nFailure status summary:")
        for status in set(str(r["status"]) for r in failed):
            count = sum(str(r["status"]) == status for r in failed)
            print(f"{status}: {count}")


if __name__ == "__main__":
    main()

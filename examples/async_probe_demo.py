import asyncio
import time

from devices.services.probe import simulate_device_probe


DEVICE_IDS = ('NP-RT-001', 'NP-SW-001', 'NP-SV-001')


async def main():
    started_at = time.perf_counter()
    sequential_results = []
    for device_id in DEVICE_IDS:
        sequential_results.append(await simulate_device_probe(device_id))
    sequential_elapsed = time.perf_counter() - started_at

    started_at = time.perf_counter()
    concurrent_results = await asyncio.gather(
        *(simulate_device_probe(device_id) for device_id in DEVICE_IDS)
    )
    concurrent_elapsed = time.perf_counter() - started_at

    print(f'Sequential results: {sequential_results}')
    print(f'Sequential elapsed: {sequential_elapsed:.3f}s')
    print(f'Concurrent results: {concurrent_results}')
    print(f'Concurrent elapsed: {concurrent_elapsed:.3f}s')


if __name__ == '__main__':
    asyncio.run(main())

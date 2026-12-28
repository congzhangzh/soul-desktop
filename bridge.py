"""TCP in front of a unix socket: python3 bridge.py HOST:PORT[,HOST:PORT...] SOCKET [PID].

The unix socket stays the safe door, open to this user only; TCP is added where it is wanted. With a
token (the agent's door), the first line of each connection must be that token."""
import asyncio
import hmac
import os
import sys


async def pump(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()        # a slow reader slows the sender, not our memory
    except OSError:
        pass
    finally:
        writer.close()


async def bridge(addresses, path, token=None):
    async def serve(reader, writer):
        try:
            if token is not None:
                line = await asyncio.wait_for(reader.readline(), 5)
                if not hmac.compare_digest(line.strip(), token.encode()):
                    return writer.close()
            inner = await asyncio.open_unix_connection(path)
        except (OSError, ValueError, asyncio.TimeoutError):
            return writer.close()
        async with asyncio.TaskGroup() as both:
            both.create_task(pump(reader, inner[1]))
            both.create_task(pump(inner[0], writer))

    async def listen(address):
        host, _, port = address.rpartition(":")
        while True:
            try:
                server = await asyncio.start_server(serve, host.strip("[]"), int(port))
                break
            except OSError as e:        # a mesh address may come up later than we do
                print(f"bridge: {address}: {e}; trying again", flush=True)
                await asyncio.sleep(5)
        print(f"bridge: {address} -> {path}", flush=True)
        async with server:
            await server.serve_forever()

    async with asyncio.TaskGroup() as all_:
        for address in addresses.split(","):
            all_.create_task(listen(address))


async def main():
    addresses, path, *parent = sys.argv[1:]
    task = asyncio.create_task(bridge(addresses, path))
    while not parent or os.getppid() == int(parent[0]):      # ends with the server it serves
        await asyncio.wait([task], timeout=1)
        if task.done():
            return task.result()


if __name__ == "__main__":
    asyncio.run(main())
